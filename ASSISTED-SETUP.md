# Assisted setup and maintenance · Assistierte Einrichtung und Wartung

[English README](README.md) · [Deutsche README](README.de.md) · [Commands / Befehle](#commands)

## English

Give this file and [README.md](README.md) to Codex, Claude or another assistant with local tools. Copy the following request.

**v0.2.0 known issue.** The Moonraker service remained offline after a v39-to-v41 update in Mainsail. On a working managed v39 installation, leave Moonraker on v39. The separate tool row can be updated. If v41 is already prepared, report the state and offer the [managed rollback](README.md#recover-or-return-to-the-original-installation).

> Install or maintain Moonraker on my K1C using this guide. Start by checking the official v0.2.0 ZIP and use my existing authorized SSH and SFTP connection. Do the checks and run the approved steps yourself. Show me the detected state and the next printer action before it runs. Let me authenticate in my own client if needed. Keep credentials and printer data out of chat and logs. Read official releases and upstream information as needed.

1. **Verify the single installer ZIP.** Use `k1c-moonraker-installer-v0.2.0.zip` and match its SHA-256 against `SHA256SUMS.txt` from the same official release. Extract it locally. Run the optional PC bundle check in [Commands](#commands) if local Python is available. The runtime, wheels and existing installer are already in the ZIP. Keep the inner archives intact. If a checksum fails, stop and report which file could not be verified.
2. **Transfer and check.** Use available tools and the user's existing authorized root SSH and SFTP configuration. If access requires authentication, let the user handle it in that client. Get approval for the transfer, then copy the entire extracted folder to a new directory on the printer's data partition. Run `tools/setup.py check` with the firmware's Python from that directory. Report the detected state and setup plan. The supported printer is a Creality K1C on firmware `1.3.3.46`. The original Guilouz profile starts at exact v35 (`43264ce144209740d7e6c6968f52f42cfacd74e6`) or v39 (`44c800f5b01becb9d98e45ce5defc83baa16139f`). v39 is the only base update target. Setup can also reuse the supported active managed v39 or v41 (`c390c46f04149ca5960b5bc40f4576573e1b0e66`). Stop if the check rejects the profile.
3. **Run one setup action.** Confirm ready Klipper, idle printer, zero heater targets, an empty print queue and no running updates. Explain that `install` may install the bundled runtime, move v35 exactly to v39, register the separate tool checkout, prepare an eligible Moonraker target and restart Moonraker. On stock v35, `target_fetch_required` means `check` has verified the local offline assets and `install` needs to fetch the exact v39 commit over HTTPS from the official Moonraker repository before the full profile check. Setup handles the fetch. After explicit approval for that plan, run `tools/setup.py install` yourself and report its result. An unreviewed target keeps the active pin.
4. **Update only the approved target.** For v0.2.0, stop before a v39-to-v41 update because of the known restart issue. For an eligible target, when setup reports `status: prepared` and `gui_ready: true`, confirm the reported `target` is offered in Mainsail or Fluidd and get approval for the single **Moonraker** row update. If browser control is unavailable, use maintenance `apply` after the same approval for the prepared target. After the update, run `verify` and confirm the exact commit, ready Klipper and passing offline package checks. The `k1c_moonraker_check` row follows stable tool tags and releases in its separate checkout. Untagged development commits are outside that channel.
5. **Maintain later versions.** After a new stable tool release is installed, use the same `setup.py install` action from the tool checkout for a new GUI target, after approval. It rechecks and reuses the active managed base. Moonraker's update button has no built-in preflight hook for this installer. Once setup prepares the target, get approval for the individual UI update in step 4. For the combined SSH route, run maintenance `check`, then obtain approval for `update --target` with the full target hash. `target_not_local` means the target needs to be fetched and checked. A later official fast-forward can qualify automatically only if Python and system dependency files match and changes are limited to allowed, non-executable documentation. Code, dependency or system changes without a reviewed profile wait with the current pin. `update` includes verification. Keep the installed local maintenance launcher available if the checkout is absent.
6. **Handle errors and recovery.** If a check fails or the connection drops, report the exact step and a sanitized result. Keep the recovery files. After interrupted setup, reconnect and use `tools/setup.py check`. For `initial_pending` or `transition_pending`, resolve the reported state before another update. After an uncertain maintenance update, use `verify` for the prepared transition before any retry. An API `ok` alone does not establish success. Do not retry blindly, remove the pin or force an unsupported update. Ask for explicit approval before `rollback-managed` or `restore-stock`. Use `rollback-managed` for the previous managed commit and pin. For `restore-stock`, let the user type `yes` or `ja` and then `RESTORE STOCK` themselves in an interactive terminal. Keep the current print database and recovery files. Do not request or copy passwords, private keys, API tokens, credential-store contents or raw printer data. Do not publish, push, create a release or send printer material to GitHub.

## Deutsch

Gib diese Datei und [README.de.md](README.de.md) an Codex, Claude oder einen anderen Assistenten mit lokalen Werkzeugen weiter. Kopiere dafür die folgende Anfrage.

**Bekanntes Problem in v0.2.0.** Moonraker blieb nach einem Update von v39 auf v41 in Mainsail offline. Bei einer funktionierenden verwalteten v39-Installation Moonraker auf v39 lassen. Die separate Werkzeugzeile kann aktualisiert werden. Ist v41 bereits vorbereitet, den Zustand melden und den [verwalteten Rückwechsel](README.de.md#wiederherstellen-oder-zur-originalinstallation-zurückkehren) anbieten.

> Installiere oder warte Moonraker auf meinem K1C nach dieser Anleitung. Prüfe zuerst das offizielle ZIP v0.2.0 und verwende meine vorhandene autorisierte SSH- und SFTP-Verbindung. Führe die Prüfungen und freigegebenen Schritte selbst aus. Zeige mir den erkannten Stand und die nächste Druckeraktion vor der Ausführung. Falls eine Anmeldung nötig ist, melde ich mich in meinem Client selbst an. Zugangsdaten und Druckerdaten bleiben außerhalb von Chat und Protokollen. Lies bei Bedarf offizielle Releases und Upstream-Informationen.

1. **Einziges Installer-ZIP prüfen.** `k1c-moonraker-installer-v0.2.0.zip` verwenden und dessen SHA-256 mit `SHA256SUMS.txt` aus demselben offiziellen Release abgleichen. Das ZIP lokal entpacken. Wenn am PC Python verfügbar ist, kann die zusätzliche Offline-Prüfung unter [Befehle](#commands) ausgeführt werden. Laufzeit, Wheels und bisheriger Installer liegen bereits im ZIP. Die inneren Archive beibehalten. Bei abweichender Prüfsumme anhalten und nennen, welche Datei sich nicht verifizieren ließ.
2. **Übertragen und prüfen.** Die verfügbaren Werkzeuge und den vorhandenen autorisierten Root-SSH- und SFTP-Zugang nutzen. Ist eine Anmeldung nötig, den Nutzer in seinem Client anmelden lassen. Die Übertragung bestätigen lassen und den vollständigen entpackten Ordner in ein neues Verzeichnis auf der Datenpartition des Druckers kopieren. Aus diesem Ordner `tools/setup.py check` mit dem Python der Drucker-Firmware ausführen. Erkannten Stand und Setup-Plan nennen. Unterstützt wird der Creality K1C mit Firmware `1.3.3.46`. Das ursprüngliche Guilouz-Profil startet exakt auf v35 (`43264ce144209740d7e6c6968f52f42cfacd74e6`) oder v39 (`44c800f5b01becb9d98e45ce5defc83baa16139f`). v39 ist das einzige Basis-Updateziel. Das Setup kann auch unterstütztes aktives verwaltetes v39 oder v41 (`c390c46f04149ca5960b5bc40f4576573e1b0e66`) weiterverwenden. Bei abgelehntem Profil anhalten.
3. **Eine Setup-Aktion ausführen.** Bereites Klipper, Leerlauf, Heizsollwerte null, eine leere Druckwarteschlange und das Ende laufender Updates bestätigen. Erklären, dass `install` die mitgelieferte Laufzeit installieren, exakt von v35 auf v39 wechseln, den separaten Werkzeug-Checkout registrieren, ein zulässiges Moonraker-Ziel vorbereiten und Moonraker neu starten kann. Bei Original-v35 bedeutet `target_fetch_required`, dass `check` die lokalen Offline-Dateien geprüft hat und `install` vor der vollständigen Profilprüfung den exakten v39-Commit per HTTPS aus dem offiziellen Moonraker-Repository abrufen muss. Den Abruf übernimmt das Setup. Nach ausdrücklicher Freigabe des Plans `tools/setup.py install` selbst ausführen und das Ergebnis nennen. Bei einem ungeprüften Ziel bleibt der bisherige Pin aktiv.
4. **Nur das bestätigte Ziel aktualisieren.** Bei v0.2.0 wegen des bekannten Neustartfehlers vor einem Wechsel von v39 auf v41 anhalten. Meldet das Setup für ein zulässiges Ziel `status: prepared` und `gui_ready: true`, das gemeldete `target` in Mainsail oder Fluidd bestätigen und die Freigabe für das Update der einzelnen Zeile **Moonraker** einholen. Wenn Browsersteuerung fehlt, nach derselben Freigabe `apply` für das vorbereitete Ziel ausführen. Danach `verify` ausführen und exakten Commit, bereites Klipper und bestandene Offline-Paketprüfung bestätigen. Die Zeile `k1c_moonraker_check` folgt stabilen Werkzeug-Tags und Releases in ihrem eigenen Checkout. Ungetaggte Entwicklungscommits liegen außerhalb dieses Kanals.
5. **Spätere Versionen warten.** Nach Installation eines neuen stabilen Werkzeug-Releases für ein neues UI-Ziel denselben Befehl `setup.py install` aus dem Werkzeug-Checkout nach Freigabe ausführen. Er prüft die aktive verwaltete Basis und verwendet sie weiter. Moonrakers Update-Knopf bietet keine integrierte Vorprüfung für diesen Installer. Nach erfolgreicher Vorbereitung die Freigabe für das einzelne UI-Update aus Schritt 4 einholen. Für den zusammengefassten SSH-Weg `check` ausführen und danach `update --target` mit dem vollständigen Ziel-Hash freigeben lassen. `target_not_local` bedeutet, dass das Ziel erst abgerufen und geprüft werden muss. Ein späterer offizieller Fast-forward kann automatisch zulässig sein, wenn die Dateien für Python- und Systemabhängigkeiten identisch sind und ausschließlich zulässige, nicht ausführbare Dokumentationsdateien geändert wurden. Änderungen an Code, Abhängigkeiten oder Systemdateien warten ohne geprüftes Profil mit dem bisherigen Pin. `update` enthält die Abschlussprüfung. Den installierten lokalen Wartungsstarter aufbewahren, falls der Checkout fehlt.
6. **Fehler und Wiederherstellung behandeln.** Bei einem fehlgeschlagenen Check oder einem Verbindungsabbruch den exakten Schritt und das bereinigte Ergebnis nennen. Wiederherstellungsdateien behalten. Nach unterbrochenem Setup erneut verbinden und `tools/setup.py check` ausführen. Bei `initial_pending` oder `transition_pending` den gemeldeten Zustand vor einem weiteren Update klären. Nach einem unklaren Wartungsupdate den vorbereiteten Wechsel vor einem weiteren Versuch mit `verify` prüfen. Ein API-`ok` allein belegt keinen erfolgreichen Wechsel. Das Update nicht blind wiederholen, den Pin nicht entfernen und kein nicht unterstütztes Update erzwingen. `rollback-managed` und `restore-stock` nur nach ausdrücklicher Freigabe ausführen. `rollback-managed` stellt den vorherigen verwalteten Commit und Pin wieder her. Für `restore-stock` den Nutzer selbst zuerst `ja` oder `yes` und dann `RESTORE STOCK` im interaktiven Terminal eingeben lassen. Aktuelle Druckdatenbank und Wiederherstellungsdateien behalten. Keine Passwörter, privaten Schlüssel, API-Token, Inhalte von Zugangsspeichern oder rohen Druckerdaten anfordern oder kopieren. Nichts veröffentlichen, pushen oder als Release anlegen und keine Druckerdaten an GitHub senden.

## Commands

Optional on the computer, from the extracted folder. Setup uses the package's `bundle/` by default. `--bundle` can select a different directory with the same verified assets. Optional am PC aus dem entpackten Ordner. Das Setup verwendet standardmäßig `bundle/` im Paket. `--bundle` kann ein anderes Verzeichnis mit denselben geprüften Dateien auswählen.

```sh
python -I -B tools/setup.py verify-bundle
```

In the authorized root SSH session, change to the transferred folder. The path below is an example. In der autorisierten Root-SSH-Sitzung in den übertragenen Ordner wechseln. Der Pfad ist ein Beispiel.

```sh
cd /usr/data/k1c-moonraker-setup-v0.2.0
/usr/bin/python3.8 -I -B tools/setup.py check
```

After the user has approved the plan. Nach Freigabe des Plans durch den Nutzer.

```sh
/usr/bin/python3.8 -I -B tools/setup.py install
```

After updating the tool to a new stable release, prepare the next eligible GUI target with the same setup action from the checkout. Nach einem neuen stabilen Werkzeug-Release das nächste zulässige UI-Ziel mit derselben Setup-Aktion aus dem Checkout vorbereiten.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py install
```

For maintenance, use the registered checkout. If it is unavailable, set `maintenance_launcher` to `/usr/data/k1c-moonraker-tool/tools/maintenance.py`. Für die Wartung den registrierten Checkout verwenden. Ist er nicht verfügbar, `maintenance_launcher` auf `/usr/data/k1c-moonraker-tool/tools/maintenance.py` setzen.

```sh
maintenance_launcher=/usr/data/k1c-moonraker-tool-source/tools/maintenance.py
/usr/bin/python3.8 -I -B "$maintenance_launcher" check
```

If the exact target is already prepared and the UI is unavailable, `apply` is the approved single-update action. Run `verify` after a UI update or after an uncertain result. Ist das exakte Ziel vorbereitet und die Oberfläche nicht nutzbar, ist `apply` die Aktion für das freigegebene Einzelupdate. Nach einem UI-Update oder einem unklaren Ergebnis `verify` ausführen.

```sh
/usr/bin/python3.8 -I -B "$maintenance_launcher" apply
```

```sh
/usr/bin/python3.8 -I -B "$maintenance_launcher" verify
```

For the complete SSH workflow, replace the example commit with the approved full hash, then use `update` after approval. Für den vollständigen SSH-Ablauf den Beispiel-Commit durch den bestätigten vollständigen Hash ersetzen und danach `update` freigeben lassen.

```sh
target_commit=c390c46f04149ca5960b5bc40f4576573e1b0e66
/usr/bin/python3.8 -I -B "$maintenance_launcher" check --target "$target_commit"
```

```sh
/usr/bin/python3.8 -I -B "$maintenance_launcher" update --target "$target_commit"
```

Choose one recovery action after approval. Nach Freigabe einen Rückweg wählen.

```sh
/usr/bin/python3.8 -I -B "$maintenance_launcher" rollback-managed
```

```sh
/usr/bin/python3.8 -I -B "$maintenance_launcher" restore-stock
```
