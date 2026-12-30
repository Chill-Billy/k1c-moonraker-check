# K1C Moonraker installer

[Deutsch](README.de.md) · [Assisted setup and maintenance](ASSISTED-SETUP.md) · [Changelog](CHANGELOG.md)

Version v0.2.0 provides the installer, its Python 3.13 runtime, offline wheels and maintenance tools in one ZIP. The setup command identifies the printer's state and performs the matching steps. Keep using the normal Moonraker row in Mainsail or Fluidd for a target the tool has prepared.

If you use Codex, Claude, ChatGPT or another assistant, give it this README and the [assisted setup guide](ASSISTED-SETUP.md). The assistant can perform the checks and run the approved steps. You confirm changes to the printer and authenticate in your own client when needed.

> **Known issue in v0.2.0.** During a K1C test of the v39-to-v41 update, Mainsail reported completion while Moonraker stayed offline. If you already have managed v39 and the `k1c_moonraker_check` row, you can update that row independently. Keep Moonraker on v39 until the automatic restart is fixed. If a v41 transition is already prepared, use the [managed rollback](#recover-or-return-to-the-original-installation) to restore the v39 pin.

## Install from one ZIP

1. Use `k1c-moonraker-installer-v0.2.0.zip` and `SHA256SUMS.txt` from the same release. On your computer, compare the ZIP's SHA-256 with the checksum file and extract the ZIP. Keep the inner archives in `bundle/` as supplied. If you also want to verify the contents of the offline bundle on the computer, run `python -I -B tools/setup.py verify-bundle` from the extracted folder.
2. Use your existing SFTP access to transfer the whole extracted folder to a new directory on the printer's data partition, for example `/usr/data/k1c-moonraker-setup-v0.2.0`. In your root SSH session, change to the directory containing `tools/` and `bundle/`. Keep Klipper ready and the printer idle. Finish active or paused prints and confirm that the heater targets are zero, the job queue is empty and any running update has finished.
3. Check the detected profile and the plan. Review the current version and any indicated target before proceeding. Setup stops if it finds an unsupported installation or an unexpected change.

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py check
   ```

4. Run this command when you are ready for setup to change the printer. It checks the plan again before carrying it out. Setup can restart Moonraker and briefly disconnect the interface.

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py install
   ```

On a fresh installation, the data partition needs about 264 MiB free after the upload, including staging space and a reserve. Setup uses `bundle/` at the package root by default. `--bundle` is optional and selects a different directory containing the same verified assets. Setup keeps the verified tools for maintenance under `/usr/data/k1c-moonraker-tool`. Keep your ZIP and the printer's recovery files.

## Supported starting states

The installer checks for a Creality K1C on firmware `1.3.3.46`. An original installation must use the supported Guilouz launcher, the `supervisord_cli` service provider and a clean, regular Git checkout from `Arksine/moonraker`. It must have the expected Moonraker data layout and a `moonraker.conf` with no includes or pre-existing `[update_manager moonraker]` override.

| State before setup | Setup action |
| --- | --- |
| Original v35, `43264ce144209740d7e6c6968f52f42cfacd74e6` | Installs the managed runtime and performs the exact single update to the base target v39. |
| Original v39, `44c800f5b01becb9d98e45ce5defc83baa16139f` | Installs the managed runtime on v39. |
| Managed v35 with the original v39 pin and recovery record | Finishes the initial update if no earlier request is pending. |
| Supported active managed v39 (commit above) or v41 (`c390c46f04149ca5960b5bc40f4576573e1b0e66`) | Reuses the verified managed runtime and its recovery state. |

The exact v35 commit is the oldest supported stock starting point. v0.11.0-0, v0.11.0-31 and other stock commits fall outside the installation profile.

On an original v35 installation where the exact v39 commit is missing locally, `check` verifies the offline assets and reports `target_fetch_required`. After you run `install`, setup fetches that exact commit over HTTPS from the official Moonraker repository and then checks the full profile. Setup handles the fetch itself.

Setup registers the separate `k1c_moonraker_check` tool row. The printer needs network access to the official public repositories for registration and source updates. When setup reports `status: prepared` and `gui_ready: true`, check its exact `target` in Mainsail under **Machine → Update Manager**, or in Fluidd's Update Manager. Update only the **Moonraker** row and run `verify` after reconnecting. If setup reports that it is waiting for a profile, the current Moonraker pin remains active.

The `k1c_moonraker_check` row follows stable releases of the tool in its own checkout. Stable tool tags and releases can appear there. Untagged development commits are outside that channel. The tool row updates this separate checkout. The **Moonraker** row installs the prepared Moonraker target. Other configured applications follow their own update settings.

## Check and apply later Moonraker updates

After updating `k1c_moonraker_check` to a new stable tool release, run the same setup action from the tool checkout to check and prepare the next eligible GUI target. It rechecks the active managed installation and reuses the existing base. Moonraker's update button has no built-in preflight hook for this installer. Run setup for each new target, then use the normal **Moonraker** update when setup reports `status: prepared` and `gui_ready: true`.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py install
```

To inspect an exact target or use the combined SSH update, use the maintenance launcher. If the checkout launcher is unavailable, use `/usr/data/k1c-moonraker-tool/tools/maintenance.py` for those actions.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check
```

The check looks for the official upstream target independently of the current pin. The exact v39-to-v41 transition is covered by a tested profile. A later commit at the official upstream branch tip can qualify automatically if it is a fast-forward, the Python and system dependency files are identical and changes are limited to allowed, non-executable documentation. Code, dependency or system changes need a reviewed profile. Matching Python packages alone do not verify compatibility. `target_not_local` means the target needs to be fetched and checked. `waiting_for_profile` means the current pin stays active.

For the combined SSH update, review the full target hash from `check` and set `target_commit` to that hash in the same session. This example checks the tested v41 target. Use `update --target` after confirming the transition. It prepares the target, performs the single Moonraker update and verifies the result.

```sh
target_commit=c390c46f04149ca5960b5bc40f4576573e1b0e66
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check --target "$target_commit"
```

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py update --target "$target_commit"
```

For a target already prepared by setup, use the `apply` action to run the single update from SSH.

After the UI update, run the following command and check for the exact target, ready Klipper and passing offline package checks. If the connection drops during either route, reconnect and verify before taking another action.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py verify
```

## Recover or return to the original installation

Use the recovery action that fits the recorded state. The local launcher also accepts these actions if the checkout is unavailable.

`rollback-managed` restores the previous managed commit and pin and keeps the managed runtime.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py rollback-managed
```

`restore-stock` returns to the original Python environment, configuration and launcher. It requires an interactive terminal and two distinct confirmations. Enter `yes` or `ja`, then enter `RESTORE STOCK`.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py restore-stock
```

Both recovery paths preserve the current print history. If setup is interrupted, reconnect and run `tools/setup.py check` from the extracted installer folder. For `initial_pending` or `transition_pending`, keep the output and recovery files and follow the reported recovery instruction before another install or update.

## Validation and licensing

The base installation on stock v39, an earlier v35-to-v39 pilot, and the managed v39 → v41 → v39 transition were tested on a Creality K1C. Those device tests checked Klipper, package consistency and print history. Mainsail and Fluidd showed the separate tool and Moonraker rows. Local tests also cover the combined setup flow for supported starting states and failure cases.

The installer is available under the [MIT license](LICENSE). The bundled components have their own licenses. The v0.2.0 release provides `k1c-moonraker-installer-corresponding-source.tar.gz` as a separate download for the corresponding third-party sources and build changes. Use the installer ZIP for setup.
