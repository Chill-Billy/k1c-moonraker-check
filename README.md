# K1C Moonraker installer

[Deutsch](README.de.md) · [Guide for Codex, Claude and other assistants](ASSISTED-SETUP.md#english)

The installer gives Moonraker a dedicated Python 3.13 environment and an offline wheelhouse on a supported Creality K1C. It adds a restart hook for the Moonraker service and establishes the managed v39 profile. The v0.2.0 maintenance tool checks later targets and prepares the exact commit for an individual Moonraker update in Mainsail, Fluidd or the CLI.

## Start here

- **The managed v0.1.0 base is already running with Moonraker v39.** Go directly to [Set up the v0.2.0 maintenance tool](#set-up-the-v020-maintenance-tool).
- **First installation.** Start with [Prepare the offline bundle](#prepare-the-offline-bundle). Set up the v0.1.0 base and reach Moonraker v39 first. Then set up the maintenance tool.

If you use **Codex, Claude, ChatGPT or another AI assistant with terminal access**, give it this README and the [bilingual guide for assistants](ASSISTED-SETUP.md#english). The guide covers the full workflow from the first check to the verified update. The assistant carries out the available steps. You confirm changes to the printer and sign in yourself if needed.

## Supported installation profile

- Creality K1C firmware `1.3.3.46` with the original Guilouz Moonraker launcher, stock virtual environment and `supervisord_cli` service provider.
- A regular Git checkout from `Arksine/moonraker` with clean tracked files. The base installer needs the exact v39 commit to be available locally.
- A stock Moonraker data layout and a `moonraker.conf` with no includes or existing `[update_manager moonraker]` section.
- Moonraker connected to a ready, idle Klipper. Finish active or paused prints, clear the job queue, wait for both heater targets to reach zero and let other updates finish. Keep the printer idle throughout installation, update and rollback.

The installer stops when it detects an unsupported profile or an unexpected change. Keep existing extensions and settings in place if a check fails.

### Supported Moonraker versions

| Starting point | v0.1.0 base installer (`check`, `install`) | v0.2.0 maintenance tool |
|---|---|---|
| Stock installation on `v0.11.0-35-g43264ce` | Oldest supported starting commit. Install the base, then complete the first individual update to v39. | Set up after reaching managed v39. |
| Stock installation on `v0.11.0-39-g44c800f` | Supported. Install the base. Moonraker is already at the first target. | Set up after installing the base. |
| v39 managed by v0.1.0 | The base is active. | Supported starting point for `check`, `register-tool` and the profiled update to v41. |
| `v0.11.0-41-gc390c46` managed by the tool | Use v0.2.0 maintenance. | Supported with the recorded transition. Later targets are checked separately. |
| Earlier or other starting commits such as `v0.11.0-0`, `v0.11.0-31` or a stock installation on v41 | Outside the base profile. | Requires a compatible active base and a managed version. |

The base installer recognizes full starting commits `43264ce144209740d7e6c6968f52f42cfacd74e6` (v35) and `44c800f5b01becb9d98e45ce5defc83baa16139f` (v39). Its only Moonraker update target is v39. The table applies to the listed Git commits on the K1C profile described above. `verify-bundle` checks the package files on your computer. `check` on the K1C determines whether the device profile is eligible.

## Prepare the offline bundle

For a fresh installation, use the [v0.1.0 base installer](https://github.com/Chill-Billy/k1c-moonraker-check/releases/tag/v0.1.0) and its matching offline bundle. Keep the following three files together in a directory called `bundle` next to `tools/` and `profile.json`. Preserve the inner archives as supplied.

- `k1c-moonraker-runtime.tar.gz`
- `k1c-moonraker-wheels.tar.gz`
- `requirements-cp313-linux-mips.txt`

Use your existing SFTP connection to copy `tools/`, `profile.json` and `bundle/` to `/usr/data/k1c-moonraker-tool`. Documentation, license texts and corresponding source can stay on your computer. Open a root SSH session, change to `/usr/data/k1c-moonraker-tool` and use the firmware's `python3.8` for the commands below.

## Check and install

If the Moonraker entry in Mainsail has stale update information, refresh the list while the printer is idle. Then run the bundle and printer checks in the SSH session.

```sh
python3.8 -Es -B tools/install.py verify-bundle --bundle ./bundle
python3.8 -Es -B tools/install.py check
```

The first command verifies the offline files against `profile.json` and reports the unpacked size. The second checks the device, the service and its Git checkout. Continue only after both commands succeed. The installer checks free space before staging the payload, backs up the active configuration, launcher and print database, and restarts Moonraker. Mainsail may briefly lose its connection.

The installer requires about 264 MiB free on the data partition after copying the files. That includes temporary staging room and a free-space reserve. The installer clears its internal archive copies. Keep the offline archive on your computer for future use and the small installer directory on the printer for `status` and `rollback`. You can remove the transferred `bundle/` after successful installation.

```sh
python3.8 -Es -B tools/install.py install --bundle ./bundle
python3.8 -Es -B tools/install.py status
```

After installation, confirm that the recorded phase is `active`, Mainsail reconnects and Klipper reports ready. If a command stops with an error, keep the recovery files and follow the recovery section.

## Complete the initial Moonraker update to v39

The profile pins Moonraker's own update entry. The existing entries for Mainsail itself, Klipper and extensions continue to follow their separate settings. Automatic refresh checks which versions are available. Installing the tested Moonraker version is a separate action.

On v0.11.0-35, refresh the list in Mainsail under **Machine → Update Manager** or in Fluidd's Update Manager. Check the Moonraker target is v0.11.0-39 and select **Update** on the **Moonraker** row. If v0.11.0-39 is already installed, the initial profile is at its target. Moonraker contacts its configured Git upstream during the individual update. Python packages come from the offline wheelhouse.

Wait for the interface to reconnect after the service restart. Confirm Moonraker v0.11.0-39, Klipper ready and the expected print history. Run `status` again to verify that the short commit is `44c800f5` and that the offline requirements are satisfied. If the connection drops during the update, check the installed state before taking another action.

## Set up the v0.2.0 maintenance tool

With the active managed v39 profile, download `k1c-moonraker-maintenance-v0.2.0.zip` and `SHA256SUMS.txt`. Keep both files in the same folder. In PowerShell, `Get-FileHash ./k1c-moonraker-maintenance-v0.2.0.zip -Algorithm SHA256` shows the checksum for comparison. On Linux, `sha256sum -c SHA256SUMS.txt` checks the ZIP against the published checksum. If it matches, extract the archive and use SFTP to copy these two paths.

| From the maintenance ZIP | Destination on the K1C |
|---|---|
| `k1c_maintenance/` | `/usr/data/k1c-moonraker-tool/k1c_maintenance/` |
| `tools/maintenance.py` | `/usr/data/k1c-moonraker-tool/tools/maintenance.py` |

If your v0.1.0 installer files are in a different directory, first copy `tools/` and `profile.json` from the original v0.1.0 ZIP into `/usr/data/k1c-moonraker-tool`. The maintenance procedure uses the existing runtime and offline wheels. Keep the recovery files.

Use the firmware's Python 3.8 in an existing root SSH session. You can check the available Moonraker target with the ZIP launcher before registering the tool.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool/tools/maintenance.py check
```

`check` reads the current state without changing the pin. An unknown update target can wait for a profile while you register the separate tool row. Before registering, confirm Klipper is ready, the printer is idle, both heater targets are zero, the job queue is empty and any running update has finished.

### Register the separate tool update row

With managed v39 active, run this once to add `k1c_moonraker_check` to the Update Manager in Mainsail and Fluidd.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool/tools/maintenance.py register-tool
```

Registration clones the official public tool repository into `/usr/data/k1c-moonraker-tool-source`, adds the row and restarts Moonraker with its existing pin. It requires the printer to reach the repository. After reconnecting, confirm that the Update Manager shows `k1c_moonraker_check` and **Moonraker** still shows v39. The tool row updates this separate checkout on the stable channel. The **Moonraker** row installs the prepared Moonraker target.

## Maintain Moonraker from v39 onward

Use the commands below from the registered checkout once it contains the published v0.2.0 tool. The ZIP launcher at `/usr/data/k1c-moonraker-tool/tools/maintenance.py` also accepts these actions and remains available locally for recovery.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check
```

The check looks for the official upstream target independently of the current pin. It reports whether the exact transition is eligible. The known device-tested transition is v39 to `c390c46f04149ca5960b5bc40f4576573e1b0e66` (v0.11.0-41). A later commit at the official upstream branch tip can qualify automatically if it is a fast-forward, the Python and system dependency files are identical and changes are limited to allowed, non-executable documentation. Code, dependency or system changes need a reviewed profile. Python package equality is one part of that review. If the check reports `target_not_local`, `prepare` or `update` can fetch the exact official commit and evaluate it. When the tool reports that it is waiting for a profile, leave the current pin in place. Installing a new commit requires an update action.

Review the exact commit reported by the check. The commands below use the tested v41 target. Choose one update route after confirming the target.

```sh
target_commit=c390c46f04149ca5960b5bc40f4576573e1b0e66
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check --target "$target_commit"
```

- **Mainsail or Fluidd.** Run `prepare` to check the target offline, save recovery data, change the pin and restart Moonraker on the current commit. Once preparation succeeds, refresh the Update Manager and confirm the exact prepared target. Update the **Moonraker** row and run `verify` after reconnecting.

  ```sh
  python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py prepare --target "$target_commit"
  ```

  Run this check after the update and reconnection.

  ```sh
  python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py verify
  ```

- **SSH.** `update` prepares the target, triggers the single Moonraker update and verifies the result. If the connection ends during either route, use `verify` to check the installed commit, offline packages and Klipper before taking another action.

  ```sh
  python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py update --target "$target_commit"
  ```

## Recover or roll back

Keep the installer files and the recovery files created on the printer. Choose one recovery action. Both preserve the current print history.

`rollback-managed` restores the preceding managed commit and pin and keeps the managed runtime.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py rollback-managed
```

`restore-stock` returns to the original Python environment, configuration and launcher. It requires an interactive terminal and two distinct confirmations. Enter `yes` or `ja` first, then `RESTORE STOCK`.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py restore-stock
```

If the checkout launcher is unavailable, run the chosen action with the local ZIP launcher. For example, the following performs the same confirmed return to stock.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool/tools/maintenance.py restore-stock
```

For an interrupted v0.1.0 base installation before maintenance setup, use the original installer recovery in `/usr/data/k1c-moonraker-tool`. Check the recorded phase first. The rollback command requires an installer recovery record. Keep the printer idle and the job queue empty before recovery.

```sh
python3.8 -Es -B tools/install.py status
python3.8 -Es -B tools/install.py rollback
python3.8 -Es -B tools/install.py status
```

Rollback restores the Moonraker checkout, environment, configuration and launcher from before installation. It verifies the current print history and leaves the live database in place, including jobs recorded after installation. If Moonraker is stopped, rollback requires a ready local Klipper socket and verifies print and heater state directly. It stops if the printer state cannot be verified or the configuration would load queued jobs on startup. Recovery records are retained. The final status should report `rolled-back`. If the command reports a changed configuration, unknown state or incomplete recovery, preserve the files and stop for review.

## Validation and licensing

The assembled installer with Python 3.13.18 and pip 26.3.1 was installed on a K1C running firmware 1.3.3.46 and Moonraker v0.11.0-39. The device test covered installation, service restart, offline package checks and rollback with Moonraker stopped. The installation used approximately 96 MiB more disk space than the original environment on that device.

The v35-to-v39 update was tested on the K1C with an earlier pilot build of the runtime and restart hook. Local tests of the published installer's profile check accepted v35 and v39 and rejected earlier example versions. A separate dependency-change test used Moonraker's real update manager with a test extension and local wheels. In the missing-wheel case the API returned success and Git advanced while the old package stayed installed. [Dependency-change test](https://github.com/Chill-Billy/k1c-moonraker-check/blob/v0.1.0/tests/probe_update_dependency.py)

The managed v39-to-v41 single update and rollback to v39 were also tested on the K1C. Verification covered the exact commit and pin, Klipper readiness, offline packages, local extensions and the current print history. The maintenance test exercised the stock recovery confirmation guards. Full stock recovery was tested separately with the initial installer.

The installer is available under the [MIT license](LICENSE). The v0.1.0 base release includes `k1c-moonraker-installer-corresponding-source.tar.gz` with the sources and build changes for bundled components. [Third-party notices and source index](https://github.com/Chill-Billy/k1c-moonraker-check/blob/v0.1.0/licenses/README.md)
