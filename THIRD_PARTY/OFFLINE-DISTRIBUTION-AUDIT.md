# Offline Windows binary preflight — 28 December 2026

**Status: build/test permitted; public full offline binary distribution not cleared by this audit.**
This is a technical evidence inventory, not a legal opinion. The previous source-only public
online installer is unchanged. Original Arus code is GPL-3.0-or-later (owner-approved); that
does not relicense upstream components or grant rights to distribute their binaries.

## Exact candidate inventory

The candidate uses the 72 versions installed in the prior Windows QA dependency run, including
pip 26.3. The 280,015,238-byte aggregate wheel set was retrieved from official PyPI for
CPython 3.12 win-amd64, SHA-256 checked, and inspected as ZIPs. No packages were reproduced
from untrusted mirrors. See `ci/windows-offline/wheel-lock.json` for filenames, exact URLs,
hashes, raw license labels, actual license/notice paths and available source archives.
A license label is not proof that every statically/dynamically bundled binary is cleared.

* Python 3.12.10 embeddable archive: official PSF distribution,
  SHA-256 4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3.
  Preserve the supplied license and upstream third-party notices.
* FoehnCraft 2.3.0: MIT, official archive SHA-256
  c7965ee7cb7600e5abe35386cf440a107f43ff93b3a4efa9902d05def4b8fbf7.
  Original binary preserved; MIT notice included.
* Gmsh 5.0.0 wheel SHA-256 f1883d840c1bccfd23b15076d039f20d1ddc04789ff142e12120f6e29d1b0ff8.
  The actual wheel LICENSE says GPL v2 or later with a special linking exception; wheel metadata
  says AGPLv3+ and the wheel includes an AGPL notice for discreteCADModeler. Preserve the
  upstream GPL, AGPL and other notices individually, not the metadata label alone. Official
  version-matched source archive: https://gmsh.info/src/gmsh-5.0.0-source.tgz
  SHA-256 53c52947240ef56edd82ca568f82345a0b4b7814e6090bb473233dab32b56851.
  Archive inspected, includes source, CMake build definitions and contributors. Need to
  establish complete corresponding source and build/config for any additional linked modules.
* OCP wheel `cadquery_ocp-7.8.1.1.post1-cp312-cp312-win_amd64.whl` SHA-256
  06982855db94fa0056b922276f0ca94154e5d1eb16f6cba854d704885844924a has only
  an Apache license file, but 70 native modules/DLLs, including OCCT, FreeImage, TIFF,
  OpenEXR, FreeType, JPEG, libraw, MSVC redistributables. OCCT proper is LGPL-2.1 with
  its exception. The OCP upstream copyright-holder correspondence identifies missing
  notices; [issue #234](https://github.com/CadQuery/OCP/issues/234) reports corrections
  in 8.0.1.2, not the old pinned wheel. This is a release blocker, not something
  cured merely by licensing original Arus under GPL. OCP tag 7.8.1.1
  d3fe8a125c5911a5d1cecd17007218f390d6fbae and OCCT V7_8_1
  bd2a789f15235755ce4d1a3b07379a2e062fdc2e exist; exact wheel post1 build recipe,
  dependency versions, full notices and corresponding source still need verification.
  New OCP 8.0.1.2.0 has corrected license metadata but requires VTK 9.6.2 and
  is outside CadQuery 2.7.0's declared OCP range. Even CadQuery 2.8.0 requires OCP <8.
  Do not force a new kernel, change geometry algorithms, or silently bypass packaging constraints.
* CasADi 3.8.2 wheel (LGPLv3+) includes 82 license/notice files and numerous native
  external solver libraries under separate LGPL/EPL/BSD/etc terms. Official PyPI
  source archive d49d3a0cb27fe4787cee7e1e14b22de5fb5afd70189d829f194baf8cc2a344c7;
  tag 3.8.2 a5852c23b2100296cee23b81227fcaa3bef43f04. Full corresponding external
  component sources, patches and build configurations still need exact matching.
* NLopt 2.11.0: wrapper metadata MIT but license refers to the underlying routines,
  some with copyleft requirements. Source tag v2.11.0
  88c424d4f458412787df96fcc95218acbca224fd. Verify underlying build and notices.
* VTK, NumPy, h5py, pywin32, cryptography, Pillow and other wheels include native
  dependencies; the wheel license and README are not the complete dependency audit.
  Preserve the actual notice files and verify exact bundled-library redistribution terms.
  certifi MPL-2.0 original source is available as a version-matched PyPI sdist.
  PyPI blank labels for ezdxf/trame-common/wslink were checked against actual MIT/
  Apache/BSD license files. Their notices are retained.

## Gate

The offline QA workflow compiles and tests the exact candidate inside a Windows
runner with no public artifact/release upload. No offline setup binary or wheel
bundle is published until corresponding sources, build recipes, full notices
(including OCP/OCCT and transitive binary components) have been verified and
provided as required. The work does not change the previously released online
installer or compromise solver/geometry behavior. When ready, publish a
distinct public release with exact installer digest, source and license materials.
