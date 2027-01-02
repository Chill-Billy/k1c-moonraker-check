# Contributing

[Deutsch](#mitarbeiten)

## Report a problem

Check the [supported starting states](README.md#supported-starting-states) and [existing issues](https://github.com/Chill-Billy/k1c-moonraker-check/issues) first. If you have a new issue, include the printer model and firmware, the K1C Moonraker Check version, the Moonraker version and exact commit if available, the step that failed and what you expected to happen. For an update through Mainsail or Fluidd, include the interface and the affected Update Manager row.

If Moonraker cannot start, the [read-only diagnosis](README.md#diagnose-without-moonraker) can help. Share only relevant, reviewed excerpts. Remove credentials, tokens, private addresses and paths, device identifiers, print names and personal information. Keep full logs, configurations and databases private. Follow the [security policy](SECURITY.md) for suspected vulnerabilities.

## Propose a change

Discuss changes to supported profiles, update behavior or the bundled runtime in an issue before submitting a pull request. Keep the pull request focused. Describe the starting and target states, the tests you ran and their environment. For changes to installation or updates, explain how you checked recovery and preservation of printer data. Update both READMEs when user instructions change.

Run the existing unit tests from the repository root in Linux or WSL.

```sh
python3 -B -m unittest discover -s tests -v
```

Report which checks ran in Linux or WSL and which ran on a physical printer. Review may require further testing before a change can be merged.

## Mitarbeiten

### Ein Problem melden

Prüfe zuerst die [unterstützten Ausgangsstände](README.de.md#unterstützte-ausgangsstände) und die [vorhandenen Issues](https://github.com/Chill-Billy/k1c-moonraker-check/issues). Gib in einem neuen Issue das Druckermodell und die Firmware, die Version von K1C Moonraker Check, die Moonraker-Version und nach Möglichkeit den exakten Commit an. Beschreibe den fehlgeschlagenen Schritt und das erwartete Ergebnis. Nenne bei einem Update über Mainsail oder Fluidd die Oberfläche und den betroffenen Eintrag im Update Manager.

Wenn Moonraker nicht startet, hilft die [lesende Diagnose](README.de.md#diagnose-ohne-moonraker). Teile nur relevante, geprüfte Auszüge. Entferne Zugangsdaten, Tokens, private Adressen und Pfade, Gerätekennungen, Drucknamen und personenbezogene Daten. Vollständige Protokolle, Konfigurationen und Datenbanken bleiben privat. Bei einem Sicherheitsverdacht gilt die [Sicherheitsrichtlinie](SECURITY.md#sicherheitsrichtlinie).

### Eine Änderung vorschlagen

Besprich Änderungen an unterstützten Profilen, dem Update-Verhalten oder der mitgelieferten Laufzeit vorab in einem Issue. Beschränke den Pull Request auf die vorgeschlagene Änderung. Beschreibe Ausgangs- und Zielstand, die durchgeführten Tests und ihre Umgebung. Erkläre bei Änderungen an der Installation oder an Updates, wie du die Wiederherstellung und den Erhalt der Druckerdaten geprüft hast. Ändere beide READMEs, wenn sich die Anleitung für Anwender ändert.

Führe die vorhandenen Unit-Tests unter Linux oder WSL im Stammverzeichnis des Repositorys aus.

```sh
python3 -B -m unittest discover -s tests -v
```

Gib an, welche Prüfungen unter Linux oder WSL und welche am echten Drucker liefen. Vor der Übernahme können weitere Prüfungen nötig sein.
