# Assisted setup and maintenance · Assistierte Einrichtung und Wartung

[English README](README.md) · [Deutsche README](README.de.md) · [Commands / Befehle](#commands)

## English

Give this file and [README.md](README.md) to Codex, Claude or another assistant with local tools. Copy the following request.

The automatic offer and Moonraker restart were verified on a managed K1C during a v39-to-v41 update. See the [validation results](README.md#validation-and-licensing) for the device and WSL test scope for fresh installations. For v0.2.0, use its own instructions and see the [documented restart issue](CHANGELOG.md#v020).

> Install or maintain Moonraker on my K1C using this guide. Check the v0.2.2 package and use my existing authorized SSH and SFTP connection. If an authorized package is unavailable, stop and tell me. Show me the detected state and the next printer action before running each approved step. Ask me separately whether I want automatic preparation. Let me authenticate in my own client if needed. Keep credentials and printer data out of chat and logs. Read official releases and upstream information as needed.

1. **Verify the single installer ZIP.** Use `k1c-moonraker-installer-v0.2.2.zip` and match its SHA-256 against the `SHA256SUMS.txt` supplied with that authorized package. Extract it locally. Run the optional PC bundle check in [Commands](#commands) if local Python is available. The runtime, wheels and existing installer are already in the ZIP. Keep the inner archives intact. If a checksum fails, stop and report which file could not be verified.
2. **Transfer and check.** Use available tools and the user's existing authorized root SSH and SFTP configuration. If access requires authentication, let the user handle it in that client. Get approval for the transfer, then copy the entire extracted folder to a new directory on the printer's data partition. Run `tools/setup.py check` with the firmware's Python from that directory. Report the detected state and setup plan. If Moonraker is unavailable or the recovery record is unreadable, use `tools/setup.py diagnose` and report its [read-only result](README.md#diagnose-without-moonraker). Keep the findings and wait for a separate decision on recovery. Continue with installation only after a successful normal check. The supported printer is a Creality K1C on firmware `1.3.3.46`. Compare the original Guilouz installation with the [exact starting commits](README.md#supported-starting-states). The eight exact older commits, including original v35 and v39, require the checked SQLite layout and report `strategy: direct_to_v41` for target `c390c46f04149ca5960b5bc40f4576573e1b0e66`. Original v41 on that commit reports `strategy: adopt_v41` and starts the managed runtime on the same commit. An existing managed v31 or v35 installation with its original v39 pin and matching recovery record can finish the initial update to v39. Setup also reuses supported active managed v39 or v41.
3. **Run one setup action.** Confirm ready Klipper, idle printer, zero heater targets, an empty print queue and no running updates. Explain that `install` can activate the bundled runtime, switch Moonraker to the exact target in the plan, register the tool checkout, prepare an eligible later update and restart Moonraker. A `target_fetch_required` result means the offline assets passed validation and `install` fetches the exact commit reported for that starting state over HTTPS from the official Moonraker repository before checking the full profile. After explicit approval, run `tools/setup.py install` and report its result. Use `install --enable-auto` on a fresh setup only if the user also opts in to automatic preparation. After v41 adoption or a direct migration, run `tools/setup.py check` and confirm that `current` matches the exact v41 commit. An unreviewed later target keeps the active pin.
4. **Apply a separately prepared update.** If `install` reports `status: prepared` and `gui_ready: true`, confirm the exact prepared target in Mainsail or Fluidd and get approval for the single **Moonraker** row update. If browser control is unavailable, use maintenance `apply` after the same approval for the prepared target. After applying it, run `verify` and confirm the exact commit, ready Klipper and passing offline package checks. The separate `k1c_moonraker_check` row follows stable tool tags and releases.
5. **Prepare later offers.** On a supported managed installation with the v0.2.2 tool in the registered checkout, get explicit approval before running `tools/setup.py enable-auto`. The service checks the official target after startup and roughly every five minutes. It prepares eligible offers only at idle and can briefly reload Moonraker. It leaves installation of the offered target to step 4. Use `tools/setup.py check` to inspect the local state. With manual preparation, use the setup action from the tool checkout for each new target. For the combined SSH route, use maintenance `check` and get approval for `update --target` with the full target hash. A later official fast-forward can qualify automatically only if Python and system dependency files match and changes are limited to allowed, non-executable documentation. Code, dependency or system changes without a reviewed profile leave the current checkout and pin in place.
6. **Handle errors and recovery.** If a check fails or the connection drops, report the exact step and a sanitized result. Keep the recovery files, reconnect and use `tools/setup.py check`. For `initial_pending` or `transition_pending`, resolve the reported state before another update. After an uncertain maintenance update, verify the prepared transition before retrying. An API `ok` alone does not establish success. Get approval for `disable-auto` to stop the service. Setup restores the previous pin for a pending offer when safe or reports a transition that needs attention. Get separate approval before `rollback-managed` or `restore-stock`. Disable automatic preparation before `rollback-managed` if the user wants to stop the service from offering the update again. For `restore-stock`, let the user type `yes` or `ja` and then `RESTORE STOCK` in an interactive terminal. Keep the current print database and recovery files. Do not request or copy passwords, private keys, API tokens, credential-store contents or raw printer data. Do not publish, push, create a release or send printer material to GitHub.

## Deutsch

Gib diese Datei und [README.de.md](README.de.md) an Codex, Claude oder einen anderen Assistenten mit lokalen Werkzeugen weiter. Kopiere dafür die folgende Anfrage.

Die automatische Vorbereitung und der Moonraker-Neustart wurden beim Wechsel v39 → v41 an einem verwalteten K1C geprüft. Die [Testnachweise](README.de.md#validierung-und-lizenz) nennen den Umfang der Geräte- und WSL-Tests für die Ersteinrichtung. Für v0.2.0 gelten dessen Anleitung und das [dokumentierte Neustartproblem](CHANGELOG.de.md#v020).

> Installiere oder warte Moonraker auf meinem K1C nach dieser Anleitung. Prüfe das v0.2.2-Paket und verwende meine vorhandene autorisierte SSH- und SFTP-Verbindung. Ist kein freigegebenes Paket verfügbar, halte an und sage mir Bescheid. Zeige mir den erkannten Stand und die nächste Druckeraktion vor jedem freigegebenen Schritt. Frage gesondert, ob ich die automatische Vorbereitung einschalten möchte. Falls eine Anmeldung nötig ist, melde ich mich in meinem Client selbst an. Zugangsdaten und Druckerdaten bleiben außerhalb von Chat und Protokollen. Lies bei Bedarf offizielle Releases und Upstream-Informationen.

1. **Einziges Installer-ZIP prüfen.** `k1c-moonraker-installer-v0.2.2.zip` verwenden und dessen SHA-256 mit der `SHA256SUMS.txt` abgleichen, die zu diesem freigegebenen Paket gehört. Das ZIP lokal entpacken. Wenn am PC Python verfügbar ist, kann die zusätzliche Offline-Prüfung unter [Befehle](#commands) ausgeführt werden. Laufzeit, Wheels und bisheriger Installer liegen bereits im ZIP. Die inneren Archive beibehalten. Bei abweichender Prüfsumme anhalten und nennen, welche Datei sich nicht verifizieren ließ.
2. **Übertragen und prüfen.** Die verfügbaren Werkzeuge und den vorhandenen autorisierten Root-SSH- und SFTP-Zugang nutzen. Ist eine Anmeldung nötig, den Nutzer in seinem Client anmelden lassen. Die Übertragung bestätigen lassen und den vollständigen entpackten Ordner in ein neues Verzeichnis auf der Datenpartition des Druckers kopieren. Aus diesem Ordner `tools/setup.py check` mit dem Python der Drucker-Firmware ausführen. Erkannten Stand und Setup-Plan nennen. Ist Moonraker nicht erreichbar oder das Wiederherstellungsjournal unlesbar, `tools/setup.py diagnose` ausführen und das [Ergebnis der lesenden Diagnose](README.de.md#diagnose-ohne-moonraker) nennen. Den Befund sichern und eine gesonderte Entscheidung zur Wiederherstellung abwarten. Die Installation erst nach bestandener regulärer Prüfung fortsetzen. Unterstützt wird der Creality K1C mit Firmware `1.3.3.46`. Die Guilouz-Originalinstallation mit den [exakten Ausgangscommits](README.de.md#unterstützte-ausgangsstände) abgleichen. Die acht exakten Altstände einschließlich originalem v35 und v39 benötigen das geprüfte SQLite-Layout und melden `strategy: direct_to_v41` für das Ziel `c390c46f04149ca5960b5bc40f4576573e1b0e66`. Originales v41 auf diesem Commit meldet `strategy: adopt_v41` und startet die verwaltete Laufzeit auf demselben Commit. Bei bereits verwaltetem v31 oder v35 mit dem ursprünglichen v39-Pin und passendem Wiederherstellungseintrag kann das Setup das erste Update auf v39 abschließen. Unterstütztes aktives verwaltetes v39 oder v41 verwendet das Setup weiter.
3. **Eine Setup-Aktion ausführen.** Bereites Klipper, Leerlauf, Heizsollwerte null, eine leere Druckwarteschlange und das Ende laufender Updates bestätigen. Erklären, dass `install` die mitgelieferte Laufzeit einrichten, Moonraker auf das exakte Ziel des Plans wechseln, den Werkzeug-Checkout registrieren, ein späteres zulässiges Update vorbereiten und Moonraker neu starten kann. Bei `target_fetch_required` sind die Offline-Dateien geprüft. `install` ruft vor der vollständigen Profilprüfung genau den für den Ausgangsstand gemeldeten Commit per HTTPS aus dem offiziellen Moonraker-Repository ab. Nach ausdrücklicher Freigabe `tools/setup.py install` ausführen und das Ergebnis nennen. Bei frischem Setup `install --enable-auto` nur verwenden, wenn der Nutzer zusätzlich der automatischen Vorbereitung zustimmt. Nach der Übernahme von v41 oder einem Direktwechsel `tools/setup.py check` ausführen und prüfen, dass `current` dem exakten v41-Commit entspricht. Bei einem ungeprüften späteren Ziel bleibt der bisherige Pin aktiv.
4. **Ein separat vorbereitetes Update ausführen.** Wenn `install` `status: prepared` und `gui_ready: true` meldet, das exakte vorbereitete Ziel in Mainsail oder Fluidd bestätigen und die Freigabe für das Update der einzelnen Zeile **Moonraker** einholen. Wenn Browsersteuerung fehlt, nach derselben Freigabe `apply` für das vorbereitete Ziel ausführen. Danach `verify` ausführen und exakten Commit, bereites Klipper und bestandene Offline-Paketprüfung bestätigen. Die separate Zeile `k1c_moonraker_check` folgt stabilen Werkzeug-Tags und Releases.
5. **Spätere Angebote vorbereiten.** Für eine unterstützte verwaltete Installation mit v0.2.2 im registrierten Checkout vor `tools/setup.py enable-auto` eine ausdrückliche Freigabe einholen. Der Dienst prüft das offizielle Ziel nach dem Start und ungefähr alle fünf Minuten. Er bereitet zulässige Angebote nur im Leerlauf vor und kann Moonraker dabei kurz neu laden. Das angebotene Ziel wird nach Schritt 4 installiert. Den lokalen Zustand mit `tools/setup.py check` prüfen. Für die manuelle Vorbereitung die Setup-Aktion aus dem Werkzeug-Checkout für jedes neue Ziel verwenden. Für den zusammengefassten SSH-Weg den Wartungsbefehl `check` ausführen und `update --target` mit dem vollständigen Ziel-Hash freigeben lassen. Ein späterer offizieller Fast-forward kann automatisch zulässig sein, wenn die Dateien für Python- und Systemabhängigkeiten identisch sind und sich ausschließlich zulässige, nicht ausführbare Dokumentationsdateien geändert haben. Änderungen an Code, Abhängigkeiten oder Systemdateien ohne geprüftes Profil lassen den aktuellen Checkout und Pin bestehen.
6. **Fehler und Wiederherstellung behandeln.** Bei einem fehlgeschlagenen Check oder Verbindungsabbruch den exakten Schritt und das bereinigte Ergebnis nennen. Wiederherstellungsdateien behalten, erneut verbinden und `tools/setup.py check` ausführen. Bei `initial_pending` oder `transition_pending` den gemeldeten Zustand vor einem weiteren Update klären. Nach unklarem Wartungsupdate den vorbereiteten Wechsel vor einem weiteren Versuch verifizieren. Ein API-`ok` allein belegt keinen erfolgreichen Wechsel. Für `disable-auto` eine Freigabe einholen und den Dienst damit beenden. Ist ein Angebot vorbereitet, stellt das Setup den vorherigen Pin wieder her, sofern das sicher möglich ist. Andernfalls meldet es den noch offenen Wechsel. Für `rollback-managed` oder `restore-stock` eine eigene Freigabe einholen. Vor `rollback-managed` die automatische Vorbereitung ausschalten, wenn der Nutzer ein erneutes Angebot vermeiden möchte. Für `restore-stock` den Nutzer selbst zuerst `ja` oder `yes` und dann `RESTORE STOCK` im interaktiven Terminal eingeben lassen. Aktuelle Druckdatenbank und Wiederherstellungsdateien behalten. Keine Passwörter, privaten Schlüssel, API-Token, Inhalte von Zugangsspeichern oder rohen Druckerdaten anfordern oder kopieren. Nichts veröffentlichen, pushen oder als Release anlegen und keine Druckerdaten an GitHub senden.

## Commands

Optional on the computer, from the extracted folder. Setup uses the package's `bundle/` by default. `--bundle` can select a different directory with the same verified assets. Optional am PC aus dem entpackten Ordner. Das Setup verwendet standardmäßig `bundle/` im Paket. `--bundle` kann ein anderes Verzeichnis mit denselben geprüften Dateien auswählen.

```sh
python -I -B tools/setup.py verify-bundle
```

In the authorized root SSH session, change to the transferred folder. The path below is an example. In der autorisierten Root-SSH-Sitzung in den übertragenen Ordner wechseln. Der Pfad ist ein Beispiel.

```sh
cd /usr/data/k1c-moonraker-setup-v0.2.2
/usr/bin/python3.8 -I -B tools/setup.py check
```

Read-only checks when Moonraker is unreachable or recovery is unclear. Lesende Prüfung bei unerreichbarem Moonraker oder unklarem Wiederherstellungsstand.

```sh
/usr/bin/python3.8 -I -B tools/setup.py diagnose
```

After the user has approved the plan. Nach Freigabe des Plans durch den Nutzer.

```sh
/usr/bin/python3.8 -I -B tools/setup.py install
```

For a fresh install with explicit opt-in to automatic preparation. Für eine Erstinstallation mit ausdrücklich gewünschter automatischer Vorbereitung.

```sh
/usr/bin/python3.8 -I -B tools/setup.py install --enable-auto
```

On a supported managed installation with the updated tool checkout, enable the service after approval. Bei einer unterstützten verwalteten Installation mit aktualisiertem Werkzeug-Checkout den Dienst nach Freigabe einschalten.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py enable-auto
```

Inspect the local state with `check`. Run `disable-auto` if the user approves stopping the service. Den lokalen Zustand mit `check` prüfen. Wenn der Nutzer dem Beenden des Dienstes zustimmt, `disable-auto` ausführen.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py check
```

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py disable-auto
```

For manual preparation, use the same setup action from the checkout. Bei manueller Vorbereitung dieselbe Setup-Aktion aus dem Checkout verwenden.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py install
```

For maintenance, use the registered checkout. If it is unavailable on an installation migrated to v0.2.2, set `maintenance_launcher` to `/usr/data/k1c-moonraker-tool/v0.2.2/tools/maintenance.py`. Für die Wartung den registrierten Checkout verwenden. Ist er nach der Migration auf v0.2.2 nicht verfügbar, `maintenance_launcher` auf `/usr/data/k1c-moonraker-tool/v0.2.2/tools/maintenance.py` setzen.

For an interrupted direct migration, use `status` with the installed v0.2.2 base installer at `/usr/data/k1c-moonraker-tool/v0.2.2/tools/install.py` and the firmware Python command below. Get separate approval for `rollback` and check that the printer is idle. If history changed during activation, retain the live database and its safety copy for review.

Bei einem unterbrochenen Direktwechsel `status` mit dem installierten v0.2.2-Basisinstaller unter `/usr/data/k1c-moonraker-tool/v0.2.2/tools/install.py` und dem folgenden Firmware-Python-Befehl verwenden. Für `rollback` eine separate Freigabe einholen und den Leerlauf prüfen. Bei verändertem Druckverlauf die aktuelle Datenbank und ihre Sicherung für die Prüfung aufbewahren.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool/v0.2.2/tools/install.py status
```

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
