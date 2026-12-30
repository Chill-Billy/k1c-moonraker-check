# Third-party notices and source availability

[Deutsch](README.de.md)

The K1C Moonraker installer uses a CPython 3.13.18 runtime and a wheelhouse
with 34 separately licensed Python distributions. Each component retains its
own license. [The source and checksum index](sources.json) identifies the
exact inputs, wheel and notice hashes, and the changes made for this build.
Obtain the corresponding source from the archive URLs in that index.

## Runtime

This software is based in part on the work of the Independent JPEG Group.
The [IJG JPEG 10 README](runtime/IJG-JPEG/README-LICENSE.txt) contains its complete
redistribution terms. [Runtime notices](runtime/) also cover CPython and its
incorporated software, OpenSSL, zlib, libffi, SQLite, bzip2, XZ Utils and
libsodium. The XZ runtime library liblzma is covered by the BSD Zero Clause
License. The upstream [XZ notice](runtime/XZ-Utils/COPYING) identifies the
licenses of the rest of the upstream source distribution.

CPython was cross-compiled for little-endian MIPS32r2 with the o32 hard-float
NaN2008 ABI. Its build selects the shared libraries listed in the source
index and uses a versioned installation prefix. Build paths in installed
configuration data are replaced with runtime paths or neutral build paths.
Development files and build-time tools are kept outside the installer
payload.

The runtime uses the unmodified upstream pip 26.3.1 wheel for `ensurepip`.
The CPython seed selector was updated to that version on 2026-12-30.
Its [license and dependency notices](runtime/pip-26.3.1/) include the
[vendored component list](runtime/pip-26.3.1/vendor.txt).
[CPython seed change](changes/cpython-3.13.18-pip-seed.patch.txt)

The standalone runtime file `ssl/cert.pem` carries Certifi 2026.10.19.
The pip seed carries its own Certifi 2026.10.23 CA bundle, and the Moonraker
wheelhouse includes Certifi 2026.11.20. Each CA file matches the
corresponding Certifi source archive byte for byte. The CA data is
available under the Mozilla Public License 2.0.
[Standalone CA license](runtime/Certifi-2026.10.19/LICENSE)
· [pip-vendored Certifi license](runtime/pip-26.3.1/src/pip/_vendor/certifi/LICENSE)
· [Wheelhouse Certifi license](wheelhouse/certifi/LICENSE)
· [Mozilla Public License 2.0](https://www.mozilla.org/en-US/MPL/2.0/)

## Python wheels

- **Pillow 13.0.0+k1c.1** carries the upstream MIT-CMU license and copyright
  notices. The build applies the production fix from Pillow PR 10641 and
  adds a local version identifier. It enables JPEG and PNG support through
  the runtime's IJG JPEG and zlib libraries. [License](wheelhouse/pillow/LICENSE)
  · [Source changes](changes/pillow-13.0.0-k1c.1.patch.txt)
  · [Upstream fix](https://github.com/python-pillow/Pillow/pull/10641)
- **pySerial 3.4** is an unmodified upstream wheel. The [full
  BSD-3-Clause notice](wheelhouse/pyserial/LICENSE.txt) comes from that
  release's verified source archive. [pySerial 3.4 on PyPI](https://pypi.org/project/pyserial/3.4/)
- **preprocess-cancellation 0.2.1** is distributed under GPL-3.0-only.
  **ldap3 2.9.1** is distributed under LGPL v3, with copies of both the GNU
  GPL and LGPL provided by its upstream wheel. The source index gives the
  exact source archives for both. [preprocess-cancellation license](wheelhouse/preprocess-cancellation/LICENSE)
  · [preprocess-cancellation source](https://files.pythonhosted.org/packages/4a/56/7e18b0336c1e6c6622411dd0d3a7634b171e4d156a13b1ceaa048682454a/preprocess_cancellation-0.2.1.tar.gz)
  · [ldap3 notices](wheelhouse/ldap3/)
  · [ldap3 source](https://files.pythonhosted.org/packages/43/ac/96bd5464e3edbc61595d0d69989f5d9969ae411866427b2500a8e5b812c0/ldap3-2.9.1.tar.gz)
- **zeroconf 0.151.1** is distributed under LGPL-2.1-or-later. On
  2026-12-30 its build metadata was changed to produce a pure-Python wheel
  from the upstream source. The upstream source archive and the patch
  together identify the changed source. [License](wheelhouse/zeroconf/COPYING)
  · [Source change](changes/zeroconf-0.151.1-pure-wheel.patch.txt)
  · [Upstream source](https://files.pythonhosted.org/packages/48/5a/097d33c95850cd9880aaf9dec51c1854f24e03542af47b82afe0e6cf281d/zeroconf-0.151.1.tar.gz)

To rebuild that zeroconf wheel, apply the patch to the extracted upstream
archive. Use Linux CPython 3.12.3, the host build tools in the source index
and `SOURCE_DATE_EPOCH=1798416000`. From the extracted source directory, run
`python -m pip wheel --no-build-isolation --no-index --no-deps .`.

The [wheelhouse notice directory](wheelhouse/) and
[source index](sources.json) cover every distribution in the wheelhouse.
The [OpenCreator notice](build-recipe/OpenCreator-LICENSE.txt) credits the
upstream MIT-licensed build recipe used as a reference.

## Formatting in review copies

The checked upstream artifacts and the runtime package contain the original
bytes for these two texts. The copies here differ only in layout.

- [pip authors](runtime/pip-26.3.1/AUTHORS.txt) removes one zero-width space
  (U+200B). Original SHA-256
  `f8998e1ed3151771c2fbc899ccf0e18b0817d425dff4983eb0fede4e48db47e4`.
- [XZ Utils LGPL 2.1](runtime/XZ-Utils/COPYING.LGPLv2.1.txt) replaces nine
  form feeds (U+000C) with line feeds (U+000A). Original SHA-256
  `20e50fe7aae3e56378ebf0417d9de904f55a0e61e4df315333e632a4d3555d95`.
