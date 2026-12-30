# K1C-Moonraker-Installer

[English](README.md) · [Assistierte Installation](ASSISTED-INSTALL.md)

Der Installer richtet für Moonraker auf einem unterstützten Creality K1C eine eigene Python-3.13-Umgebung mit lokalen Wheels ein. Er passt den Neustart des Moonraker-Dienstes an und begrenzt dessen integrierte Aktualisierung auf einen exakten Commit. Für Updates in Mainsail unter **Maschine → Update-Manager** die einzelne Moonraker-Zeile verwenden.

## Unterstütztes Profil

- Creality K1C mit Firmware `1.3.3.46`, dem originalen Guilouz-Startskript für Moonraker, der ursprünglichen Python-Umgebung und dem Dienstanbieter `supervisord_cli`.
- Ein regulärer Git-Checkout von `Arksine/moonraker` mit unveränderten versionierten Dateien. Installiert sein muss Commit `43264ce144209740d7e6c6968f52f42cfacd74e6` (v0.11.0-35) oder `44c800f5b01becb9d98e45ce5defc83baa16139f` (v0.11.0-39). Letzterer ist das einzige unterstützte Updateziel. Sein Git-Objekt muss lokal vorhanden sein.
- Die ursprüngliche Ordnerstruktur der Moonraker-Daten und eine `moonraker.conf` ohne Includes und ohne vorhandenen Abschnitt `[update_manager moonraker]`.
- Moonraker ist mit einem bereiten Klipper im Leerlauf verbunden. Aktive oder pausierte Drucke beenden, die Druckwarteschlange leeren, beide Heizsollwerte auf null abfallen lassen und laufende Updates abwarten. Der Drucker bleibt während Installation, Update und Rückbau im Leerlauf.

Der Installer hält bei einem nicht unterstützten Profil oder einer unerwarteten Änderung an. Vorhandene Erweiterungen und Einstellungen bei einer fehlgeschlagenen Prüfung beibehalten. Die Festlegung des Ziel-Commits begrenzt diese Installation auf v0.11.0-39. Für eine spätere Moonraker-Version ist ein separat geprüftes Profil mit passenden Offline-Dateien erforderlich.

## Offline-Dateien vorbereiten

Installer und dazugehörige Dateien aus derselben Distribution verwenden. Die folgenden drei Dateien gemeinsam im Verzeichnis `bundle` neben `tools/` und `profile.json` ablegen. Die beiden inneren Archive bleiben in der gelieferten Form erhalten. Falls die passenden Dateien fehlen, hier anhalten.

- `k1c-moonraker-runtime.tar.gz`
- `k1c-moonraker-wheels.tar.gz`
- `requirements-cp313-linux-mips.txt`

`tools/`, `profile.json` und `bundle/` über die vorhandene SSH- oder SFTP-Verbindung in ein Verzeichnis auf der Datenpartition des Druckers kopieren. Dokumentation, Lizenzen und Quellarchive können auf dem PC bleiben. In einer Root-SSH-Sitzung in das Verzeichnis mit `tools/` und `profile.json` wechseln. Die Befehle verwenden das `python3.8` der Drucker-Firmware.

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

## Einzelupdate über Mainsail

Das Profil legt das Ziel für Moonrakers eigenen Update-Eintrag fest. Die vorhandenen Einträge für Mainsail selbst, Klipper und Erweiterungen folgen weiterhin ihren eigenen Einstellungen. Die automatische Suche prüft, welche Versionen verfügbar sind. Die Installation der geprüften Moonraker-Version wird separat gestartet.

Bei v0.11.0-35 die Updateliste unter **Maschine → Update-Manager** aktualisieren, das Moonraker-Ziel v0.11.0-39 prüfen und in der Zeile **Moonraker** auf **Aktualisieren** klicken. Ist v0.11.0-39 bereits installiert, ist das Ziel dieses Profils erreicht. Beim Einzelupdate greift Moonraker auf das konfigurierte Git-Repository zu. Die Python-Pakete kommen aus dem lokalen Wheel-Bestand. **Alles aktualisieren** gehört nicht zu diesem Ablauf.

Nach dem Dienstneustart auf die Wiederverbindung in Mainsail warten. Moonraker v0.11.0-39, Klippers Bereitschaft und den erwarteten Druckverlauf bestätigen. Mit `status` den kurzen Commit `44c800f5` und die erfüllten Offline-Paketanforderungen prüfen. Bei einem Verbindungsabbruch während des Updates zuerst den installierten Stand prüfen.

## Wiederherstellen oder zurückbauen

Die Installer-Dateien und die auf dem Drucker angelegten Wiederherstellungsdateien aufbewahren. In derselben Root-SSH-Verbindung zuerst den gespeicherten Status prüfen. Der Rückbau setzt einen Wiederherstellungseintrag des Installers voraus. Wenn Moonraker erreichbar ist, vor dem Rückbau den Drucker in den Leerlauf versetzen und die Warteschlange leeren.

```sh
python3.8 -Es -B tools/install.py status
python3.8 -Es -B tools/install.py rollback
python3.8 -Es -B tools/install.py status
```

Der Rückbau stellt Moonrakers Git-Checkout, Python-Umgebung, Konfiguration und Startskript aus der Zeit vor der Installation wieder her. Er prüft den aktuellen Druckverlauf. Die laufende Datenbank bleibt erhalten, einschließlich der seit der Installation erfassten Drucke. Bei gestopptem Moonraker benötigt der Rückbau einen bereiten lokalen Klipper-Socket und prüft darüber Druck- und Heizstatus. Er hält an, falls der Druckerzustand unklar ist oder die Konfiguration Aufträge beim Dienststart lädt. Die Wiederherstellungsdateien bleiben verfügbar. Der abschließende Status soll `rolled-back` lauten. Bei einer geänderten Konfiguration, einem unbekannten Zustand oder einer unvollständigen Wiederherstellung die Dateien aufbewahren und vor weiteren Änderungen anhalten.

## Validierung und Lizenz

Der zusammengestellte Installer mit Python 3.13.18 und pip 26.3.1 wurde auf einem K1C mit Firmware 1.3.3.46 und Moonraker v0.11.0-39 installiert. Der Gerätetest umfasste Installation, Dienstneustart, Offline-Paketprüfung und Rückbau bei gestopptem Moonraker. Die Installation belegte auf diesem Gerät rund 96 MiB mehr als die ursprüngliche Umgebung.

Das Moonraker-Einzelupdate von v35 auf v39 wurde separat mit getrennter Laufzeit und Neustart-Hook geprüft. Beide Commits haben dieselben Python-Anforderungen. Ein eigener [Test mit geänderter Abhängigkeit](tests/probe_update_dependency.py) nutzte Moonrakers echten Update-Manager mit einer erzeugten Git-Erweiterung und lokalen Wheels. Er prüfte die Paketversion nach dem Update. Beim absichtlich fehlenden Wheel meldete die API Erfolg und Git wechselte den Stand, während die alte Paketversion installiert blieb.

Für den Installer gilt die [MIT-Lizenz](LICENSE). Mitgelieferte Komponenten stehen unter ihren jeweiligen Lizenzen. Die [Drittlizenzen und das Quellenregister](licenses/README.de.md) dokumentieren ihre Herkunft. Das Archiv `k1c-moonraker-installer-corresponding-source.tar.gz` enthält die zugehörigen Quellen und Build-Änderungen.
