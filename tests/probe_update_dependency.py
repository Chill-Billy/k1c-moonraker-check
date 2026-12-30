#!/usr/bin/env python3
"""Exercise Moonraker v39's Git extension updater in an isolated offline lab.

Run on Linux with an explicit staged Moonraker Python and the verified v39
source archive. All writes are within one temporary directory. The sole update
target is a synthetic Git extension with its own venv and local wheelhouse.
--missing-wheel demonstrates the observed failure path in a separate run.
"""

import argparse
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
from zipfile import ZIP_DEFLATED, ZipFile


COMMIT = "44c800f5b01becb9d98e45ce5defc83baa16139f"
ARCHIVE_SHA = "95f9ddfcbd1c2a39438b09e4bccdc07f7dfa0235eaa14b5c4de7ae5a83a6644b"
APP = "k1c_fixture"
PACKAGE = "k1c-updater-fixture"
MODULE = PACKAGE.replace("-", "_")
OLD = "1.0.0"
NEW = "2.0.0"


class LabError(Exception):
    """The isolated updater failed to produce the expected result."""


def require(condition, message):
    if not condition:
        raise LabError(message)


def run(command, cwd, env, timeout=60):
    independent = sys.platform.startswith("linux")
    with subprocess.Popen(command, cwd=cwd, env=env, start_new_session=independent,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, errors="replace") as process:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except BaseException:
            if independent:
                stop(process)
            else:
                process.kill()
            raise
    if process.returncode:
        lines = stderr.strip().splitlines()
        detail = next((line for line in lines if line.lower().startswith(("fatal:", "error:"))),
                      lines[-1] if lines else "no diagnostics")
        raise LabError(f"{Path(command[0]).name} exited with {process.returncode}. {detail}")
    return stdout.strip()


def make_wheel(directory, version):
    name = f"{MODULE}-{version}"
    info = name + ".dist-info"
    files = {
        MODULE + ".py": f"VERSION = {version!r}\n",
        info + "/METADATA": (
            f"Metadata-Version: 2.1\nName: {PACKAGE}\nVersion: {version}\n\n"
        ),
        info + "/WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    record = []
    with ZipFile(directory / f"{name}-py3-none-any.whl", "w", ZIP_DEFLATED) as wheel:
        for path, content in files.items():
            payload = content.encode("ascii")
            encoded = base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).rstrip(b"=")
            wheel.writestr(path, payload)
            record.append(f"{path},sha256={encoded.decode('ascii')},{len(payload)}")
        wheel.writestr(info + "/RECORD", "\n".join(record + [info + "/RECORD,,", ""]))


def extract_source(archive, directory):
    prefix = f"moonraker-{COMMIT}/moonraker"
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        require(digest.hexdigest() == ARCHIVE_SHA, "Expected the exact Moonraker v39 archive.")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as source:
            for entry in source:
                if not entry.name.startswith(prefix + "/"):
                    continue
                relative = Path(entry.name[len(prefix) + 1:])
                require(not relative.is_absolute() and ".." not in relative.parts,
                        "Unsafe archive member path.")
                target = directory / "moonraker" / relative
                if entry.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    require(entry.isfile(), "Unexpected archive member type.")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with source.extractfile(entry) as src, target.open("xb") as dst:
                        shutil.copyfileobj(src, dst)
    entry_point = directory / "moonraker/moonraker.py"
    require(entry_point.is_file(), "The archive did not supply the Moonraker entry point.")
    return entry_point


def environment(stage, wheelhouse):
    keys = {"PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ"}
    env = {key: value for key, value in os.environ.items() if key in keys}
    home = stage / "home"
    home.mkdir()
    dbus = "unix:path=" + str(stage / "no-bus.sock")
    env.update(HOME=str(home), TMPDIR=str(stage), TMP=str(stage), TEMP=str(stage), LC_ALL="C",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
               GIT_TERMINAL_PROMPT="0", PIP_CONFIG_FILE=os.devnull,
               PIP_NO_INDEX="1", PIP_ONLY_BINARY=":all:", PIP_FIND_LINKS=str(wheelhouse),
               PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_CACHE_DIR="1",
               DBUS_SYSTEM_BUS_ADDRESS=dbus, DBUS_SESSION_BUS_ADDRESS=dbus)
    return env


