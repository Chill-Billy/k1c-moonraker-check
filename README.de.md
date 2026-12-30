# K1C-Moonraker-Installer

[English](README.md) · [Anleitung für Codex, Claude und andere Assistenten](ASSISTED-SETUP.md#deutsch)

Der Installer richtet für Moonraker auf einem unterstützten Creality K1C eine eigene Python-3.13-Umgebung mit lokalen Wheels ein. Er passt den Neustart des Moonraker-Dienstes an und richtet das verwaltete v39-Profil ein. Das Wartungswerkzeug v0.2.0 prüft spätere Ziele und bereitet den exakten Commit für ein Moonraker-Einzelupdate in Mainsail, Fluidd oder per CLI vor.

## Einstieg

- **Die verwaltete Basis v0.1.0 läuft bereits mit Moonraker v39.** Direkt zu [Wartungswerkzeug v0.2.0 einrichten](#wartungswerkzeug-v020-einrichten).
- **Erstinstallation.** Mit [Offline-Dateien vorbereiten](#offline-dateien-vorbereiten) beginnen. Zuerst die Basis v0.1.0 einrichten und Moonraker v39 erreichen. Anschließend das Wartungswerkzeug einrichten.

Wenn du **Codex, Claude, ChatGPT oder einen anderen KI-Assistenten mit Terminalzugriff** nutzt, gib ihm die [zweisprachige Anleitung für Assistenten](ASSISTED-SETUP.md#deutsch) und diese README. Die Anleitung beschreibt den vollständigen Ablauf vom ersten Check bis zum verifizierten Update. Der Assistent führt die verfügbaren Schritte aus. Du bestätigst Änderungen am Drucker und meldest dich bei Bedarf selbst an.

## Unterstütztes Installationsprofil

- Creality K1C mit Firmware `1.3.3.46`, dem originalen Guilouz-Startskript für Moonraker, der ursprünglichen Python-Umgebung und dem Dienstanbieter `supervisord_cli`.
- Ein regulärer Git-Checkout von `Arksine/moonraker` mit unveränderten versionierten Dateien. Für den Basis-Installer muss der exakte v39-Commit lokal vorhanden sein.
- Die ursprüngliche Ordnerstruktur der Moonraker-Daten und eine `moonraker.conf` ohne Includes und ohne vorhandenen Abschnitt `[update_manager moonraker]`.
- Moonraker ist mit einem bereiten Klipper im Leerlauf verbunden. Aktive oder pausierte Drucke beenden, die Druckwarteschlange leeren, beide Heizsollwerte auf null abfallen lassen und laufende Updates abwarten. Der Drucker bleibt während Installation, Update und Rückbau im Leerlauf.

Der Installer hält bei einem nicht unterstützten Profil oder einer unerwarteten Änderung an. Vorhandene Erweiterungen und Einstellungen bei einer fehlgeschlagenen Prüfung beibehalten.

### Unterstützte Moonraker-Stände

| Ausgangsstand | Basis-Installer v0.1.0 (`check`, `install`) | Wartungswerkzeug v0.2.0 |
|---|---|---|
| Originalinstallation auf `v0.11.0-35-g43264ce` | Ältester unterstützter Startcommit. Die Basis einrichten und danach das erste Einzelupdate auf v39 abschließen. | Nach dem Wechsel auf verwaltetes v39 einrichten. |
| Originalinstallation auf `v0.11.0-39-g44c800f` | Unterstützt. Die Basis einrichten, Moonraker steht bereits auf dem ersten Ziel. | Anschließend einrichten. |
| Mit v0.1.0 verwaltetes v39 | Die Basis ist aktiv. | Unterstützter Einstieg für `check`, `register-tool` und das hinterlegte Update auf v41. |
| Mit dem Werkzeug verwaltetes `v0.11.0-41-gc390c46` | Wartung über v0.2.0. | Unterstützt mit dem gespeicherten Übergang. Spätere Ziele werden separat geprüft. |
| Ältere oder andere Startcommits wie `v0.11.0-0`, `v0.11.0-31` oder eine Originalinstallation auf v41 | Außerhalb des Basisprofils. | Eine passende aktive Basis und ein verwalteter Stand sind Voraussetzung. |

Der Basis-Installer erkennt die vollständigen Startcommits `43264ce144209740d7e6c6968f52f42cfacd74e6` (v35) und `44c800f5b01becb9d98e45ce5defc83baa16139f` (v39). v39 ist sein einziges Moonraker-Updateziel. Die Tabelle gilt für die angegebenen Git-Commits auf dem oben beschriebenen K1C-Profil. `verify-bundle` prüft die Paketdateien auf dem PC. `check` auf dem K1C entscheidet über das Geräteprofil.

## Offline-Dateien vorbereiten

Für eine Neuinstallation den [Basis-Installer v0.1.0](https://github.com/Chill-Billy/k1c-moonraker-check/releases/tag/v0.1.0) mit den dazugehörigen Offline-Dateien verwenden. Die folgenden drei Dateien gemeinsam im Verzeichnis `bundle` neben `tools/` und `profile.json` ablegen. Die inneren Archive in der gelieferten Form behalten.

- `k1c-moonraker-runtime.tar.gz`
- `k1c-moonraker-wheels.tar.gz`
- `requirements-cp313-linux-mips.txt`

`tools/`, `profile.json` und `bundle/` über die vorhandene SFTP-Verbindung nach `/usr/data/k1c-moonraker-tool` kopieren. Dokumentation, Lizenzen und Quellarchive können auf dem PC bleiben. In einer Root-SSH-Sitzung nach `/usr/data/k1c-moonraker-tool` wechseln. Die Befehle verwenden das `python3.8` der Drucker-Firmware.

## Prüfen und installieren

Bei veralteten Updateinformationen in Mainsail im Leerlauf die Updateliste aktualisieren. Anschließend die Offline-Dateien und den Drucker in der SSH-Sitzung prüfen.

```sh
python3.8 -Es -B tools/install.py verify-bundle --bundle ./bundle
python3.8 -Es -B tools/install.py check
```

Der erste Befehl prüft die Offline-Dateien gegen `profile.json` und meldet die entpackte Größe. Der zweite prüft das Gerät, den Dienst und dessen Git-Checkout. Erst fortfahren, wenn beide Befehle erfolgreich waren. Der Installer prüft den freien Speicher vor dem Entpacken, sichert die aktive Konfiguration, das Startskript und die Druckdatenbank und startet Moonraker neu. Mainsail kann kurz die Verbindung verlieren.

Nach dem Kopieren der Dateien müssen auf der Datenpartition rund 264 MiB frei sein. Darin enthalten sind der vorübergehende Platz zur Vorbereitung und eine freie Reserve. Der Installer räumt seine internen Archivkopien auf. Das Offline-Archiv auf dem PC und das kleine Installer-Verzeichnis für `status` und `rollback` auf dem Drucker aufbewahren. Nach erfolgreicher Installation kann das übertragene `bundle/` entfernt werden.

```sh
python3.8 -Es -B tools/install.py install --bundle ./bundle
python3.8 -Es -B tools/install.py status
```

Nach der Installation prüfen, ob der gespeicherte Status `active` lautet, Mainsail wieder verbunden ist und Klipper bereit meldet. Bei einer Fehlermeldung die Wiederherstellungsdateien behalten und den Abschnitt zum Rückbau beachten.

## Moonrakers erstes Update auf v39 abschließen

Das Profil legt das Ziel für Moonrakers eigenen Update-Eintrag fest. Die vorhandenen Einträge für Mainsail selbst, Klipper und Erweiterungen folgen weiterhin ihren eigenen Einstellungen. Die automatische Suche prüft, welche Versionen verfügbar sind. Die Installation der geprüften Moonraker-Version wird separat gestartet.

Bei v0.11.0-35 die Liste in Mainsail unter **Maschine → Update-Manager** oder im Update-Manager von Fluidd aktualisieren. Das Moonraker-Ziel v0.11.0-39 prüfen und in der Zeile **Moonraker** auf **Aktualisieren** klicken. Ist v0.11.0-39 bereits installiert, ist das erste Ziel erreicht. Beim Einzelupdate greift Moonraker auf das konfigurierte Git-Repository zu. Die Python-Pakete kommen aus dem lokalen Wheel-Bestand.

Nach dem Dienstneustart auf die Wiederverbindung der Oberfläche warten. Moonraker v0.11.0-39, Klippers Bereitschaft und den erwarteten Druckverlauf bestätigen. Mit `status` den kurzen Commit `44c800f5` und die erfüllten Offline-Paketanforderungen prüfen. Bei einem Verbindungsabbruch während des Updates zuerst den installierten Stand prüfen.

## Wartungswerkzeug v0.2.0 einrichten

Mit dem aktiven verwalteten v39-Profil `k1c-moonraker-maintenance-v0.2.0.zip` und `SHA256SUMS.txt` herunterladen. Beide Dateien im selben Ordner ablegen. In PowerShell zeigt `Get-FileHash ./k1c-moonraker-maintenance-v0.2.0.zip -Algorithm SHA256` die Prüfsumme zum Abgleich. Unter Linux prüft `sha256sum -c SHA256SUMS.txt` den ZIP-Inhalt gegen die veröffentlichte Prüfsumme. Nach erfolgreicher Prüfung das Archiv entpacken und über SFTP diese beiden Pfade kopieren.

| Aus dem Wartungs-ZIP | Ziel auf dem K1C |
|---|---|
| `k1c_maintenance/` | `/usr/data/k1c-moonraker-tool/k1c_maintenance/` |
| `tools/maintenance.py` | `/usr/data/k1c-moonraker-tool/tools/maintenance.py` |

Wenn die v0.1.0-Installerdateien an einem anderen Ort liegen, zuvor `tools/` und `profile.json` aus dem ursprünglichen v0.1.0-ZIP nach `/usr/data/k1c-moonraker-tool` kopieren. Der Wartungsablauf verwendet die vorhandene Runtime und die lokalen Wheels. Die Wiederherstellungsdateien aufbewahren.

Das Python 3.8 der Drucker-Firmware in einer vorhandenen Root-SSH-Sitzung verwenden. Mit dem Starter aus dem ZIP lässt sich das angebotene Moonraker-Ziel schon vor der Registrierung prüfen.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool/tools/maintenance.py check
```

`check` liest den Stand und ändert den Pin nicht. Ein unbekanntes Update-Ziel kann weiterhin auf ein Profil warten, während die separate Werkzeugzeile eingerichtet wird. Vor der Registrierung prüfen, dass Klipper bereit ist, der Drucker im Leerlauf ist, beide Heizsollwerte null sind, die Druckwarteschlange leer ist und laufende Updates abgeschlossen sind.

### Getrennte Werkzeugzeile registrieren

Bei aktivem verwaltetem v39-Profil diesen Befehl einmal ausführen, um `k1c_moonraker_check` zum Update-Manager in Mainsail und Fluidd hinzuzufügen.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool/tools/maintenance.py register-tool
```

Die Registrierung klont das offizielle öffentliche Werkzeug-Repository nach `/usr/data/k1c-moonraker-tool-source`, ergänzt die Zeile und startet Moonraker mit seinem bisherigen Pin neu. Der Drucker muss das Repository erreichen können. Nach der Wiederverbindung prüfen, ob der Update-Manager `k1c_moonraker_check` zeigt und **Moonraker** weiterhin auf v39 steht. Die Werkzeugzeile aktualisiert den getrennten Checkout über den Kanal `stable`. Die Zeile **Moonraker** installiert ein vorbereitetes Moonraker-Ziel.

## Moonraker ab v39 warten

Die folgenden Befehle aus dem registrierten Checkout verwenden, sobald er das veröffentlichte Werkzeug v0.2.0 enthält. Der Starter aus dem ZIP unter `/usr/data/k1c-moonraker-tool/tools/maintenance.py` akzeptiert dieselben Befehle und bleibt für die Wiederherstellung lokal verfügbar.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check
```

Die Prüfung ermittelt das offizielle Upstream-Ziel unabhängig vom aktuellen Pin und meldet, ob der exakte Wechsel unterstützt wird. Am Gerät geprüft ist der Wechsel von v39 auf `c390c46f04149ca5960b5bc40f4576573e1b0e66` (v0.11.0-41). Ein späterer Commit an der Spitze des offiziellen Upstream-Zweigs kann automatisch zugelassen werden, wenn er ein Fast-forward ist, die Dateien für Python- und Systemabhängigkeiten identisch sind und sich ausschließlich zulässige, nicht ausführbare Dokumentationsdateien geändert haben. Änderungen an Code, Abhängigkeiten oder Systemdateien erfordern ein geprüftes Profil. Die Übereinstimmung der Python-Pakete ist ein Teil dieser Prüfung. Bei `target_not_local` kann `prepare` oder `update` den exakten offiziellen Commit abrufen und prüfen. Wartet das Werkzeug auf ein Profil, bleibt der aktuelle Pin aktiv. Die Installation eines neuen Commits wird separat ausgelöst.

Den gemeldeten exakten Commit prüfen. In den folgenden Befehlen steht das geprüfte v41-Ziel. Nach Bestätigung des Ziels einen Updateweg wählen.

```sh
target_commit=c390c46f04149ca5960b5bc40f4576573e1b0e66
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py check --target "$target_commit"
```

- **Mainsail oder Fluidd.** Mit `prepare` das Ziel offline prüfen, Wiederherstellungsdaten sichern, den Pin ändern und Moonraker mit dem aktuellen Commit neu starten. Nach erfolgreicher Vorbereitung die Updateliste aktualisieren und das exakte vorbereitete Ziel bestätigen. Die Zeile **Moonraker** aktualisieren und nach der Wiederverbindung `verify` ausführen.

  ```sh
  python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py prepare --target "$target_commit"
  ```

  Nach dem Update und der Wiederverbindung prüfen.

  ```sh
  python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py verify
  ```

- **SSH.** `update` bereitet das Ziel vor, startet das Moonraker-Einzelupdate und prüft das Ergebnis. Bricht bei einem der beiden Wege die Verbindung ab, vor weiteren Schritten mit `verify` den installierten Commit, die Offline-Pakete und Klippers Zustand prüfen.

  ```sh
  python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py update --target "$target_commit"
  ```

## Wiederherstellen oder zurückbauen

Die Installer-Dateien und die auf dem Drucker angelegten Wiederherstellungsdateien aufbewahren. Einen Rückweg auswählen. Beide erhalten den aktuellen Druckverlauf.

`rollback-managed` stellt den vorherigen verwalteten Commit und Pin wieder her und behält die verwaltete Laufzeit bei.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py rollback-managed
```

`restore-stock` kehrt zur ursprünglichen Python-Umgebung, Konfiguration und zum ursprünglichen Startskript zurück. Dazu sind ein interaktives Terminal und zwei ausdrückliche Bestätigungen erforderlich. Zuerst `ja` oder `yes` und dann `RESTORE STOCK` eingeben.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool-source/tools/maintenance.py restore-stock
```

Ist der Starter im Checkout nicht verfügbar, den gewählten Rückweg mit dem lokalen Starter aus dem ZIP ausführen. Dieser Befehl startet beispielsweise dieselbe bestätigte Rückkehr zur Originalinstallation.

```sh
python3.8 -I -B /usr/data/k1c-moonraker-tool/tools/maintenance.py restore-stock
```

Bei einer unterbrochenen v0.1.0-Basisinstallation vor Einrichtung der Wartung die ursprüngliche Installer-Wiederherstellung in `/usr/data/k1c-moonraker-tool` verwenden. Zuerst den gespeicherten Status prüfen. Der Rückbau setzt einen Wiederherstellungseintrag voraus. Vor der Wiederherstellung den Leerlauf und eine leere Druckwarteschlange prüfen.

```sh
python3.8 -Es -B tools/install.py status
python3.8 -Es -B tools/install.py rollback
python3.8 -Es -B tools/install.py status
```

Der Rückbau stellt Moonrakers Git-Checkout, Python-Umgebung, Konfiguration und Startskript aus der Zeit vor der Installation wieder her. Er prüft den aktuellen Druckverlauf. Die laufende Datenbank bleibt erhalten, einschließlich der seit der Installation erfassten Drucke. Bei gestopptem Moonraker benötigt der Rückbau einen bereiten lokalen Klipper-Socket und prüft darüber Druck- und Heizstatus. Er hält an, falls der Druckerzustand unklar ist oder die Konfiguration Aufträge beim Dienststart lädt. Die Wiederherstellungsdateien bleiben verfügbar. Der abschließende Status soll `rolled-back` lauten. Bei einer geänderten Konfiguration, einem unbekannten Zustand oder einer unvollständigen Wiederherstellung die Dateien aufbewahren und vor weiteren Änderungen anhalten.

## Validierung und Lizenz

Der zusammengestellte Installer mit Python 3.13.18 und pip 26.3.1 wurde auf einem K1C mit Firmware 1.3.3.46 und Moonraker v0.11.0-39 installiert. Der Gerätetest umfasste Installation, Dienstneustart, Offline-Paketprüfung und Rückbau bei gestopptem Moonraker. Die Installation belegte auf diesem Gerät rund 96 MiB mehr als die ursprüngliche Umgebung.

Der Wechsel von v35 auf v39 wurde am K1C mit einer früheren Pilotfassung der Laufzeit und dem Neustart-Hook geprüft. Die Zulassung von v35 und v39 sowie die Ablehnung älterer Beispielstände wurden mit der Profilprüfung des veröffentlichten Installers lokal geprüft. Ein Test mit geänderter Abhängigkeit nutzte Moonrakers echten Update-Manager mit einer Test-Erweiterung und lokalen Wheels. Beim absichtlich fehlenden Wheel meldete die API Erfolg und Git wechselte den Stand, während die alte Paketversion installiert blieb. [Test mit geänderter Abhängigkeit](https://github.com/Chill-Billy/k1c-moonraker-check/blob/v0.1.0/tests/probe_update_dependency.py)

Auch das verwaltete Einzelupdate von v39 auf v41 und der Rückwechsel auf v39 wurden am K1C geprüft. Der Test umfasste exakten Commit und Pin, Klippers Bereitschaft, Offline-Pakete, lokale Erweiterungen und den aktuellen Druckverlauf. Der Wartungstest prüfte die Bestätigungen für die Rückkehr zur Originalinstallation. Der vollständige Rückbau wurde separat mit dem ursprünglichen Installer getestet.

Für den Installer gilt die [MIT-Lizenz](LICENSE). Der Basis-Release v0.1.0 enthält das Archiv `k1c-moonraker-installer-corresponding-source.tar.gz` mit den zugehörigen Quellen und Build-Änderungen der mitgelieferten Komponenten. [Drittlizenzen und Quellenregister](https://github.com/Chill-Billy/k1c-moonraker-check/blob/v0.1.0/licenses/README.de.md)
