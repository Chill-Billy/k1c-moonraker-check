# Assisted installation · Assistierte Installation

[English guide](README.md) · [Deutsche Anleitung](README.de.md)

## English

Give this file and [README.md](README.md) to your assistant. You can use the request below.

> Help me check whether my K1C matches this installer's supported profile. Follow the repository instructions. Ask me before transferring files to the printer or changing anything on it.

1. Use the installer and matching local bundle described in the README. Check the asset names and run `verify-bundle` wherever the installer files are already available. If the installer is already on the printer and an authorized root SSH connection is available, run `check`. Otherwise, ask before copying files or opening a new connection. Use the user's existing connection method. Let the user handle authentication in that method.
2. Report the profile check, installed and offered Moonraker versions, bundle size, any reported errors and the planned effect on the service. Confirm the printer is idle, both heater targets are zero, the queue is empty and no other update is running. Stop for inspection if the profile or bundle fails verification.
3. Before `install`, explain that Moonraker will restart and request explicit authorization. Once authorized and checks pass, run the exact install command from the README and confirm `status`, Mainsail connectivity and Klipper readiness. Keep the recovery files.
4. If the user also wants the Moonraker update, confirm the target is v0.11.0-39 and get separate approval for that single update in Mainsail. After any reconnect, verify the installed version, Klipper readiness and expected print history. If the outcome is uncertain, read `status` before taking another action.
5. If recovery is needed, report the observed state first. Ask for explicit approval before `rollback`. Use the README procedure, keep the recovery files and stop for inspection if the installer reports an unexpected state.

Keep work on the authorized printer and explain outcomes in plain language. Use the existing SSH session or have the user open it. Leave passwords, private keys, SSH or browser credential stores, API tokens and print data outside the assistant workflow. This guide grants no authorization to publish or send material externally.

## Deutsch

Gib diese Datei und [README.de.md](README.de.md) an deinen Assistenten weiter. Du kannst die folgende Anfrage verwenden.

> Hilf mir zu prüfen, ob mein K1C zum unterstützten Profil dieses Installers passt. Halte dich an die Anleitung im Repository. Frag mich, bevor du Dateien auf den Drucker überträgst oder etwas am Drucker änderst.

1. Den Installer und die passenden lokalen Offline-Dateien aus der Anleitung verwenden. Die Dateinamen prüfen und `verify-bundle` dort ausführen, wo die Installer-Dateien bereits vorhanden sind. Wenn der Installer schon auf dem Drucker liegt und eine autorisierte Root-SSH-Verbindung verfügbar ist, `check` ausführen. Andernfalls vor dem Kopieren der Dateien oder Öffnen einer neuen Verbindung nachfragen. Die vorhandene Verbindungsmethode des Nutzers verwenden, damit der Nutzer sich dort selbst anmelden kann.
2. Das Ergebnis der Profilprüfung, installierte und angebotene Moonraker-Versionen, die Paketgröße, gemeldete Fehler und die geplante Änderung am Dienst nennen. Bestätigen, dass der Drucker im Leerlauf ist, beide Heizsollwerte null sind, die Warteschlange leer ist und kein anderes Update läuft. Wenn die Profil- oder Dateiprüfung scheitert, zur Klärung anhalten.
3. Vor `install` auf den Neustart von Moonraker hinweisen und eine ausdrückliche Freigabe einholen. Nach Freigabe und erfolgreichen Prüfungen den exakten Installationsbefehl aus der Anleitung verwenden. Danach `status`, die Verbindung zu Mainsail und Klippers Bereitschaft prüfen. Die Wiederherstellungsdateien behalten.
4. Falls der Nutzer auch Moonraker aktualisieren möchte, das Ziel v0.11.0-39 bestätigen und für dieses Einzelupdate in Mainsail eine gesonderte Freigabe einholen. Nach der Wiederverbindung die installierte Version, Klippers Bereitschaft und den erwarteten Druckverlauf prüfen. Wenn das Ergebnis unklar ist, vor weiteren Schritten `status` lesen.
5. Falls eine Wiederherstellung nötig ist, zuerst den beobachteten Zustand nennen. Vor `rollback` eine ausdrückliche Freigabe einholen. Den Ablauf aus der Anleitung verwenden, die Wiederherstellungsdateien behalten und bei einem unerwarteten Zustand zur Klärung anhalten.

Nur am autorisierten Drucker arbeiten und die Ergebnisse verständlich erläutern. Eine vorhandene SSH-Sitzung verwenden oder sie vom Nutzer öffnen lassen. Passwörter, private Schlüssel, SSH- und Browser-Zugangsspeicher, API-Token und Druckdaten bleiben außerhalb der assistierten Arbeit. Diese Anleitung erteilt keine Freigabe für Veröffentlichungen oder externe Übertragungen.