def create_repos(stage, env):
    bare = stage / "remote.git"
    source = stage / "publisher"
    app = stage / "app"
    source.mkdir()

    def git(directory, *args):
        return run(["git", *args], directory, env)

    git(stage, "init", "--bare", str(bare))
    git(bare, "symbolic-ref", "HEAD", "refs/heads/master")
    git(source, "init")
    git(source, "symbolic-ref", "HEAD", "refs/heads/master")
    git(source, "config", "user.name", "K1C test fixture")
    git(source, "config", "user.email", "fixture@example.invalid")
    origin = bare.as_uri()
    git(source, "remote", "add", "origin", origin)

    def publish(version):
        (source / "requirements.txt").write_text(f"{PACKAGE}=={version}\n", encoding="ascii")
        git(source, "add", "requirements.txt")
        git(source, "commit", "-m", f"Fixture requirement {version}")
        git(source, "tag", "v" + version)
        git(source, "push", "--tags", "origin", "master")
        return git(source, "rev-parse", "HEAD")

    old_commit = publish(OLD)
    git(stage, "clone", origin, str(app))
    new_commit = publish(NEW)
    return app, origin, old_commit, new_commit


def verify_package(venv, desired, stage, env):
    actual = run([venv / "bin/python", "-I", "-B", "-c", (
        "import json, sys; from importlib.metadata import version; "
        f"import {MODULE} as fixture; "
        f"print(json.dumps([version({PACKAGE!r}), fixture.VERSION, fixture.__file__, sys.prefix]))"
    )], stage, env)
    dist, module, location, prefix = json.loads(actual)
    require(dist == module == desired and Path(prefix).resolve() == venv
            and venv in Path(location).resolve().parents,
            "The expected fixture distribution and import were not found in the app venv.")


def api(port, route, endpoint, payload=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=120 if payload else 2)
    try:
        connection.request("POST" if payload else "GET", f"/{route}{endpoint}",
                           body=json.dumps(payload) if payload else None,
                           headers={"Content-Type": "application/json"} if payload else {})
        response = connection.getresponse()
        body = response.read(1024 * 1024 + 1)
    finally:
        connection.close()
    require(len(body) <= 1024 * 1024, "Excessive fixture API response.")
    return response.status, json.loads(body)


def await_updater(process, port, route, current, target):
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        require(process.poll() is None, "The isolated Moonraker exited during startup.")
        try:
            status, body = api(port, route, "/machine/update/status")
        except (ConnectionError, TimeoutError, http.client.RemoteDisconnected):
            time.sleep(0.5)
            continue
        require(status == 200, f"The isolated updater status returned HTTP {status}.")
        result = body["result"]
        fixture = result["version_info"].get(APP, {})
        if (result["busy"] is False and fixture.get("current_hash") == current
                and fixture.get("remote_hash") == target and fixture.get("is_valid") is True):
            require(fixture["is_dirty"] is False and fixture["corrupt"] is False,
                    "The isolated updater reported an unhealthy fixture checkout.")
            return
        time.sleep(0.5)
    raise LabError("The isolated updater did not offer the exact expected Git state.")


def stop(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=8)


