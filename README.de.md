# K1C-Moonraker-Installer

[English](README.md) · [Assistierte Einrichtung und Wartung](ASSISTED-SETUP.md) · [Änderungsverlauf](CHANGELOG.de.md)

Das v0.2.2-Paket ist ein lokaler Testkandidat. Für die vier Direktwechsel auf v41 stehen die Gerätetests am K1C vor der Veröffentlichung aus.

Das Installations-ZIP enthält die Python-3.13-Laufzeit, lokale Wheels und Wartungswerkzeuge. Das Setup erkennt den Ausgangszustand des Druckers. Ein vorbereitetes Update installierst du über die Zeile **Moonraker** in Mainsail oder Fluidd.

Wenn du Codex, Claude, ChatGPT oder einen anderen Assistenten nutzt, gib ihm diese README und die [assistierte Einrichtungsanleitung](ASSISTED-SETUP.md). Der Assistent kann die Prüfungen und freigegebenen Schritte ausführen. Du bestätigst Änderungen am Drucker und meldest dich bei Bedarf selbst in deinem Client an.

Am verwalteten K1C erschien das automatisch vorbereitete Angebot v39 → v41 in Mainsail und Fluidd. Nach dem Einzelupdate in Mainsail startete Moonraker selbständig neu und Klipper war wieder bereit. Für v0.2.0 gilt das [dokumentierte Neustartproblem](CHANGELOG.de.md#v020).

## Pillow-Fehler bei Moonraker-Updates

Wenn ein Moonraker-Update auf deinem Creality K1C immer ältere Pillow-Quellarchive lädt oder an den Pillow-Paketmetadaten scheitert, prüfe zuerst deinen Ausgangsstand. Auf unterstützten Guilouz-Installationen verwendet der Installer vorgefertigte Offline-Wheels, sodass Pillow auf dem Drucker nicht gebaut werden muss.

Gleiche für die Erstinstallation die K1C-Firmware und den exakten Moonraker-Commit mit den [unterstützten Ausgangsständen](#unterstützte-ausgangsstände) ab. Das verwaltete Update von v39 auf v41 wurde am K1C über Mainsail getestet. Siehe [Validierung und Lizenz](#validierung-und-lizenz).

## Aus einem ZIP installieren

1. `k1c-moonraker-installer-v0.2.2.zip` und `SHA256SUMS.txt` aus demselben freigegebenen Paket verwenden. Auf dem PC die SHA-256-Prüfsumme des ZIPs mit der Prüfsummendatei abgleichen und das ZIP entpacken. Die inneren Archive unter `bundle/` in der gelieferten Form behalten. Wer das Offline-Paket zusätzlich am PC prüfen möchte, führt aus dem entpackten Ordner `python -I -B tools/setup.py verify-bundle` aus.
2. Den vollständigen entpackten Ordner über den vorhandenen SFTP-Zugang in ein neues Verzeichnis auf der Datenpartition des Druckers übertragen, zum Beispiel `/usr/data/k1c-moonraker-setup-v0.2.2`. In der Root-SSH-Sitzung in das Verzeichnis mit `tools/` und `bundle/` wechseln. Klipper muss bereit und der Drucker im Leerlauf sein. Aktive oder pausierte Drucke beenden und prüfen, dass beide Heizsollwerte null sind, die Druckwarteschlange leer ist und laufende Updates abgeschlossen sind.
3. Das erkannte Profil und den Plan prüfen. Den aktuellen Stand und ein gegebenenfalls angezeigtes Ziel vor der Installation abgleichen. Das Setup hält bei einer nicht unterstützten Installation oder einer unerwarteten Änderung an.

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py check
   ```

4. Wenn das Setup den Drucker ändern darf, diesen Befehl ausführen. Vor der Ausführung prüft das Setup den Plan erneut. Es kann Moonraker neu starten und die Verbindung zur Oberfläche kurz unterbrechen.

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py install
   ```

   Um die automatische Vorbereitung bereits bei der Installation einzuschalten, `install` um `--enable-auto` ergänzen. Zuerst den Abschnitt zur [automatischen Vorbereitung](#automatische-vorbereitung) lesen.

Bei einer Erstinstallation müssen nach dem Upload rund 264 MiB auf der Datenpartition frei sein. Darin enthalten sind der vorübergehende Platz zur Vorbereitung und eine freie Reserve. Der Direktwechsel reserviert zusätzlich die Größe der SQLite-Datenbank für deren Sicherung. Das Setup verwendet standardmäßig `bundle/` im Paketordner. Die Option `--bundle` kann ein anderes Verzeichnis mit denselben geprüften Dateien auswählen. Das Setup hält die geprüften Werkzeuge für die Wartung unter `/usr/data/k1c-moonraker-tool` bereit. Das ZIP und die Wiederherstellungsdateien aufbewahren.

## Unterstützte Ausgangsstände

Der Installer prüft auf Creality K1C mit Firmware `1.3.3.46`. Eine Originalinstallation braucht das unterstützte Guilouz-Startskript, den Dienstanbieter `supervisord_cli` und einen regulären, sauberen Git-Checkout von `Arksine/moonraker`. Die Ordnerstruktur der Moonraker-Daten muss dem erwarteten Stand entsprechen. Die `moonraker.conf` darf keine Includes und keinen vorhandenen Abschnitt `[update_manager moonraker]` enthalten.

| Stand vor dem Setup | Aktion des Setups |
| --- | --- |
| Original v0.9.3-77, `ccbfd6498941cb4d8b49d192c8dd34feacfbe84a` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v0.9.3-130, `5b92e52e296d99ce43d1612ae83fb588ae47fc27` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v0.11.0-0, `985c1d0bbeb90bc057d34a232c9dc3b05e0c6c8d` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v31, `e0942594efb1c141ba2ff004257f5833aae21e28` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v35, `43264ce144209740d7e6c6968f52f42cfacd74e6` | Installiert die verwaltete Laufzeit und führt das exakte Einzelupdate auf das Basisziel v39 aus. |
| Original v39, `44c800f5b01becb9d98e45ce5defc83baa16139f` | Installiert die verwaltete Laufzeit auf v39. |
| Verwaltetes v31 oder v35 mit ursprünglichem v39-Pin und passendem Wiederherstellungseintrag | Schließt das erste Update ab, sofern kein früherer Aufruf aussteht. |
| Unterstütztes aktives verwaltetes v39 (Commit oben) oder v41 (`c390c46f04149ca5960b5bc40f4576573e1b0e66`) | Verwendet die geprüfte verwaltete Laufzeit und ihren Wiederherstellungsstand weiter. |

Die vier Direktwechsel verwenden die Laufzeit und Wheels aus demselben ZIP. `install` wechselt auf den oben genannten exakten v41-Commit und startet die verwaltete Laufzeit. Nach dem Setup `check` erneut ausführen und `current` mit diesem Commit abgleichen. Der ursprüngliche Checkout-Stand und die Python-Umgebung bleiben für die Wiederherstellung verfügbar. Voraussetzung sind die geprüften SQLite-Tabellen für Druckverlauf und Summen. Eine reine LMDB-Datenbank, ein abweichendes Schema oder ein Fork braucht eine eigene Migrationsprüfung.

Fehlt bei einer passenden Originalinstallation der exakte Ziel-Commit lokal, prüft `check` die Offline-Dateien und meldet `target_fetch_required` mit dem Ziel des erkannten Ausgangsstands. Bei `install` ruft das Setup genau diesen Commit per HTTPS aus dem offiziellen Moonraker-Repository ab und prüft das vollständige Profil. `strategy: direct_to_v41` bezeichnet die vier Direktwechsel.

Das Setup registriert die separate Werkzeugzeile `k1c_moonraker_check`. Für die Registrierung und Quellcode-Updates muss der Drucker die offiziellen öffentlichen Repositories erreichen können. Meldet das Setup `status: prepared` und `gui_ready: true`, das exakte `target` in Mainsail unter **Maschine → Update-Manager** oder im Update-Manager von Fluidd prüfen. Nur die Zeile **Moonraker** aktualisieren und nach der Wiederverbindung `verify` ausführen. Meldet das Setup, dass es auf ein Profil wartet, bleibt der aktuelle Moonraker-Pin aktiv.

Die Zeile `k1c_moonraker_check` folgt stabilen Werkzeug-Releases in ihrem eigenen Checkout. Dort können neue stabile Tags und Releases erscheinen. Ungetaggte Entwicklungscommits liegen außerhalb dieses Kanals. Die Werkzeugzeile aktualisiert diesen getrennten Checkout. Die Zeile **Moonraker** installiert ein vorbereitetes Moonraker-Ziel. Andere eingerichtete Anwendungen folgen ihren eigenen Update-Einstellungen.

## Spätere Moonraker-Updates prüfen und ausführen

### Automatische Vorbereitung

Für eine unterstützte verwaltete Installation den folgenden Befehl ausführen, sobald die aktuelle Werkzeugversion im registrierten Checkout vorliegt. Damit schaltest du den Hintergrunddienst ausdrücklich ein. Bei der Erstinstallation dafür `tools/setup.py install --enable-auto` aus dem entpackten Installer verwenden.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py enable-auto
```

Der Dienst prüft nach seinem Start und ungefähr alle fünf Minuten das exakte Ziel an der Spitze des offiziellen Upstream-Zweigs. Ein zulässiges Ziel wird nur im Leerlauf bei leerer Druckwarteschlange und ohne aktiven oder pausierten Druck vorbereitet. Um das Angebot bereitzustellen, kann Moonraker neu geladen werden. Dabei kann die Verbindung zu Mainsail oder Fluidd kurz abbrechen. Es gelten dieselben Kompatibilitätsregeln wie bei der manuellen Vorbereitung. Kann der Dienst die Zulässigkeit nicht feststellen, bleiben der aktuelle Checkout und Pin bestehen. Für die Installation bestätigst du das vorbereitete Ziel weiterhin in der normalen Zeile **Moonraker**.

`tools/setup.py check` im registrierten Checkout über deine autorisierte SSH-Verbindung ausführen, um den Zustand am Drucker zu prüfen. Der folgende Befehl beendet den Hintergrunddienst. Bei einem noch vorbereiteten Angebot stellt das Setup den vorherigen Pin wieder her, sofern das sicher möglich ist. Andernfalls meldet es den noch offenen Wechsel. Vor weiteren Schritten den Zustand mit `check` prüfen.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py disable-auto
```

### Manuelle Vorbereitung und SSH-Updates

Für die manuelle Vorbereitung den Setup-Befehl aus dem Werkzeug-Checkout für jedes neue Ziel ausführen. Das Setup prüft die aktive verwaltete Installation und verwendet die vorhandene Basis weiter. Sobald `status: prepared` und `gui_ready: true` für das beabsichtigte Ziel erscheinen, die normale Zeile **Moonraker** aktualisieren.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/setup.py install
```

Für die Prüfung eines exakten Ziels oder das zusammengefasste SSH-Update den Wartungsstarter verwenden. Falls der Starter im Checkout fehlt, den Starter der installierten Werkzeugversion verwenden. Bei v0.2.2 liegt er unter `/usr/data/k1c-moonraker-tool/v0.2.2/tools/maintenance.py`.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check
```

Die Prüfung ermittelt das offizielle Upstream-Ziel unabhängig vom aktuellen Pin. Der exakte Wechsel von v39 auf v41 ist durch ein geprüftes Profil abgedeckt. Ein späterer Commit an der Spitze des offiziellen Upstream-Zweigs kann automatisch zulässig sein, wenn er ein Fast-forward ist, die Dateien für Python- und Systemabhängigkeiten identisch sind und sich ausschließlich zulässige, nicht ausführbare Dokumentationsdateien geändert haben. Änderungen an Code, Abhängigkeiten oder Systemdateien erfordern ein geprüftes Profil. Übereinstimmende Python-Pakete allein belegen keine Kompatibilität. `target_not_local` bedeutet, dass das Ziel erst abgerufen und geprüft werden muss. Bei `waiting_for_profile` bleibt der aktuelle Pin aktiv.

Für das zusammengefasste SSH-Update den vollständigen Ziel-Hash aus `check` prüfen und in derselben Sitzung als `target_commit` setzen. Dieses Beispiel prüft das getestete v41-Ziel. Nach Bestätigung des Wechsels `update --target` ausführen. Der Befehl bereitet das Ziel vor, führt das Moonraker-Einzelupdate aus und prüft das Ergebnis.

```sh
target_commit=c390c46f04149ca5960b5bc40f4576573e1b0e66
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check --target "$target_commit"
```

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py update --target "$target_commit"
```

Für ein bereits vom Setup vorbereitetes Ziel startet `apply` das Einzelupdate aus SSH.

Nach einem Update in der Oberfläche mit diesem Befehl den exakten Zielstand, Klippers Bereitschaft und die Offline-Pakete prüfen. Bricht bei einem der beiden Wege die Verbindung ab, erneut verbinden und vor weiteren Schritten prüfen.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py verify
```

## Wiederherstellen oder zur Originalinstallation zurückkehren

Den Rückweg wählen, der zum gespeicherten Zustand passt. Ist der Checkout nicht verfügbar, akzeptiert auch der lokale Starter im Versionsverzeichnis dieselben Befehle. Vor `rollback-managed` den Hintergrunddienst mit `disable-auto` ausschalten, wenn er das Update nicht erneut anbieten soll.

`rollback-managed` stellt den vorherigen verwalteten Commit und Pin wieder her und behält die verwaltete Laufzeit bei.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py rollback-managed
```

`restore-stock` kehrt zur ursprünglichen Python-Umgebung, Konfiguration und zum ursprünglichen Startskript zurück. Ein interaktives Terminal und zwei unterschiedliche Bestätigungen sind erforderlich. Zuerst `ja` oder `yes` eingeben, danach `RESTORE STOCK`.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py restore-stock
```

Beide Rückwege erhalten den aktuellen Druckverlauf. Wird das Setup unterbrochen, erneut verbinden und `tools/setup.py check` aus dem entpackten Installer-Ordner ausführen. Bei `initial_pending` oder `transition_pending` die Ausgabe und Wiederherstellungsdateien behalten und vor einer weiteren Installation oder Aktualisierung den gemeldeten Wiederherstellungsschritt klären.

Bleibt Moonraker nach einem unterbrochenen Direktwechsel gestoppt, den Basisinstaller der installierten Version mit `status` prüfen und den protokollierten Rückbau mit `rollback` auslösen. Bei v0.2.2 liegt er unter `/usr/data/k1c-moonraker-tool/v0.2.2/tools/install.py`. Hat die Aktivierung eine Änderung im Druckverlauf erkannt, die aktuelle Datenbank und ihre Sicherung vor weiteren Wiederherstellungsschritten aufbewahren.

## Validierung und Lizenz

An meinem K1C habe ich die Basisinstallation auf originalem v39, einen früheren Pilotwechsel von v35 auf v39 und den verwalteten Wechsel v39 → v41 → v39 getestet. Beim Mainsail-Test mit v0.2.0 schlug der Moonraker-Neustart fehl. Mit v0.2.1 bestanden der automatische Neustart nach dem Mainsail-Update und ein separater Neustart des Druckers. Die Gerätetests prüften Klipper, Paketkonsistenz und Druckverlauf.

Im Windows-Subsystem für Linux (WSL) bestanden alle 125 Tests für Installer und Wartungswerkzeuge. Für die vier älteren Ausgangscommits umfassten die Tests den Direktwechsel auf v41, den Rückbau und den SQLite-Druckverlauf. Separate WSL-Läufe mit echtem Moonraker und simulierten Druckereignissen bestätigten, dass Druckverlauf und Summen bei jedem Rundlauf erhalten blieben. Um ein Downgrade zu vermeiden, blieb mein K1C für diese Prüfungen auf seinem bisherigen Stand. Die Gerätetests für diese vier Direktwechsel stehen aus.

Vor künftigen Werkzeug-Releases teste ich den aktuellen verwalteten Update-Ablauf weiterhin an meinem eigenen K1C und dokumentiere den Umfang der Gerätetests. Ich bemühe mich, relevante Änderungen an Moonraker zu prüfen und nötige Werkzeug-Updates so bald wie möglich bereitzustellen.

Für den Installer gilt die [MIT-Lizenz](LICENSE). Die mitgelieferten Komponenten haben eigene Lizenzen. Das separate Archiv `k1c-moonraker-installer-corresponding-source.tar.gz` enthält die zugehörigen Drittquellen und Build-Änderungen. Für das Setup das Installer-ZIP verwenden.
