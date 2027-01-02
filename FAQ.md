# K1C Moonraker Check FAQ

[Deutsch](#häufige-fragen)

## Why does the update keep downloading Pillow source archives?

Repeated downloads or an error during `Preparing metadata` can occur when pip tries to build Pillow on the printer. For supported Guilouz setups, the installer supplies a prebuilt offline Pillow wheel. Before installing, compare your firmware and exact Moonraker commit with the [supported starting states](README.md#supported-starting-states).

## What if Moonraker fails to start with `No module named 'dbus_fast'`?

Run the [read-only diagnosis](README.md#diagnose-without-moonraker) from the extracted installer over SSH. It works without the Moonraker API and reports a next step based on the local state. Follow the [recovery instructions](README.md#recover-or-return-to-the-original-installation) if a managed installation was interrupted.

## What if the setup check reports an unsupported installation?

Pause the installation. The [compatibility table](README.md#supported-starting-states) lists the supported starting states. If you ask for help, include the firmware and exact Moonraker commit if available. [What to include in a report](CONTRIBUTING.md#report-a-problem)

## Why is there no Moonraker update in Mainsail or Fluidd?

The **Moonraker** row offers a compatible target after it has been prepared. Automatic preparation is opt-in. If the check reports `waiting_for_profile`, the current Moonraker version stays active. The `k1c_moonraker_check` row updates the tool itself. [How to check and apply updates](README.md#check-and-apply-later-moonraker-updates)

## What does `Repo has untracked source files` mean for `timelapse.py`?

If the warning lists only `moonraker/components/timelapse.py` and it is the Guilouz Timelapse link, Git reports it because the Helper Script added it outside Moonraker's tracked files. Leave the link in place if Timelapse works. [Timelapse issue #128](https://github.com/mainsail-crew/moonraker-timelapse/issues/128)

## Häufige Fragen

[English](#k1c-moonraker-check-faq)

### Warum lädt das Update immer wieder Pillow-Quellarchive herunter?

Wiederholte Downloads oder ein Fehler bei `Preparing metadata` können auftreten, wenn pip Pillow auf dem Drucker bauen will. Für unterstützte Guilouz-Installationen liefert der Installer ein vorgefertigtes Offline-Wheel für Pillow mit. Gleiche Firmware und exakten Moonraker-Commit vor der Installation mit den [unterstützten Ausgangsständen](README.de.md#unterstützte-ausgangsstände) ab.

### Was tun, wenn Moonraker mit `No module named 'dbus_fast'` nicht startet?

Führe die [lesende Diagnose](README.de.md#diagnose-ohne-moonraker) aus dem entpackten Installer per SSH aus. Sie funktioniert ohne Moonraker-API und meldet anhand des lokalen Zustands den nächsten Schritt. Wurde eine verwaltete Installation unterbrochen, folge der [Anleitung zur Wiederherstellung](README.de.md#wiederherstellen-oder-zur-originalinstallation-zurückkehren).

### Was tun, wenn die Setup-Prüfung eine nicht unterstützte Installation meldet?

Setze die Installation vorerst aus. Die [Kompatibilitätstabelle](README.de.md#unterstützte-ausgangsstände) listet die unterstützten Ausgangsstände. Wenn du Hilfe suchst, gib die Firmware und soweit verfügbar den exakten Moonraker-Commit an. [Angaben für eine Fehlermeldung](CONTRIBUTING.md#ein-problem-melden)

### Warum zeigt Mainsail oder Fluidd kein Moonraker-Update an?

In der Zeile **Moonraker** erscheint ein kompatibles Ziel, sobald es vorbereitet wurde. Die automatische Vorbereitung muss ausdrücklich aktiviert werden. Meldet die Prüfung `waiting_for_profile`, bleibt die aktuelle Moonraker-Version aktiv. Der Eintrag `k1c_moonraker_check` aktualisiert das Werkzeug selbst. [Updates prüfen und ausführen](README.de.md#spätere-moonraker-updates-prüfen-und-ausführen)

### Was bedeutet `Repo has untracked source files` bei `timelapse.py`?

Wenn der Hinweis nur `moonraker/components/timelapse.py` nennt und die Datei die Guilouz-Timelapse-Verknüpfung ist, meldet Git sie, weil das Helper Script sie außerhalb der von Moonraker verwalteten Dateien ergänzt hat. Lass die Verknüpfung bestehen, wenn Timelapse funktioniert. [Timelapse-Issue #128](https://github.com/mainsail-crew/moonraker-timelapse/issues/128)