def exercise(stage, python, entry_point, env, app, origin, old_commit, new_commit, venv,
             missing_wheel):
    data = stage / "printer_data"
    config_dir = data / "config"
    config_dir.mkdir(parents=True)
    klippy = stage / "no-klippy.sock"
    uds = stage / "moonraker.sock"
    require(len(os.fsencode(uds)) <= 103, "The temporary directory is too deep for a Unix socket.")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    route = "k1c-updater-" + secrets.token_hex(16)
    config = config_dir / "moonraker.conf"
    config.write_text(
        f"[server]\nhost: 127.0.0.1\nport: {port}\nroute_prefix: {route}\n"
        f"klippy_uds_address: {klippy}\n"
        "\n[authorization]\ntrusted_clients: 127.0.0.1\n"
        "\n[machine]\nprovider: none\nvalidate_service: False\nvalidate_config: False\n"
        "\n[announcements]\nenable_moonlight: False\n"
        "\n[update_manager]\nenable_auto_refresh: True\nenable_system_updates: False\n"
        f"\n[update_manager {APP}]\ntype: git_repo\nchannel: dev\npath: {app}\n"
        f"origin: {origin}\nprimary_branch: master\npinned_commit: {new_commit}\n"
        f"virtualenv: {venv}\nrequirements: requirements.txt\nis_system_service: False\n",
        encoding="utf-8",
    )
    log = stage / "moonraker.log"
    command = [*python, entry_point, "-d", data, "-c", config, "-l", log, "-u", uds]
    with (stage / "console.log").open("wb") as console:
        process = subprocess.Popen(command, cwd=stage, env=env, stdin=subprocess.DEVNULL,
                                   stdout=console, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            await_updater(process, port, route, old_commit, new_commit)
            status, body = api(port, route, "/server/info")
            info = body["result"]
            require(status == 200 and info["klippy_connected"] is False
                    and info["failed_components"] == [] and "update_manager" in info["components"],
                    "The isolated Moonraker is not healthy or is connected to Klipper.")
            status, body = api(port, route, "/server/config")
            configured = body["result"]["config"]["update_manager " + APP]
            require(status == 200 and configured["virtualenv"] == str(venv)
                    and configured["requirements"] == "requirements.txt"
                    and configured["is_system_service"] is False,
                    "Moonraker did not parse the isolated app venv and requirements.")
            status, body = api(port, route, "/machine/update/upgrade", {"name": APP})
            require(status == 200 and body["result"] == "ok", "The single extension update failed.")
            await_updater(process, port, route, new_commit, new_commit)
            git_head = run(["git", "rev-parse", "HEAD"], app, env)
            require(git_head == new_commit, "The fixture Git checkout did not reach its target.")
            require((app / "requirements.txt").read_text(encoding="ascii") == f"{PACKAGE}=={NEW}\n",
                    "The new requirements file was not checked out.")
            verify_package(venv, OLD if missing_wheel else NEW, stage, env)
            run([venv / "bin/python", "-I", "-B", "-m", "pip", "check"], stage, env)
        finally:
            stop(process)
    failed_pip = "Error updating python requirements" in log.read_text(encoding="utf-8", errors="replace")
    require(failed_pip == missing_wheel, "Unexpected pip failure evidence in the isolated log.")
    if missing_wheel:
        print("Expected failure reproduced. API returned ok, Git advanced, pip logged a failure and the old package remained.")
    else:
        print("PASS: Moonraker updated the fixture Git checkout and installed and imported the new offline wheel.")


def interrupted(_signum, _frame):
    raise LabError("The isolated test was interrupted.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", required=True, type=Path, help="Staged Moonraker venv's bin/python")
    parser.add_argument("--archive", required=True, type=Path, help="Verified v39 source tar.gz")
    parser.add_argument("--tmp-dir", type=Path, default=Path("/tmp"), help="Base directory for scratch files")
    parser.add_argument("--missing-wheel", action="store_true", help="Omit the target wheel to witness pip failure")
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("The real Moonraker integration test requires Linux.")
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    python_path = Path(os.path.abspath(args.python))
    archive = args.archive.resolve()
    live = Path("/usr/data/moonraker")
    if any(path == live or live in path.parents for path in (python_path, python_path.resolve(), archive)):
        parser.error("Use staged inputs outside the live Moonraker directory.")
    try:
        base = args.tmp_dir.resolve()
        require(live not in (base, *base.parents) and not any(char.isspace() for char in str(base)),
                "Use a short temporary directory outside the live Moonraker installation without spaces.")
        with tempfile.TemporaryDirectory(prefix="k1c-upd-", dir=base) as temporary:
            stage = Path(temporary)
            wheelhouse = stage / "wheels"
            wheelhouse.mkdir()
            env = environment(stage, wheelhouse)
            python = [str(python_path), "-I", "-B"]
            run([*python, "-c", (
                "from importlib.metadata import distributions; "
                "assert 'moonraker' not in {d.metadata['Name'].lower() for d in distributions()}"
            )], stage, env)
            entry = extract_source(archive, stage)
            make_wheel(wheelhouse, OLD)
            if not args.missing_wheel:
                make_wheel(wheelhouse, NEW)
            app, origin, old_commit, new_commit = create_repos(stage, env)
            venv = stage / "app-venv"
            run([*python, "-m", "venv", "--copies", venv], stage, env, timeout=180)
            run([venv / "bin/python", "-I", "-B", "-m", "pip", "install", f"{PACKAGE}=={OLD}"], stage, env)
            verify_package(venv, OLD, stage, env)
            exercise(stage, python, entry, env, app, origin, old_commit, new_commit, venv, args.missing_wheel)
    except (LabError, OSError, subprocess.SubprocessError, KeyError, ValueError, tarfile.TarError) as error:
        print(f"Isolated updater test stopped. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
