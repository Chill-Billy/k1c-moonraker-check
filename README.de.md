# K1C Moonraker Check

Installation, Diagnose und verwaltete Moonraker-Updates für unterstützte Creality-K1C-Konfigurationen.

Gepflegt von Chill-Billy.

[English](README.md) · [FAQ](FAQ.md#häufige-fragen) · [Assistierte Einrichtung und Wartung](ASSISTED-SETUP.md) · [Änderungsverlauf](CHANGELOG.de.md)

[Stabilen Installer v0.2.2 und Prüfsummendatei herunterladen](https://github.com/Chill-Billy/k1c-moonraker-check/releases/tag/v0.2.2).

Das Installations-ZIP enthält die Python-3.13-Laufzeit, lokale Wheels und Wartungswerkzeuge. Das Setup erkennt den Ausgangszustand des Druckers. Ein vorbereitetes Update installierst du über die Zeile **Moonraker** in Mainsail oder Fluidd.

Wenn du Codex, Claude, ChatGPT oder einen anderen Assistenten nutzt, gib ihm diese README und die [assistierte Einrichtungsanleitung](ASSISTED-SETUP.md). Der Assistent kann die Prüfungen und freigegebenen Schritte ausführen. Du bestätigst Änderungen am Drucker und meldest dich bei Bedarf selbst in deinem Client an.

Mit v0.2.2 habe ich an meinem K1C die direkten Wechsel von den exakten Originalständen v31, v35 und v39 auf v41 geprüft. Bei der Übernahme von originalem v41 blieb der Commit gleich. In allen vier Fällen blieb der Druckverlauf auch nach dem Rückbau erhalten. Die [Testnachweise](#validierung-und-lizenz) umfassen auch die fünf älteren Ausgangsstände, die in WSL getestet wurden.

## Pillow-Fehler bei Moonraker-Updates

Wenn ein Moonraker-Update auf deinem Creality K1C immer ältere Pillow-Quellarchive lädt oder an den Pillow-Paketmetadaten scheitert, prüfe zuerst deinen Ausgangsstand. Auf unterstützten Guilouz-Installationen verwendet der Installer vorgefertigte Offline-Wheels, sodass Pillow auf dem Drucker nicht gebaut werden muss.

Gleiche für die Erstinstallation die K1C-Firmware und den exakten Moonraker-Commit mit den [unterstützten Ausgangsständen](#unterstützte-ausgangsstände) ab.

Wenn Moonraker nicht startet und im Log `ModuleNotFoundError: No module named 'dbus_fast'` steht, beginne mit der [lesenden Diagnose](#diagnose-ohne-moonraker).

## Aus einem ZIP installieren

1. `k1c-moonraker-installer-v0.2.2.zip` und `SHA256SUMS.txt` aus demselben freigegebenen Paket verwenden. Auf dem PC die SHA-256-Prüfsumme des ZIPs mit der Prüfsummendatei abgleichen und das ZIP entpacken. Die inneren Archive unter `bundle/` in der gelieferten Form behalten. Wer das Offline-Paket zusätzlich am PC prüfen möchte, führt aus dem entpackten Ordner `python -I -B tools/setup.py verify-bundle` aus.
2. Den vollständigen entpackten Ordner über den vorhandenen SFTP-Zugang in ein neues Verzeichnis auf der Datenpartition des Druckers übertragen, zum Beispiel `/usr/data/k1c-moonraker-setup-v0.2.2`. In der Root-SSH-Sitzung in das Verzeichnis mit `tools/` und `bundle/` wechseln. Klipper muss bereit und der Drucker im Leerlauf sein. Aktive oder pausierte Drucke beenden und prüfen, dass beide Heizsollwerte null sind, die Druckwarteschlange leer ist und laufende Updates abgeschlossen sind.
3. Das erkannte Profil und den Plan prüfen. Den aktuellen Stand und ein gegebenenfalls angezeigtes Ziel vor der Installation abgleichen. Das Setup hält bei einer nicht unterstützten Installation oder einer unerwarteten Änderung an. Wenn Moonraker nicht erreichbar ist, zuerst die [lesende Diagnose](#diagnose-ohne-moonraker) ausführen.

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py check
   ```

4. Wenn das Setup den Drucker ändern darf, diesen Befehl ausführen. Vor der Ausführung prüft das Setup den Plan erneut. Es kann Moonraker neu starten und die Verbindung zur Oberfläche kurz unterbrechen.

   ```sh
   /usr/bin/python3.8 -I -B tools/setup.py install
   ```

   Um die automatische Vorbereitung bereits bei der Installation einzuschalten, `install` um `--enable-auto` ergänzen. Zuerst den Abschnitt zur [automatischen Vorbereitung](#automatische-vorbereitung) lesen.

Bei einer Erstinstallation müssen nach dem Upload rund 264 MiB auf der Datenpartition frei sein. Darin enthalten sind der vorübergehende Platz zur Vorbereitung und eine freie Reserve. Die Übernahme und der Direktwechsel auf die verwaltete v41-Laufzeit reservieren zusätzlich die Größe der SQLite-Datenbank für deren Sicherung. Das Setup verwendet standardmäßig `bundle/` im Paketordner. Die Option `--bundle` kann ein anderes Verzeichnis mit denselben geprüften Dateien auswählen. Das Setup hält die geprüften Werkzeuge für die Wartung unter `/usr/data/k1c-moonraker-tool` bereit. Das ZIP und die Wiederherstellungsdateien aufbewahren.

## Unterstützte Ausgangsstände

Der Installer prüft auf Creality K1C mit Firmware `1.3.3.46`. Eine Originalinstallation braucht das unterstützte Guilouz-Startskript, den Dienstanbieter `supervisord_cli` und einen regulären, sauberen Git-Checkout von `Arksine/moonraker`. Die Ordnerstruktur der Moonraker-Daten muss dem erwarteten Stand entsprechen. Die `moonraker.conf` darf keine Includes und keinen vorhandenen Abschnitt `[update_manager moonraker]` enthalten.

| Stand vor dem Setup | Aktion des Setups |
| --- | --- |
| Original v0.9.3-77, `ccbfd6498941cb4d8b49d192c8dd34feacfbe84a` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v0.9.3-87, `06cdffa169109f5ca1309903ad0ee7c2f7f62111` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v0.9.3-130, `5b92e52e296d99ce43d1612ae83fb588ae47fc27` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v0.9.3-140, `bac55c65f84315ff5a3ba2e02a8fb9aff461ec4b` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v0.11.0-0, `985c1d0bbeb90bc057d34a232c9dc3b05e0c6c8d` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v31, `e0942594efb1c141ba2ff004257f5833aae21e28` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v35, `43264ce144209740d7e6c6968f52f42cfacd74e6` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v39, `44c800f5b01becb9d98e45ce5defc83baa16139f` | Wechselt nach Prüfung des SQLite-Layouts mit der gemeinsamen Laufzeit direkt auf den festgelegten v41-Commit. |
| Original v41, `c390c46f04149ca5960b5bc40f4576573e1b0e66` | Prüft das SQLite-Layout und startet die verwaltete Laufzeit auf demselben v41-Commit. |
| Bereits verwaltetes v31 oder v35 mit ursprünglichem v39-Pin und passendem Wiederherstellungseintrag | Schließt das erste Update auf v39 ab, sofern kein früherer Aufruf aussteht. |
| Unterstütztes aktives verwaltetes v39 (Commit oben) oder v41 (`c390c46f04149ca5960b5bc40f4576573e1b0e66`) | Verwendet die geprüfte verwaltete Laufzeit und ihren Wiederherstellungsstand weiter. |

Die acht Direktwechsel und die Übernahme von v41 verwenden die Laufzeit und Wheels aus demselben ZIP. Bei der Ersteinrichtung von einem der acht Original-Commits wechselt `strategy: direct_to_v41` direkt auf den exakten v41-Commit. `strategy: adopt_v41` behält den ursprünglichen v41-Commit bei und startet ihn mit der verwalteten Laufzeit. Nach beiden Wegen `check` erneut ausführen und `current` mit dem exakten v41-Commit abgleichen. Der ursprüngliche Checkout-Stand und die Python-Umgebung bleiben für die Wiederherstellung verfügbar. Voraussetzung sind die geprüften SQLite-Tabellen für Druckverlauf und Summen. Eine reine LMDB-Datenbank, ein abweichendes Schema oder ein Fork braucht eine eigene Migrationsprüfung.

Fehlt bei einer passenden Originalinstallation der exakte Ziel-Commit lokal, prüft `check` die Offline-Dateien und meldet `target_fetch_required` mit dem Ziel des erkannten Ausgangsstands. Bei `install` ruft das Setup genau diesen Commit per HTTPS aus dem offiziellen Moonraker-Repository ab und prüft das vollständige Profil.

Das Setup registriert die separate Werkzeugzeile `k1c_moonraker_check`. Für die Registrierung und Quellcode-Updates muss der Drucker die offiziellen öffentlichen Repositories erreichen können. Meldet das Setup `status: prepared` und `gui_ready: true`, das exakte `target` in Mainsail unter **Maschine → Update-Manager** oder im Update-Manager von Fluidd prüfen. Nur die Zeile **Moonraker** aktualisieren und nach der Wiederverbindung `verify` ausführen. Meldet das Setup, dass es auf ein Profil wartet, bleibt der aktuelle Moonraker-Pin aktiv.

Die Zeile `k1c_moonraker_check` folgt stabilen Werkzeug-Releases in ihrem eigenen Checkout. Dort können neue stabile Tags und Releases erscheinen. Ungetaggte Entwicklungscommits liegen außerhalb dieses Kanals. Die Werkzeugzeile aktualisiert diesen getrennten Checkout. Die Zeile **Moonraker** installiert ein vorbereitetes Moonraker-Ziel. Andere eingerichtete Anwendungen folgen ihren eigenen Update-Einstellungen.

## Diagnose ohne Moonraker

Wenn Moonraker gestoppt oder seine API nicht erreichbar ist, diesen Befehl aus dem entpackten Installer in der autorisierten Root-SSH-Sitzung ausführen. Er funktioniert auch bei einem unlesbaren Wiederherstellungsjournal und führt lokale, rein lesende Prüfungen aus. Der Bericht nennt einen möglichen nächsten Prüfschritt.

```sh
/usr/bin/python3.8 -I -B tools/setup.py diagnose
```

Der JSON-Bericht enthält feste Statuswerte für Dienstprozess, Startskript, Python-Umgebung, Datenbank und Wiederherstellung. `commit` ist der vollständige lokale Moonraker-Commit oder `null`. `reviewed_commit` zeigt an, ob er mit einem exakten Ausgangscommit des Installers übereinstimmt. `firmware` meldet die unterstützte Version `1.3.3.46` oder einen Statuswert. `database` erkennt die SQLite-Kennung oder eine nicht leere LMDB-Datei am erwarteten Ort. `mixed` steht für beides. Die reguläre Setup-Prüfung ermittelt vor der Installation die Dienstbereitschaft und kontrolliert das vollständige Profil.

| `next_step` | Aktion |
| --- | --- |
| `review_recovery` | Wiederherstellungsdateien aufbewahren und den protokollierten Stand vor einer neuen Installation klären. |
| `review_stopped_service` | Prüfen, warum Moonraker gestoppt ist oder der Prozess nicht eindeutig erkannt wurde. |
| `run_setup_check` | Bei bereitstehendem Moonraker und Klipper die reguläre Prüfung mit `check` ausführen. |
| `review_setup` | Die lokale Installation mit dem unterstützten Profil abgleichen und Abweichungen klären. |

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

Die Prüfung ermittelt das offizielle Upstream-Ziel unabhängig vom aktuellen Pin. Für bereits verwaltetes v39 ist der exakte Wechsel auf v41 durch ein geprüftes Profil abgedeckt. Ein späterer Commit an der Spitze des offiziellen Upstream-Zweigs kann automatisch zulässig sein, wenn er ein Fast-forward ist, die Dateien für Python- und Systemabhängigkeiten identisch sind und sich ausschließlich zulässige, nicht ausführbare Dokumentationsdateien geändert haben. Änderungen an Code, Abhängigkeiten oder Systemdateien erfordern ein geprüftes Profil. Übereinstimmende Python-Pakete allein belegen keine Kompatibilität. `target_not_local` bedeutet, dass das Ziel erst abgerufen und geprüft werden muss. Bei `waiting_for_profile` bleibt der aktuelle Pin aktiv.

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

`restore-stock` stellt den ursprünglichen Moonraker-Commit, die Python-Umgebung, die Konfiguration und das Startskript wieder her. Bei einer übernommenen Originalinstallation auf v41 bleibt der Commit bei v41. Ein interaktives Terminal und zwei unterschiedliche Bestätigungen sind erforderlich. Zuerst `ja` oder `yes` eingeben, danach `RESTORE STOCK`.

```sh
/usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py restore-stock
```

Beide Rückwege erhalten den aktuellen Druckverlauf. Wird das Setup unterbrochen, erneut verbinden und `tools/setup.py check` aus dem entpackten Installer-Ordner ausführen. Bei `initial_pending` oder `transition_pending` die Ausgabe und Wiederherstellungsdateien behalten und vor einer weiteren Installation oder Aktualisierung den gemeldeten Wiederherstellungsschritt klären.

Bleibt Moonraker nach einer unterbrochenen Übernahme oder einem Direktwechsel auf v41 gestoppt, zuerst die [lesende Diagnose](#diagnose-ohne-moonraker) und danach `status` mit dem installierten Basisinstaller ausführen. Der protokollierte Rückbau mit `rollback` setzt einen ruhenden Drucker und bestandene Wiederherstellungsprüfungen voraus. Bei v0.2.2 liegt der Basisinstaller unter `/usr/data/k1c-moonraker-tool/v0.2.2/tools/install.py` und wird mit `/usr/bin/python3.8 -I -B` gestartet. Hat die Aktivierung eine Änderung im Druckverlauf erkannt, die aktuelle Datenbank und ihre Sicherung vor weiteren Wiederherstellungsschritten aufbewahren.

## Validierung und Lizenz

An meinem K1C lief v0.2.2 in rekonstruierten Originalinstallationen mit den exakten Checkouts, den ursprünglichen Python-Umgebungen und Startskripten sowie einer Kopie der Druckdatenbank. Originales v31, v35 und v39 wechselten jeweils direkt auf v41 und danach zurück zum jeweiligen Ausgangscommit. Originales v41 übernahm die verwaltete Laufzeit und kehrte auf demselben Commit zur Originalumgebung zurück. Druckverlauf und Summen blieben in allen vier Rundläufen erhalten. Die lesende Diagnose lief auch bei gestopptem Moonraker. Anschließend habe ich die vorherige verwaltete v41-Installation wiederhergestellt.

Alle 145 Tests für Installer und Wartungswerkzeuge bestanden im Windows-Subsystem für Linux (WSL). Die fünf älteren Ausgangscommits v0.11.0-0, v0.9.3-77, v0.9.3-87, v0.9.3-130 und v0.9.3-140 wurden in WSL mit echtem Moonraker und simulierten Druckereignissen über v41 und zurück getestet. Druckverlauf und Summen blieben bei jedem Rundlauf erhalten.

Frühere Gerätetests umfassten die Basisinstallation auf originalem v39, den Pilotwechsel von v35 auf v39 und den verwalteten Wechsel v39 → v41 → v39. Beim Mainsail-Test mit v0.2.0 schlug der Moonraker-Neustart fehl. Mit v0.2.1 zeigten Mainsail und Fluidd das automatisch vorbereitete v41-Angebot an. Ich habe das Update in Mainsail ausgeführt und den automatischen Moonraker-Neustart geprüft. Ein separater Neustart des Druckers bestätigte, dass der Prüfdienst selbständig startet.

Vor künftigen Werkzeug-Releases teste ich den aktuellen verwalteten Update-Ablauf weiterhin an meinem eigenen K1C und dokumentiere den Umfang der Gerätetests. Ich bemühe mich, relevante Änderungen an Moonraker zu prüfen und nötige Werkzeug-Updates so bald wie möglich bereitzustellen.

Für den Installer gilt die [MIT-Lizenz](LICENSE). Die mitgelieferten Komponenten haben eigene Lizenzen. Das separate Archiv `k1c-moonraker-installer-corresponding-source.tar.gz` enthält die zugehörigen Drittquellen und Build-Änderungen. Für das Setup das Installer-ZIP verwenden.
