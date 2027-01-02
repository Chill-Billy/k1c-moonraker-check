# K1C Moonraker Check

Installation, diagnosis and managed Moonraker updates for supported Creality K1C setups.

Maintained by Chill-Billy.

[Deutsch](README.de.md) · [FAQ](FAQ.md) · [Assisted setup and maintenance](ASSISTED-SETUP.md) · [Changelog](CHANGELOG.md)

[Download the stable v0.2.2 installer and its checksum](https://github.com/Chill-Billy/k1c-moonraker-check/releases/tag/v0.2.2).

The installer provides the Python 3.13 runtime, offline wheels and maintenance tools in one ZIP. Setup detects the printer's starting state. You install a prepared update using the **Moonraker** row in Mainsail or Fluidd.

If you use Codex, Claude, ChatGPT or another assistant, give it this README and the [assisted setup guide](ASSISTED-SETUP.md). The assistant can perform the checks and run the approved steps. You confirm changes to the printer and authenticate in your own client when needed.

On my K1C, v0.2.2 passed direct migration to v41 from the exact original v31, v35 and v39 builds. It also passed adoption of original v41 on the same commit. Rollback preserved the print history in all four cases. The [validation results](#validation-and-licensing) include the five older starting builds tested in WSL.

## Pillow errors during Moonraker updates

If a Moonraker update on your Creality K1C keeps downloading older Pillow source archives or fails while preparing Pillow metadata, check your starting profile first. On supported Guilouz setups, this installer uses prebuilt offline wheels to avoid building Pillow on the printer.

For a first installation, compare your K1C firmware and exact Moonraker commit with the [supported starting states](#supported-starting-states).

If Moonraker fails to start and its log shows `ModuleNotFoundError: No module named 'dbus_fast'`, start with the [read-only diagnosis](#diagnose-without-moonraker).

## Install from one ZIP

1. Use `k1c-moonraker-installer-v0.2.2.zip` and `SHA256SUMS.txt` from the same approved package. On your computer, compare the ZIP's SHA-256 with the checksum file and extract the ZIP. Keep the inner archives in `bundle/` as supplied. If you also want to verify the contents of the offline bundle on the computer, run `python -I -B tools/setup.py verify-bundle` from the extracted folder.
2. Use your existing SFTP access to transfer the whole extracted folder to a new directory on the printer's data partition, for example `/usr/data/k1c-moonraker-setup-v0.2.2`. In your root SSH session, change to the directory containing `tools/` and `bundle/`. Keep Klipper ready and the printer idle. Finish active or paused prints and confirm that the heater targets are zero, the job queue is empty and any running update has finished.
3. Check the detected profile and the plan. Review the current version and any indicated target before proceeding. Setup stops if it finds an unsupported installation or an unexpected change. If Moonraker is unavailable, start with the [read-only diagnosis](#diagnose-without-moonraker).

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py check
   ```

4. Run this command when you are ready for setup to change the printer. It checks the plan again before carrying it out. Setup can restart Moonraker and briefly disconnect the interface.

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py install
   ```

   To opt in to automatic preparation during this installation, add `--enable-auto` to `install`. Review [automatic preparation](#automatic-preparation) first.

On a fresh installation, the data partition needs about 264 MiB free after the upload, including staging space and a reserve. Adoption and direct migration to the managed v41 runtime also reserve the size of the SQLite database for its backup. Setup uses `bundle/` at the package root by default. `--bundle` is optional and selects a different directory containing the same verified assets. Setup keeps the verified tools for maintenance under `/usr/data/k1c-moonraker-tool`. Keep your ZIP and the printer's recovery files.

## Supported starting states

The installer checks for a Creality K1C on firmware `1.3.3.46`. An original installation must use the supported Guilouz launcher, the `supervisord_cli` service provider and a clean, regular Git checkout from `Arksine/moonraker`. It must have the expected Moonraker data layout and a `moonraker.conf` with no includes or pre-existing `[update_manager moonraker]` override.

| State before setup | Setup action |
| --- | --- |
| Original v0.9.3-77, `ccbfd6498941cb4d8b49d192c8dd34feacfbe84a` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v0.9.3-87, `06cdffa169109f5ca1309903ad0ee7c2f7f62111` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v0.9.3-130, `5b92e52e296d99ce43d1612ae83fb588ae47fc27` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v0.9.3-140, `bac55c65f84315ff5a3ba2e02a8fb9aff461ec4b` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v0.11.0-0, `985c1d0bbeb90bc057d34a232c9dc3b05e0c6c8d` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v31, `e0942594efb1c141ba2ff004257f5833aae21e28` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v35, `43264ce144209740d7e6c6968f52f42cfacd74e6` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v39, `44c800f5b01becb9d98e45ce5defc83baa16139f` | Migrates directly to the pinned v41 with the shared runtime after validating the SQLite layout. |
| Original v41, `c390c46f04149ca5960b5bc40f4576573e1b0e66` | Validates the SQLite layout and starts the managed runtime on the same v41 commit. |
| Existing managed v31 or v35 with the original v39 pin and matching recovery record | Completes the initial update to v39 if no earlier request is pending. |
| Supported active managed v39 (commit above) or v41 (`c390c46f04149ca5960b5bc40f4576573e1b0e66`) | Reuses the verified managed runtime and its recovery state. |

The eight direct migrations and v41 adoption share the runtime and wheels from the same ZIP. For a fresh installation from one of the eight original commits, `strategy: direct_to_v41` switches directly to the exact v41 commit. `strategy: adopt_v41` keeps the original v41 commit and starts it with the managed runtime. After either route, run `check` again and compare `current` with the exact v41 commit. Setup keeps the original checkout state and Python environment for recovery. Both routes require the reviewed SQLite history and totals tables. An LMDB-only database, a differing schema or a fork needs its own migration review.

If the exact target commit is missing from a supported original installation, `check` verifies the offline assets and reports `target_fetch_required` with the target for that starting state. On `install`, setup fetches that exact commit over HTTPS from the official Moonraker repository and checks the full profile.

Setup registers the separate `k1c_moonraker_check` tool row. The printer needs network access to the official public repositories for registration and source updates. When setup reports `status: prepared` and `gui_ready: true`, check its exact `target` in Mainsail under **Machine → Update Manager**, or in Fluidd's Update Manager. Update only the **Moonraker** row and run `verify` after reconnecting. If setup reports that it is waiting for a profile, the current Moonraker pin remains active.

The `k1c_moonraker_check` row follows stable releases of the tool in its own checkout. Stable tool tags and releases can appear there. Untagged development commits are outside that channel. The tool row updates this separate checkout. The **Moonraker** row installs the prepared Moonraker target. Other configured applications follow their own update settings.

## Diagnose without Moonraker

If Moonraker is stopped or its API is unreachable, run this from the extracted installer in your authorized root SSH session. The command works with an unreadable recovery record and uses local, read-only checks. It reports a next step for review.

```sh
/usr/bin/python3.8 -I -B tools/setup.py diagnose
```

The JSON report uses fixed labels for the service process, launcher, Python environment, database and recovery. `commit` is the full local Moonraker commit or `null`. `reviewed_commit` indicates a match with the installer's list of exact starting commits. `firmware` reports supported version `1.3.3.46` or a status label. `database` identifies an SQLite header or a non-empty LMDB file at the expected location. `mixed` indicates both. The normal setup check verifies service readiness and the full profile before installation.

| `next_step` | Action |
| --- | --- |
| `review_recovery` | Keep the recovery files and inspect the recorded state before any new installation. |
| `review_stopped_service` | Inspect why Moonraker is stopped or could not be identified. |
| `run_setup_check` | Run the normal `check` with Moonraker and Klipper ready. |
| `review_setup` | Compare the local installation with the supported profile and resolve differences. |

## Check and apply later Moonraker updates

### Automatic preparation

For a supported managed installation, run the command below once the current tool is in its registered checkout. This opts in to a background service. For a fresh install, use `tools/setup.py install --enable-auto` from the extracted installer instead.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py enable-auto
```

The service checks the exact target at the tip of the official upstream branch after it starts and about every five minutes. It prepares an eligible target only while the printer is idle, with no active or paused print and an empty job queue. Making the offer available can reload Moonraker and briefly disconnect Mainsail or Fluidd. The same compatibility rules as the manual route apply. If the check cannot establish eligibility, it leaves the current checkout and pin in place. You still confirm the prepared target in the normal **Moonraker** row to install the update.

For details on the printer, run `tools/setup.py check` from the registered checkout over your authorized SSH connection. To switch off automatic preparation, run the following command. The service stops. If an offer is still pending, setup restores the prior pin when it can do so safely or reports that the pending transition needs attention. Inspect `check` before acting on a pending transition.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py disable-auto
```

### Manual preparation and SSH updates

For manual preparation, run the setup action from the tool checkout for each new target. It rechecks the active managed installation and reuses the existing base. Use the normal **Moonraker** row when setup reports `status: prepared` and `gui_ready: true` for the intended target.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py install
```

To inspect an exact target or use the combined SSH update, use the maintenance launcher. If the checkout launcher is unavailable, use the launcher from the installed tool version. For v0.2.2, use `/usr/data/k1c-moonraker-tool/v0.2.2/tools/maintenance.py` for those actions.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check
```

The check looks for the official upstream target independently of the current pin. For an existing managed v39 installation, the exact transition to v41 is covered by a tested profile. A later commit at the official upstream branch tip can qualify automatically if it is a fast-forward, the Python and system dependency files are identical and changes are limited to allowed, non-executable documentation. Code, dependency or system changes need a reviewed profile. Matching Python packages alone do not verify compatibility. `target_not_local` means the target needs to be fetched and checked. `waiting_for_profile` means the current pin stays active.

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

Use the recovery action that fits the recorded state. The versioned local launcher also accepts these actions if the checkout is unavailable. Before `rollback-managed`, run `disable-auto` if you want to stop the background service from offering the update again.

`rollback-managed` restores the previous managed commit and pin and keeps the managed runtime.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py rollback-managed
```

`restore-stock` returns to the original Moonraker commit, Python environment, configuration and launcher. For an adopted original v41 installation, the commit stays at v41. It requires an interactive terminal and two distinct confirmations. Enter `yes` or `ja`, then enter `RESTORE STOCK`.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py restore-stock
```

Both managed recovery paths preserve the current print history. If setup is interrupted, reconnect and run `tools/setup.py check` from the extracted installer folder. For `initial_pending` or `transition_pending`, keep the output and recovery files and follow the reported recovery instruction before another install or update.

If an interrupted v41 adoption or direct migration leaves Moonraker stopped, use the [read-only diagnosis](#diagnose-without-moonraker) and run the installed base installer's `status`. Use `rollback` to restore the previous installation once the printer is idle and the recovery checks pass. For v0.2.2 the installer is `/usr/data/k1c-moonraker-tool/v0.2.2/tools/install.py` and uses `/usr/bin/python3.8 -I -B`. If activation detected a history change, retain the live database and its safety copy before attempting recovery.

## Validation and licensing

On my K1C, v0.2.2 ran on reconstructed original installations using their exact checkouts, original Python environments and launchers, and a copy of the print database. Original v31, v35 and v39 each migrated directly to v41 and rolled back to the same starting commit. Original v41 adopted the managed runtime and returned to the original environment on the same commit. Print history and totals survived all four round trips. The read-only diagnosis also ran with Moonraker stopped. After the tests, I restored the previous managed v41 setup.

All 145 installer and maintenance tests passed in Windows Subsystem for Linux (WSL). The five older starting commits, v0.11.0-0, v0.9.3-77, v0.9.3-87, v0.9.3-130 and v0.9.3-140, were tested through v41 and back in WSL using real Moonraker and simulated print events. Print history and totals survived each round trip.

Earlier device tests covered a stock v39 installation, a v35-to-v39 pilot and a managed v39 → v41 → v39 round trip. The v0.2.0 Mainsail test exposed a Moonraker restart failure. With v0.2.1, Mainsail and Fluidd both showed the automatically prepared v41 offer. I applied it in Mainsail and verified the automatic Moonraker restart. A separate printer reboot confirmed that the automatic offer service starts on its own.

Before future tool releases, I will continue to test the current managed update workflow on my own K1C and document the scope of the device tests. I aim to review relevant Moonraker changes and make any necessary tool updates available as soon as I can.

The installer is available under the [MIT license](LICENSE). The bundled components have their own licenses. The separate `k1c-moonraker-installer-corresponding-source.tar.gz` archive contains the corresponding third-party sources and build changes. Use the installer ZIP for setup.
