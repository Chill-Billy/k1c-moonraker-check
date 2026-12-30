# Assisted setup and maintenance · Assistierte Einrichtung und Wartung

[English README](README.md) · [Deutsche README](README.de.md) · [Shared commands / Gemeinsame Befehle](#commands)

## English

Give this file and [README.md](README.md) to Codex, Claude or another assistant with local tools. Copy the following request.

> Help me set up or maintain Moonraker on my K1C using this guide. Use the local tools and my existing authorized SSH and SFTP connection. Start by identifying my profile and checking the local files yourself. Tell me the exact action and target before each printer change and wait for my confirmation. Let me authenticate in my own client if needed. Keep credentials and printer data out of chat and logs. Keep GitHub activity to reading official releases and upstream information.

For the assistant. Locate the verified release files locally or download the required assets from the corresponding official GitHub release. Keep the v0.1.0 base ZIP `k1c-moonraker-installer.zip` and the v0.2.0 maintenance ZIP in separate local directories, each with its own `SHA256SUMS.txt`. Run the checksum verification yourself. Carry out the approved steps with the available tools and ask the user to act only when an access or confirmation step requires them.

1. **Identify the device and the stage.** Use the existing connection and the read-only commands in [A](#a--identify--identifizieren). Confirm Creality K1C, firmware `1.3.3.46` and the full Moonraker commit. Check the original Guilouz profile with the base installer if it is a fresh setup. An original installation is eligible only at v35 (`43264ce144209740d7e6c6968f52f42cfacd74e6`) or v39 (`44c800f5b01becb9d98e45ce5defc83baa16139f`). An already active managed base at v35 still needs its single update to the sole base target v39. An active managed v39 or a verified managed v41 can go to maintenance. Keep the existing setup if the profile is unknown. Use available tools to do the checks yourself. If authorized access is missing, report that specific blocker and let the user connect or authenticate. Do not ask for passwords, keys, API tokens, credential-store contents or raw printer data.
2. **Set up the base only if needed.** Use the official v0.1.0 installer ZIP and checksum file listed in the README. Verify the archive on the computer and run `verify-bundle` wherever the installer is available with Python 3.8 or newer. After approval, transfer `tools/`, `profile.json` and `bundle/` by existing SFTP to `/usr/data/k1c-moonraker-tool`. Run the verification and preflight in [B](#b--base-installation--basisinstallation). Continue only if they report `Verified offline assets` and `Compatible stock profile`. Explain the restart and get approval for `install`. Then run `status` and check for `active`, ready Klipper and passing offline package verification. If the base is already active, skip installation. On managed v35, confirm the exact v39 target and get approval for the individual **Moonraker** update. Use the UI if available or the named loopback request in [C](#c--v35-to-v39--v35-auf-v39). Confirm `status` now reports commit `44c800f5` and passing checks. Begin maintenance only once managed v39 has been reached.
3. **Set up maintenance and the tool row.** Verify `k1c-moonraker-maintenance-v0.2.0.zip` against `SHA256SUMS.txt`. Get approval to copy `k1c_maintenance/` and `tools/maintenance.py` into `/usr/data/k1c-moonraker-tool` using [D](#d--maintenance--wartung). Preserve the original v0.1.0 installer files. If those files are elsewhere, restore the exact original `tools/` and `profile.json` from the verified v0.1.0 archive to that directory, with approval. Run the ZIP launcher's `check`. For an already managed v41, use the maintenance launcher and its existing transition record. If the row is requested and `tool_entry` is `false`, explain the clone and Moonraker restart, obtain approval and run `register-tool` once. Success shows `k1c_moonraker_check` with the original Moonraker pin. Once the separate checkout contains the released tool, prefer its launcher. Keep the ZIP launcher for recovery.
4. **Check and update a specific target.** The maintenance check reports `current`, `target`, `pin`, `tool_entry` and `decision`. A known `supported` transition is v39 to v41. `already_current` needs no update. A later official fast-forward can qualify automatically only if the Python and system dependency files match and changes are limited to allowed, non-executable documentation. Code, dependency or system changes without a reviewed profile wait. Leave the pin in place on `waiting_for_profile` or any unsupported result. `target_not_local` is still unverified. After approval, `prepare` or `update` can fetch the exact official commit and proceeds only if its checks pass. Confirm the full commit and idle printer, ready Klipper, zero heater targets, empty queue and no running update before an action that can activate changes. For the UI route, get approval for `prepare` before it changes the pin and restarts Moonraker. After reconnection, confirm the target in the update list and get approval for the single **Moonraker** update. For the CLI route, obtain approval for `update --target` as a combined prepare, update and verify action. Use one route. Keep the separate tool row for updates to the tool checkout.
5. **Verify and handle interruptions.** After a maintenance UI update, run `verify`. CLI `update` verifies automatically. Confirm `Verified target`, the exact commit, ready Klipper and passing offline package checks. If the connection drops or the result is uncertain, reconnect and inspect `status` for the base or `verify` for a prepared maintenance update before doing anything else. An API `ok` alone is not a successful update. If the check refuses the transition, a command fails or recovery data differs, report the stage and sanitized result and keep the backups. Do not repeat the update blindly, remove the pin, bypass safeguards or force a checkout.
6. **Recover only if requested.** Explain which action fits the existing record and obtain explicit approval before running it. `rollback-managed` restores the preceding managed commit and pin and retains the maintained runtime. `restore-stock` returns to the original Python environment, configuration and launcher. Start it in an interactive terminal and let the user enter `yes` or `ja`, then the exact phrase `RESTORE STOCK`. Do not send the answers on the user's behalf. Use the original installer `rollback` only for an interrupted base installation before maintenance setup. Confirm recovery from the CLI output and retain the current print database and recovery files. Keep this workflow on the authorized printer and local computer. Do not publish, push, create a release or send printer material to GitHub.

## Deutsch

Gib diese Datei und [README.de.md](README.de.md) an Codex, Claude oder einen anderen Assistenten mit lokalen Werkzeugen weiter. Kopiere dafür die folgende Anfrage.

> Hilf mir, Moonraker auf meinem K1C nach dieser Anleitung einzurichten oder zu warten. Verwende die lokalen Werkzeuge und meine vorhandene autorisierte SSH- und SFTP-Verbindung. Ermittle zuerst mein Profil und prüfe die lokalen Dateien selbst. Nenne vor jeder Druckeränderung die genaue Aktion und das Ziel und warte auf meine Bestätigung. Falls eine Anmeldung nötig ist, melde ich mich in meinem Client selbst an. Zugangsdaten und Druckerdaten bleiben außerhalb von Chat und Protokollen. Lies auf GitHub nur offizielle Releases und Upstream-Informationen.

Aufgabe für den Assistenten. Die geprüften Release-Dateien lokal finden oder die benötigten Dateien aus dem zugehörigen offiziellen GitHub-Release laden. Das Basis-ZIP v0.1.0 `k1c-moonraker-installer.zip` und das Wartungs-ZIP v0.2.0 in getrennten lokalen Ordnern mit der jeweils zugehörigen `SHA256SUMS.txt` ablegen. Die Prüfsummen selbst kontrollieren. Die bestätigten Schritte mit den vorhandenen Werkzeugen ausführen und den Nutzer einbeziehen, wenn sein Zugriff oder seine Bestätigung erforderlich ist.

1. **Gerät und Ausgangslage ermitteln.** Die vorhandene Verbindung und die lesenden Befehle aus [A](#a--identify--identifizieren) verwenden. Creality K1C, Firmware `1.3.3.46` und den vollständigen Moonraker-Commit bestätigen. Bei einer Erstinstallation prüft der Basis-Installer das ursprüngliche Guilouz-Profil. Der Startstand muss v35 (`43264ce144209740d7e6c6968f52f42cfacd74e6`) oder v39 (`44c800f5b01becb9d98e45ce5defc83baa16139f`) sein. Auf aktiver verwalteter Basis mit v35 steht noch das Einzelupdate auf das einzige Basisziel v39 aus. Mit aktivem verwaltetem v39 oder geprüftem verwaltetem v41 kann die Wartung beginnen. Bei unbekanntem Profil den vorhandenen Stand beibehalten. Verfügbare Werkzeuge für die Prüfungen selbst verwenden. Fehlt autorisierter Zugriff, das konkrete Hindernis nennen und den Nutzer verbinden oder sich anmelden lassen. Keine Passwörter, Schlüssel, API-Token, Inhalte von Zugangsspeichern oder rohen Druckerdaten anfordern.
2. **Die Basis nur bei Bedarf einrichten.** Den offiziellen Installer-ZIP v0.1.0 und die Prüfsummendatei aus der README verwenden. Das Archiv am PC prüfen und `verify-bundle` dort ausführen, wo der Installer mit Python 3.8 oder höher vorliegt. Nach Freigabe `tools/`, `profile.json` und `bundle/` über die vorhandene SFTP-Verbindung nach `/usr/data/k1c-moonraker-tool` übertragen. Die Datei- und Geräteprüfung aus [B](#b--base-installation--basisinstallation) ausführen. Erst nach `Verified offline assets` und `Compatible stock profile` fortfahren. Den Neustart ankündigen und `install` freigeben lassen. Anschließend mit `status` auf `active`, bereites Klipper und bestandene Offline-Paketprüfung kontrollieren. Ist die Basis aktiv, die Installation überspringen. Auf verwaltetem v35 das exakte Ziel v39 bestätigen und das einzelne **Moonraker**-Update freigeben lassen. Wenn möglich die Oberfläche verwenden, sonst den benannten Loopback-Aufruf aus [C](#c--v35-to-v39--v35-auf-v39). Mit `status` den Commit `44c800f5` und die bestandenen Prüfungen bestätigen. Die Wartung erst ab verwaltetem v39 beginnen.
3. **Wartung und Werkzeugzeile einrichten.** `k1c-moonraker-maintenance-v0.2.0.zip` gegen `SHA256SUMS.txt` prüfen. Die Übertragung von `k1c_maintenance/` und `tools/maintenance.py` nach `/usr/data/k1c-moonraker-tool` entsprechend [D](#d--maintenance--wartung) bestätigen lassen. Die ursprünglichen v0.1.0-Installerdateien beibehalten. Liegen sie an einem anderen Ort, nach Freigabe die exakten ursprünglichen `tools/` und `profile.json` aus dem geprüften v0.1.0-Archiv dorthin kopieren. `check` mit dem Starter aus dem ZIP ausführen. Bei bereits verwaltetem v41 das Wartungswerkzeug mit seinem vorhandenen Übergangseintrag verwenden. Ist die Zeile gewünscht und meldet `tool_entry` den Wert `false`, das Klonen und den Neustart erklären, freigeben lassen und `register-tool` einmal ausführen. Danach müssen `k1c_moonraker_check` und der bisherige Moonraker-Pin sichtbar sein. Sobald das veröffentlichte Werkzeug im separaten Checkout liegt, dessen Starter verwenden. Den Starter aus dem ZIP für die Wiederherstellung behalten.
4. **Exaktes Ziel prüfen und aktualisieren.** `check` meldet `current`, `target`, `pin`, `tool_entry` und `decision`. Ein bekannter `supported`-Wechsel ist v39 auf v41. Bei `already_current` ist kein Update nötig. Ein späterer offizieller Fast-forward kann automatisch zulässig sein, wenn die Dateien für Python- und Systemabhängigkeiten identisch sind und ausschließlich zulässige, nicht ausführbare Dokumentationsdateien geändert wurden. Änderungen an Code, Abhängigkeiten oder Systemdateien warten ohne geprüftes Profil. Bei `waiting_for_profile` oder einem nicht unterstützten Ergebnis den aktuellen Pin beibehalten. `target_not_local` ist noch kein bestandenes Prüfergebnis. Nach Freigabe können `prepare` oder `update` den exakten offiziellen Commit abrufen und nur bei bestandenen Prüfungen fortfahren. Vor einem Eingriff den vollständigen Commit, Leerlauf, bereites Klipper, Heizsollwerte null, eine leere Warteschlange und das Ende laufender Updates bestätigen. Für den Weg über die Oberfläche `prepare` freigeben lassen, bevor der Pin geändert und Moonraker neu gestartet wird. Nach der Wiederverbindung das Ziel in der Updateliste bestätigen und die Freigabe für das einzelne **Moonraker**-Update einholen. Für den CLI-Weg `update --target` als gemeinsame Vorbereitung, Aktualisierung und Prüfung freigeben lassen. Einen Weg wählen. Die Werkzeugzeile dient Updates des Werkzeug-Checkouts.
5. **Ergebnis und Unterbrechungen prüfen.** Nach einem Wartungsupdate über die Oberfläche `verify` ausführen. CLI `update` prüft das Ergebnis selbst. `Verified target`, den exakten Commit, bereites Klipper und die bestandene Offline-Paketprüfung bestätigen. Bricht die Verbindung ab oder ist das Ergebnis unklar, erneut verbinden und zuerst `status` für die Basis oder `verify` für ein vorbereitetes Wartungsupdate ausführen. Ein API-`ok` allein belegt kein erfolgreiches Update. Lehnt die Prüfung den Wechsel ab, schlägt ein Befehl fehl oder weichen Wiederherstellungsdaten ab, den Schritt und das bereinigte Ergebnis melden und die Sicherungen behalten. Das Update nicht blind wiederholen, den Pin nicht entfernen, Prüfungen nicht umgehen und keinen Checkout erzwingen.
6. **Nur auf Wunsch wiederherstellen.** Erklären, welcher Weg zum vorhandenen Wiederherstellungseintrag passt, und vor der Ausführung eine ausdrückliche Freigabe einholen. `rollback-managed` stellt den vorherigen verwalteten Commit und Pin wieder her und behält die gepflegte Runtime. `restore-stock` stellt die ursprüngliche Python-Umgebung, Konfiguration und das Startskript wieder her. Den Befehl in einem interaktiven Terminal starten. Der Nutzer gibt selbst zuerst `ja` oder `yes` und dann exakt `RESTORE STOCK` ein. Die Antworten nicht für ihn übermitteln. Den ursprünglichen Installer-Befehl `rollback` nur bei unterbrochener Basisinstallation vor Einrichtung der Wartung verwenden. Die Wiederherstellung anhand der CLI-Ausgabe prüfen und aktuelle Druckdatenbank sowie Wiederherstellungsdateien erhalten. Den Ablauf auf den autorisierten Drucker und den lokalen PC beschränken. Keine Veröffentlichung, keinen Push, keinen Release und keine Übertragung von Druckerdaten an GitHub vornehmen.

## Commands

Run the device commands in the existing authorized root SSH shell. Execute each state-changing block only under its own confirmed step. When using separate SSH calls, set the verified launcher and approved target again in each call that uses them. Die Gerätebefehle in der vorhandenen autorisierten Root-SSH-Sitzung ausführen. Schreibende Blöcke erst im jeweils bestätigten Schritt ausführen. Bei einzelnen SSH-Aufrufen den geprüften Starter und den freigegebenen Ziel-Commit in jedem Aufruf setzen, der die Variablen verwendet.

### A — Identify / Identifizieren

```sh
sed -n 's/^ota_version=//p' /etc/ota_info
git -C /usr/data/moonraker/moonraker rev-parse HEAD
```

### B — Base installation / Basisinstallation

After the authorized transfer, verify the files and the original profile. Nach bestätigter Übertragung die Dateien und das Originalprofil prüfen.

```sh
python3.8 -Es -B /usr/data/k1c-moonraker-tool/tools/install.py verify-bundle --bundle /usr/data/k1c-moonraker-tool/bundle &&
python3.8 -Es -B /usr/data/k1c-moonraker-tool/tools/install.py check
```

Run the installation only after approval. Die Installation erst nach Bestätigung ausführen.

```sh
python3.8 -Es -B /usr/data/k1c-moonraker-tool/tools/install.py install --bundle /usr/data/k1c-moonraker-tool/bundle
```

For the state of the initial v35/v39 profile. Für den Status des v35-/v39-Basisprofils.

```sh
python3.8 -Es -B /usr/data/k1c-moonraker-tool/tools/install.py status
```

### C — v35 to v39 / v35 auf v39

After approval, use the single **Moonraker** row in Mainsail or Fluidd. If the assistant cannot operate that UI, use this equivalent API request in the same root SSH session. It checks the active base, exact v35 HEAD, v39 pin, checkout and idle state. It refreshes only Moonraker if the cached target differs. Check the base `status` afterwards, even if the request loses its connection.

Nach Freigabe die einzelne Zeile **Moonraker** in Mainsail oder Fluidd verwenden. Kann der Assistent die Oberfläche nicht bedienen, den gleichwertigen API-Aufruf in derselben Root-SSH-Sitzung ausführen. Er prüft die aktive Basis, den exakten v35-HEAD, den v39-Pin, den Checkout und den Leerlauf. Bei abweichendem Cache-Ziel aktualisiert er nur den Moonraker-Status. Danach den Basis-`status` prüfen, auch bei Verbindungsabbruch.

```sh
python3.8 -Es -B /usr/data/k1c-moonraker-tool/tools/install.py status &&
python3.8 -Es -B - <<'PY'
import json
import subprocess
from urllib.request import ProxyHandler, Request, build_opener

source = "43264ce144209740d7e6c6968f52f42cfacd74e6"
target = "44c800f5b01becb9d98e45ce5defc83baa16139f"
git = ["git", "--no-optional-locks", "-C", "/usr/data/moonraker/moonraker"]
opener = build_opener(ProxyHandler({}))

def api(path, action=None, timeout=8):
    data = None if action is None else json.dumps(action).encode("ascii")
    request = Request("http://127.0.0.1:7125" + path, data=data,
                      headers={"Content-Type": "application/json"} if data else {})
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)["result"]

def require(condition):
    if not condition:
        raise SystemExit("Stopped: the exact idle v35-to-v39 profile did not verify.")

def checked_updater():
    head = subprocess.check_output(git + ["rev-parse", "HEAD"]).decode("ascii").strip()
    changes = subprocess.check_output(git + ["status", "--porcelain=v1", "--untracked-files=all", "-z"])
    rows = [row for row in changes.split(b"\0") if row]
    require(all(row.startswith(b"?? ") for row in rows))
    tracked = set(subprocess.check_output(git + ["ls-tree", "-r", "--name-only", "-z", target]).split(b"\0"))
    tracked.discard(b"")
    for row in rows:
        local = row[3:]
        require(local not in tracked and not any(
            name.startswith(local + b"/") or local.startswith(name + b"/") for name in tracked))
    pin = api("/server/config")["config"]["update_manager moonraker"]["pinned_commit"]
    info = api("/server/info")
    objects = api("/printer/objects/query?print_stats&pause_resume&extruder&heater_bed&virtual_sdcard")["status"]
    queue = api("/server/job_queue/status")["queued_jobs"]
    state = api("/machine/update/status")
    updater = state["version_info"]["moonraker"]
    require(head == source and pin == target)
    require(info["klippy_connected"] is True and info["klippy_state"] == "ready"
            and not info["failed_components"] and queue == [])
    require(objects["print_stats"]["state"] in {"standby", "complete", "cancelled", "error"}
            and objects["pause_resume"]["is_paused"] is False
            and objects["virtual_sdcard"]["is_active"] is False
            and objects["extruder"]["target"] == objects["heater_bed"]["target"] == 0)
    require(state["busy"] is False and updater["is_valid"] is True
            and updater["is_dirty"] is False and updater["detached"] is False
            and updater["corrupt"] is False and updater["current_hash"] == source)
    return updater

try:
    if checked_updater()["remote_hash"] != target:
        api("/machine/update/refresh", {"name": "moonraker"}, timeout=60)
    require(checked_updater()["remote_hash"] == target)
except (OSError, ValueError, KeyError, subprocess.SubprocessError):
    raise SystemExit("Stopped: preflight or named status refresh failed.") from None

try:
    result = api("/machine/update/upgrade", {"name": "moonraker"}, timeout=145)
except (OSError, ValueError, KeyError):
    raise SystemExit("Update result uncertain. Reconnect and check installer status before any retry.") from None
if result != "ok":
    raise SystemExit("Unexpected update response. Check installer status.")
print("Single Moonraker update returned ok. Verify the installed v39 with installer status.")
PY
```

### D — Maintenance / Wartung

From the verified maintenance ZIP, copy `k1c_maintenance/` to `/usr/data/k1c-moonraker-tool/k1c_maintenance/` and `tools/maintenance.py` to `/usr/data/k1c-moonraker-tool/tools/maintenance.py`. Keep the original installer tools in place. Aus dem geprüften Wartungs-ZIP `k1c_maintenance/` und `tools/maintenance.py` in diese Zielpfade kopieren. Die ursprünglichen Installer-Werkzeuge beibehalten.

```sh
maintenance_launcher=/usr/data/k1c-moonraker-tool/tools/maintenance.py
python3.8 -I -B "$maintenance_launcher" check
```

Register only after approval and if the separate row is requested. Die gewünschte Werkzeugzeile erst nach Freigabe registrieren.

```sh
python3.8 -I -B "$maintenance_launcher" register-tool
```

Once the checkout contains the v0.2.0 launcher, set `maintenance_launcher` to `/usr/data/k1c-moonraker-tool-source/tools/maintenance.py`. The ZIP launcher remains the local alternative. The checked v41 target below is an example. Use the approved full hash for another eligible update. Sobald der Checkout den Starter v0.2.0 enthält, `maintenance_launcher` auf `/usr/data/k1c-moonraker-tool-source/tools/maintenance.py` setzen. Der ZIP-Starter bleibt die lokale Alternative. Das geprüfte v41-Ziel ist ein Beispiel. Für ein anderes zulässiges Update den freigegebenen vollständigen Hash verwenden.

```sh
target_commit=c390c46f04149ca5960b5bc40f4576573e1b0e66
python3.8 -I -B "$maintenance_launcher" check --target "$target_commit"
```

For the UI route after preparation approval. Für den Weg über die Oberfläche nach bestätigter Vorbereitung.

```sh
python3.8 -I -B "$maintenance_launcher" prepare --target "$target_commit"
```

Wait for `Prepared exact target` and reconnection. After the approved **Moonraker** row update, verify. Auf `Prepared exact target` und die Wiederverbindung warten. Nach dem bestätigten Update der Zeile **Moonraker** prüfen.

```sh
python3.8 -I -B "$maintenance_launcher" verify
```

Alternatively, after approval run the combined CLI route. Alternativ nach Freigabe den zusammengefassten CLI-Weg verwenden.

```sh
python3.8 -I -B "$maintenance_launcher" update --target "$target_commit"
```

### E — Recovery / Wiederherstellung

For an approved return to the last managed profile. Für die bestätigte Rückkehr zum vorherigen verwalteten Profil.

```sh
python3.8 -I -B "$maintenance_launcher" rollback-managed
```

For an approved return to the original installation, keep the terminal interactive for both user confirmations. Für die bestätigte Rückkehr zur Originalinstallation das Terminal für beide Eingaben des Nutzers interaktiv lassen.

```sh
python3.8 -I -B "$maintenance_launcher" restore-stock
```

For an interrupted initial installation before maintenance setup, check the base `status` and obtain approval first. Bei unterbrochener Erstinstallation vor der Wartung zuerst den Basis-`status` prüfen und die Freigabe einholen.

```sh
python3.8 -Es -B /usr/data/k1c-moonraker-tool/tools/install.py rollback
```
