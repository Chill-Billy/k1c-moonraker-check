# K1C Moonraker installer

[Deutsch](README.de.md) · [Assisted installation](ASSISTED-INSTALL.md)

The installer gives Moonraker a dedicated Python 3.13 environment and an offline wheelhouse on a supported Creality K1C. It adds a restart hook for the Moonraker service and pins the built-in updater to one exact commit. Use the individual Moonraker row in Mainsail under **Machine → Update Manager**.

## Supported profile

- Creality K1C firmware `1.3.3.46` with the original Guilouz Moonraker launcher, stock virtual environment and `supervisord_cli` service provider.
- A regular Git checkout from `Arksine/moonraker` with clean tracked files. The installed commit must be `43264ce144209740d7e6c6968f52f42cfacd74e6` (v0.11.0-35) or `44c800f5b01becb9d98e45ce5defc83baa16139f` (v0.11.0-39). The latter is the only supported update target and its Git object must be available locally.
- A stock Moonraker data layout and a `moonraker.conf` with no includes or existing `[update_manager moonraker]` section.
- Moonraker connected to a ready, idle Klipper. Finish active or paused prints, clear the job queue, wait for both heater targets to reach zero and let other updates finish. Keep the printer idle throughout installation, update and rollback.

The installer stops when it detects an unsupported profile or an unexpected change. Keep existing extensions and settings in place if a check fails. The commit pin limits this installation to v0.11.0-39. A later Moonraker release needs a separately checked profile and offline bundle.

## Prepare the offline bundle

Use the installer files and matching assets from the same distribution. Keep the following three files together in a directory called `bundle` next to `tools/` and `profile.json`. Preserve the two inner archives as supplied. If the matching assets are unavailable, stop at this step.

- `k1c-moonraker-runtime.tar.gz`
- `k1c-moonraker-wheels.tar.gz`
- `requirements-cp313-linux-mips.txt`

Use your existing SSH or SFTP connection to copy `tools/`, `profile.json` and `bundle/` to a directory on the printer's data partition. Documentation, license texts and corresponding source can stay on your computer. Open a root SSH session and change to the directory containing `tools/` and `profile.json`. Use the firmware's `python3.8` for the commands below.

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

## Use Mainsail for the individual update

The profile pins Moonraker's own update entry. The existing entries for Mainsail itself, Klipper and extensions continue to follow their separate settings. Automatic refresh checks which versions are available. Installing the tested Moonraker version is a separate action.

On v0.11.0-35, refresh the update list in **Machine → Update Manager**, check the Moonraker target is v0.11.0-39 and select **Update** on the **Moonraker** row. If v0.11.0-39 is already installed, this profile is at its target. Moonraker contacts its configured Git upstream during the individual update. Python packages come from the offline wheelhouse. The **Update All** control is outside this procedure.

Wait for Mainsail to reconnect after the service restart. Confirm Moonraker v0.11.0-39, Klipper ready and the expected print history. Run `status` again to verify that the short commit is `44c800f5` and that the offline requirements are satisfied. If the connection drops during the update, check the installed state before taking another action.

## Recover or roll back

Keep the installer files and the recovery files created on the printer. Use the same root SSH connection and start by checking the recorded phase. The rollback command requires an installer recovery record. When Moonraker is reachable, keep the printer idle and clear the queue before following the rollback procedure.

```sh
python3.8 -Es -B tools/install.py status
python3.8 -Es -B tools/install.py rollback
python3.8 -Es -B tools/install.py status
```

Rollback restores the Moonraker checkout, environment, configuration and launcher from before installation. It verifies the current print history and leaves the live database in place, including jobs recorded after installation. If Moonraker is stopped, rollback requires a ready local Klipper socket and verifies print and heater state directly. It stops if the printer state cannot be verified or the configuration would load queued jobs on startup. Recovery records are retained. The final status should report `rolled-back`. If the command reports a changed configuration, unknown state or incomplete recovery, preserve the files and stop for review.

## Validation and licensing

The assembled installer with Python 3.13.18 and pip 26.3.1 was installed on a K1C running firmware 1.3.3.46 and Moonraker v0.11.0-39. The device test covered installation, service restart, offline package checks and rollback with Moonraker stopped. The installation used approximately 96 MiB more disk space than the original environment on that device.

The v35-to-v39 Moonraker single update was tested separately with the dedicated runtime and restart hook. Those two commits have the same Python requirements. A separate [dependency-change test](tests/probe_update_dependency.py) used Moonraker's real update manager with a synthetic Git extension and local Wheel files. It checked the new package version after the update. In the missing-Wheel case the API returned success and Git advanced while the old package stayed installed.

See the [MIT license](LICENSE) for the installer and the [third-party notices and source index](licenses/README.md) for bundled components. The `k1c-moonraker-installer-corresponding-source.tar.gz` distribution asset contains the corresponding sources and build changes identified in the notices.
