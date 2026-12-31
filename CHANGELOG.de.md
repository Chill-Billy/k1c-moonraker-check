# Änderungsverlauf

[English](CHANGELOG.md) · Deutsch

## v0.2.2 (unveröffentlicht)

- Den exakten Guilouz-Originalstand v41 mit der verwalteten Laufzeit übernehmen. Beim Setup und beim Rückbau bleibt der Commit bei v41.
- Direktwechsel auf den exakten v41-Commit für sechs geprüfte Original-Commits ergänzt, nämlich v31, v0.11.0-0, v0.9.3-77, v0.9.3-87, v0.9.3-130 und v0.9.3-140. Übernahme und Direktwechsel nutzen dieselbe Offline-Laufzeit und dieselben Pakete, behalten die Originalumgebung für den Rückbau und prüfen Druckverlauf und Summen.
- `tools/setup.py diagnose` für lesende lokale Prüfungen bei unerreichbarem Moonraker oder unlesbarem Wiederherstellungsjournal ergänzt. Der Bericht enthält feste Statuswerte und, falls ermittelbar, den lokalen Commit-Hash.
- Die installierte Basis im Wiederherstellungsjournal festhalten, damit Übernahmen auf v41, Direktwechsel und bestehende verwaltete v39-Installationen ihren jeweiligen Rückweg behalten. Frühere Wiederherstellungswerkzeuge erhalten und den neuen Installer samt Prüfdienst in einem eigenen Versionsverzeichnis ablegen.
- Die 140 Tests für Installer und Wartungswerkzeuge bestanden in WSL. Gerätetests für die neuen Wege stehen aus.

## v0.2.1 (30.12.2026)

### Neu

- Ein optionaler Hintergrunddienst prüft nach dem Start und ungefähr alle fünf Minuten zulässige Moonraker-Ziele. Er bereitet das Angebot im Leerlauf vor. Das Update bestätigst du über die normale Zeile **Moonraker** in Mainsail oder Fluidd.
- Bei der Erstinstallation mit `tools/setup.py install --enable-auto` einschalten. Bei einer verwalteten Installation `tools/setup.py enable-auto` aus dem aktualisierten Werkzeug-Checkout verwenden. `disable-auto` beendet den Dienst und stellt bei einem offenen Angebot den vorherigen Pin wieder her, sofern das sicher möglich ist. `check` zeigt den lokalen Zustand.
- Der Wartungsstarter im Versionsverzeichnis bleibt auf dem Drucker verfügbar, falls der separate Git-Checkout fehlt.

### Geändert

- Der Neustarthelfer wartet auf das Ende des vorherigen Moonraker-Prozesses, bevor er den Dienst startet. Ein verwalteter K1C bot v41 von v39 aus automatisch in Mainsail und Fluidd an. Nach dem Moonraker-Einzelupdate in Mainsail startete der Dienst selbständig neu. Klipper war bereit. Druckverlauf, Python-Laufzeit und lokale Erweiterungen blieben erhalten.

## v0.2.0

### Neu

- Ein gemeinsames Installations-ZIP enthält die Python-3.13-Laufzeit, die Offline-Wheels und die Wartungswerkzeuge. `tools/setup.py check` erkennt den Ausgangszustand. `tools/setup.py install` prüft ihn erneut und richtet eine unterstützte Originalinstallation ein oder verwendet eine unterstützte verwaltete Installation mit ihren Wiederherstellungsdaten weiter.
- Beim unterstützten Originalstand v35 kann das Setup den exakten v39-Basiscommit aus dem offiziellen Moonraker-Repository abrufen, wenn das Git-Objekt lokal fehlt. Vor der weiteren Basisinstallation prüft es das vollständige Profil erneut.
- Der separate Eintrag `k1c_moonraker_check` in Mainsail oder Fluidd folgt stabilen Werkzeugversionen. Über **Moonraker** wird weiterhin der vorbereitete Moonraker-Zielstand installiert.
- Die Wartung unterstützt das exakte Profil für den verwalteten Wechsel von v39 zu v41 und den Rückwechsel zum vorherigen verwalteten Commit und seiner Versionsbindung. Kann die Zielprüfung die Kompatibilität nicht feststellen, bleibt die aktuelle Bindung bestehen. Der automatische Prüfpfad für spätere Ziele ist auf Fast-forward-Commits an der Spitze des offiziellen Zweigs beschränkt. Die Abhängigkeitsdateien müssen unverändert sein, und Änderungen dürfen nur zulässige, nicht ausführbare Dokumentationsdateien betreffen.

### Prüfstand und bekanntes Problem

- Lokale Tests decken das gemeinsame Setup für die unterstützten Ausgangszustände sowie abgelehnte oder unterbrochene Updates ab. Frühere Wartungstests am K1C umfassten den Wechsel von v39 auf v41, Paketprüfungen, den Erhalt des Druckverlaufs und den Rückwechsel. Mainsail und Fluidd zeigten in diesem Test getrennte Einträge für das Werkzeug und Moonraker.
- In einem separaten Gerätetest über das normale Moonraker-Einzelupdate in Mainsail wechselte Git von v39 auf v41. Der automatische Moonraker-Neustart schlug dabei fehl. Ein manueller Start stellte die Erreichbarkeit wieder her, und der verwaltete Rückwechsel stellte v39 wieder her. Lass Moonraker auf v39, bis dieser Fehler korrigiert ist. Die separate Werkzeugaktualisierung bleibt verfügbar.

### Dokumentation

- `ASSISTED-SETUP.md` beschreibt Installation, Wartung und Wiederherstellung auf Englisch und Deutsch. Die Assistenzanleitung für v0.1.0 bleibt in jenem Release verfügbar.

## v0.1.0 (30.12.2026)

- Erste Installationsfassung für einen Creality K1C mit Firmware `1.3.3.46` und ursprünglichem Guilouz-Moonraker-Aufbau. Sie ergänzt eine eigene CPython-`3.13.18`-Umgebung, pip `26.3.1`, geprüfte lokale Python-Pakete und einen Neustartmechanismus für den Moonraker-Dienst.
- Akzeptiert einen unterstützten Originalstand v35 oder v39 und bindet den Moonraker-Update-Eintrag an v39. Das exakte v39-Git-Objekt muss bereits lokal vorhanden sein. Das Moonraker-Einzelupdate kann Quellcode vom konfigurierten Upstream beziehen. Python-Pakete kommen aus der lokalen Wheel-Sammlung.
- Ergänzt Paketprüfung, Status und Rückbau auf ursprünglichen Checkout, Laufzeit, Konfiguration und Dienststarter. Der Rückbau erhält die aktuelle Druckdatenbank. Die Installation auf v39 und der Rückbau bei gestopptem Moonraker wurden am K1C geprüft. Der Einzelwechsel von v35 zu v39 wurde separat getestet.
- Enthält englische und deutsche Anleitungen, Prüfsummen und Lizenzhinweise für Drittkomponenten. Zugehörige Quellen und Build-Änderungen liegen in einem separaten Archiv vor.
