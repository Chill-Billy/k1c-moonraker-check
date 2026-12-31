# Changelog

[Deutsch](CHANGELOG.de.md) · English

## v0.2.2 (unreleased)

- Adopt the exact original Guilouz v41 commit with the managed runtime. The commit stays at v41 through setup and stock recovery.
- Add direct migrations to the exact v41 commit from eight reviewed stock commits, v31, v35, v39, v0.11.0-0, v0.9.3-77, v0.9.3-87, v0.9.3-130 and v0.9.3-140. Adoption and direct migrations use the same offline runtime and packages, keep the original environment for recovery and verify print history and totals.
- Add `tools/setup.py diagnose` for read-only local checks when Moonraker is unavailable or the recovery record is unreadable. The report uses fixed labels and the local commit hash when available.
- Record the installed recovery base so v41 adoption, direct migrations and existing managed v39 installations keep their respective rollback paths. Preserve existing recovery tools and keep the new installer and automatic-offer tools in a separate versioned snapshot.
- See the [validation results](README.md#validation-and-licensing) for the device and WSL test scope.

## v0.2.1 (2026-12-30)

### Added

- An opt-in background service checks eligible Moonraker targets after startup and at roughly five-minute intervals. It prepares an offer while the printer is idle. You confirm the update in the normal **Moonraker** row in Mainsail or Fluidd.
- Use `tools/setup.py install --enable-auto` on a fresh install or `tools/setup.py enable-auto` from the updated tool checkout on a managed installation. `disable-auto` stops the service and restores the previous pin for a pending offer when safe. `check` reports the local state.
- The versioned maintenance launcher remains available on the printer if the separate Git checkout is unavailable.

### Changed

- The restart worker waits for the previous Moonraker process to exit before starting the service again. A managed K1C automatically offered v41 from v39 in Mainsail and Fluidd. The single Moonraker update in Mainsail restarted the service automatically, with Klipper ready and the print history, Python runtime and local extensions preserved.

## v0.2.0

### Added

- A single installer ZIP contains the Python 3.13 runtime, offline wheels, and maintenance tools. `tools/setup.py check` identifies the starting state. `tools/setup.py install` rechecks it, sets up a supported stock installation, or reuses a supported managed installation and its recovery records.
- On the supported stock v35 profile, setup can fetch the exact v39 base commit from the official Moonraker repository when the object is missing locally. It checks the full profile after the fetch before continuing with the base installation.
- The separate `k1c_moonraker_check` entry in Mainsail or Fluidd follows stable tool releases. The **Moonraker** entry remains the control for installing a prepared Moonraker target.
- Maintenance supports the exact managed v39-to-v41 profile and a rollback to the previous managed commit and pin. The target check retains the current pin when it cannot establish compatibility. The automatic path for later targets is limited to fast-forward commits at the official branch tip with unchanged dependency files and changes confined to approved non-executable documentation.

### Validation and known issue

- The local tests cover the combined setup for the supported starting states and for rejected or interrupted updates. Earlier K1C maintenance tests covered the v39-to-v41 transition, dependency checks, preservation of print history, and rollback. Both Mainsail and Fluidd displayed separate tool and Moonraker entries in that test.
- In a separate device test of the native Mainsail Moonraker update, Git advanced from v39 to v41 and the automatic Moonraker restart failed. A manual start brought the service back and the managed rollback restored v39. Keep Moonraker on v39 until this issue is fixed. The separate tool update remains available.

### Documentation

- `ASSISTED-SETUP.md` covers installation, maintenance, and recovery in English and German. The v0.1.0 assisted guide remains available in that release.

## v0.1.0 (2026-12-30)

- Initial installer for a Creality K1C on firmware `1.3.3.46` with the original Guilouz Moonraker layout. It adds a dedicated CPython `3.13.18` environment, pip `26.3.1`, a verified offline wheelhouse, and a Moonraker service restart hook.
- Accepts the supported stock v35 or v39 checkout and pins the Moonraker update entry to v39. The exact v39 Git object must already be present. The individual Moonraker update can fetch source from the configured upstream. Python packages come from the offline wheelhouse.
- Adds bundle verification, installation status, and rollback to the original checkout, runtime, configuration, and launcher. Rollback keeps the current print database. Installation on v39 and rollback with Moonraker stopped were checked on a K1C. The v35-to-v39 single update was tested separately.
- Includes English and German instructions, checksums, and third-party license notices. Corresponding sources and build changes are available in a companion archive.
