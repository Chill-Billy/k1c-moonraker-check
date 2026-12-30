# Drittlizenzen und verfügbare Quelltexte

[English](README.md)

Der K1C-Moonraker-Installer verwendet eine CPython-3.13.18-Laufzeit und ein
Wheelhouse mit 34 separat lizenzierten Python-Distributionen. Für jede
Komponente gilt ihre eigene Lizenz. Das [Quellen- und Prüfsummenregister](sources.json)
nennt die genauen Eingangsdateien, die Hashes der Wheels und Lizenztexte
sowie die Änderungen für diesen Build. Die dort verlinkten Archive
enthalten die zugehörigen Quelltexte.

## Laufzeit

This software is based in part on the work of the Independent JPEG Group.
Die [README von IJG JPEG 10](runtime/IJG-JPEG/README-LICENSE.txt) enthält die
vollständigen Weitergabebedingungen. Die [Laufzeit-Lizenzhinweise](runtime/)
decken auch CPython und darin enthaltene Software, OpenSSL, zlib, libffi,
SQLite, bzip2, XZ Utils und libsodium ab. Für die XZ-Laufzeitbibliothek
liblzma gilt die BSD Zero Clause License. Der
[XZ-Lizenzhinweis](runtime/XZ-Utils/COPYING) nennt die Lizenzen des übrigen
Upstream-Quellarchivs.

CPython wurde für Little-Endian-MIPS32r2 mit der o32-Hard-Float-ABI und
NaN2008 cross-kompiliert. Der Build verwendet die im Quellenregister
genannten Shared Libraries und ein versioniertes Installationspräfix.
Build-Pfade in installierten Konfigurationsdaten werden durch Laufzeitpfade
oder neutrale Build-Pfade ersetzt. Entwicklungsdateien und Build-Werkzeuge
bleiben außerhalb des Installer-Pakets.

Die Laufzeit verwendet das unveränderte Upstream-Wheel von pip 26.3.1
für `ensurepip`. Die Versionsauswahl von CPython wurde am 30.12.2026
entsprechend angepasst. Die [Lizenz- und Abhängigkeitshinweise](runtime/pip-26.3.1/)
enthalten die [Liste der eingebetteten Komponenten](runtime/pip-26.3.1/vendor.txt).
[Änderung der pip-Auswahl](changes/cpython-3.13.18-pip-seed.patch.txt)

Die eigenständige Laufzeitdatei `ssl/cert.pem` enthält Certifi 2026.10.19.
Das pip-Wheel bringt seinen eigenen CA-Satz aus Certifi 2026.10.23 mit,
und das Moonraker-Wheelhouse enthält Certifi 2026.11.20. Jeder CA-Satz
stimmt bytegenau mit dem jeweiligen Certifi-Quellarchiv überein. Für
die CA-Daten gilt die Mozilla Public License 2.0.
[Lizenz des eigenständigen CA-Satzes](runtime/Certifi-2026.10.19/LICENSE)
· [Certifi-Lizenz im pip-Wheel](runtime/pip-26.3.1/src/pip/_vendor/certifi/LICENSE)
· [Certifi-Lizenz des Wheelhouse](wheelhouse/certifi/LICENSE)
· [Mozilla Public License 2.0](https://www.mozilla.org/en-US/MPL/2.0/)

## Python-Wheels

- **Pillow 13.0.0+k1c.1** behält die MIT-CMU-Lizenz und die
  Copyright-Hinweise des Upstreams. Der Build übernimmt die Korrektur aus
  Pillow PR 10641 und markiert sie mit einer lokalen Versionskennung.
  JPEG- und PNG-Unterstützung verwenden IJG JPEG und zlib aus der Laufzeit.
  [Lizenz](wheelhouse/pillow/LICENSE)
  · [Quelländerungen](changes/pillow-13.0.0-k1c.1.patch.txt)
  · [Upstream-Korrektur](https://github.com/python-pillow/Pillow/pull/10641)
- **pySerial 3.4** ist das unveränderte Upstream-Wheel. Der
  [vollständige BSD-3-Clause-Text](wheelhouse/pyserial/LICENSE.txt) stammt aus
  dem verifizierten Quellarchiv dieser Fassung. [pySerial 3.4 auf PyPI](https://pypi.org/project/pyserial/3.4/)
- Für **preprocess-cancellation 0.2.1** gilt GPL-3.0-only. Für
  **ldap3 2.9.1** gilt LGPL v3. Das ldap3-Wheel enthält sowohl den GNU-GPL-
  als auch den LGPL-Text. Die jeweiligen Quellarchive stehen im Quellenregister.
  [Lizenz von preprocess-cancellation](wheelhouse/preprocess-cancellation/LICENSE)
  · [Quelle von preprocess-cancellation](https://files.pythonhosted.org/packages/4a/56/7e18b0336c1e6c6622411dd0d3a7634b171e4d156a13b1ceaa048682454a/preprocess_cancellation-0.2.1.tar.gz)
  · [Lizenzhinweise für ldap3](wheelhouse/ldap3/)
  · [Quelle von ldap3](https://files.pythonhosted.org/packages/43/ac/96bd5464e3edbc61595d0d69989f5d9969ae411866427b2500a8e5b812c0/ldap3-2.9.1.tar.gz)
- Für **zeroconf 0.151.1** gilt LGPL-2.1-or-later. Am 30.12.2026
  wurde die Build-Konfiguration geändert, um aus der Upstream-Quelle ein
  reines Python-Wheel zu bauen. Das Upstream-Quellarchiv und der Patch
  bilden die geänderte Quelle ab. [Lizenz](wheelhouse/zeroconf/COPYING)
  · [Quelländerung](changes/zeroconf-0.151.1-pure-wheel.patch.txt)
  · [Upstream-Quelle](https://files.pythonhosted.org/packages/48/5a/097d33c95850cd9880aaf9dec51c1854f24e03542af47b82afe0e6cf281d/zeroconf-0.151.1.tar.gz)

Für einen erneuten Zeroconf-Build den Patch auf das entpackte
Upstream-Archiv anwenden. Linux-CPython 3.12.3, die Build-Werkzeuge aus
dem Quellenregister und `SOURCE_DATE_EPOCH=1798416000` verwenden. Im
entpackten Quellordner `python -m pip wheel --no-build-isolation --no-index --no-deps .`
ausführen.

Das [Verzeichnis der Wheel-Lizenzen](wheelhouse/) und das
[Quellenregister](sources.json) decken alle Distributionen im Wheelhouse ab.
Der [OpenCreator-Lizenzhinweis](build-recipe/OpenCreator-LICENSE.txt) nennt
das als Referenz verwendete MIT-lizenzierte Upstream-Buildrezept.

## Formatierung der Prüffassungen

Die geprüften Upstream-Artefakte und das Laufzeitpaket enthalten die
Originaldateien. Die Kopien hier unterscheiden sich nur in der Formatierung.

- In der [pip-Autorenliste](runtime/pip-26.3.1/AUTHORS.txt) wurde ein
  Leerzeichen ohne Breite (U+200B) entfernt. SHA-256 des Originals
  `f8998e1ed3151771c2fbc899ccf0e18b0817d425dff4983eb0fede4e48db47e4`.
- Im [LGPL-2.1-Text von XZ Utils](runtime/XZ-Utils/COPYING.LGPLv2.1.txt)
  wurden neun Seitenvorschübe (U+000C) durch Zeilenumbrüche (U+000A)
  ersetzt. SHA-256 des Originals
  `20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95`.
