# Kawari release builds

The **Release builds** workflow builds and publishes all platforms when a tag
matching `v<version>-kawari-build<number>` is pushed. Create the tag on a tested
commit of `release-build`, which contains the workflow and release tooling:

```sh
git switch release-build
git pull --ff-only
git tag v1.20-kawari-build8
git push origin v1.20-kawari-build8
```

Use the next unused build number. The version is read from the tag: for
example, `v1.20-kawari-build8` produces Debian version `1.20+build8`. Build 7
and other existing published releases are left unchanged. Re-running a
completed tag workflow does not overwrite a published release. If an upload
fails, the release stays a draft; a rerun resumes uploading before publishing.

The workflow uses its built-in `GITHUB_TOKEN` with `contents: write` only in
the publication job. No personal access token is required. All build and
validation jobs must succeed before publication. A draft is created, every
asset is uploaded and verified, then the release is published and marked latest.

Every release contains eight assets:

- Windows x64 GTK3 ZIP with GTK runtime, SVG loaders and their recursive DLL
  dependencies, resources, OpenGL shaders, ROM/data files and tools.
- Linux x86-64 GTK3 and headless portable `.tar.gz` archives.
- Separate AMD64 Debian packages for Linux GTK3 and headless.
- Corresponding source archive, `verification.json`, and `SHA256SUMS.txt`.

All packages contain `x64sc` and the `c1541`, `petcat`, and `cartconv` tools.
Kawari extensions are implemented in `x64sc`.

Pushes to `release-build` run the same build, test and bundle jobs without
publishing. The artifact named `release-bundle` contains all eight files for
review. These branch builds use preview version `1.20+build0`. Manual workflow
runs can select a package version but never publish. Build 0 cannot be published.

## Validation and platform details

Windows builds on `windows-2022` using MSYS2 UCRT64. The workflow performs an
out-of-tree build with generic x86-64 compilation (`--disable-arch`), links the
production converter regression, then boots the stripped packaged executable
in both RGB and YUV modes without MSYS2 on PATH. Only then is the ZIP produced.

Linux builds on Ubuntu 22.04, runs the same converter regression, boots each
portable build to BASIC, creates packages with `dpkg-shlibdeps`, installs them
through APT, then boots the installed commands. GTK3 tests run under Xvfb.
The packages target Ubuntu 22.04 and compatible/newer AMD64 Debian-based
systems; APT checks their generated ABI dependencies. Compatibility with every
Debian or Ubuntu release has not been tested.

The bundle job checks that all three platform reports identify the same tag
and source commit, contain every required package and passed check, and match
the downloaded files' SHA-256 hashes. It archives the tagged source and generates
the combined verification report and checksums. Automated release tests also
check missing/corrupt packages, mismatched revisions, failed uploads and reruns.

## Linux installation

Install either or both Debian packages through APT:

```sh
sudo apt install ./vicii-kawari-vice-gtk3_1.20+build8_amd64.deb
sudo apt install ./vicii-kawari-vice-headless_1.20+build8_amd64.deb
```

GTK3 provides the **Kawari VICE** application launcher, ALSA/PulseAudio support,
and `x64sc-kawari`, `c1541-kawari`, `petcat-kawari`, and `cartconv-kawari`.
Headless provides the same commands with `-headless` appended. Binaries and
data live in separate directories, so both variants can coexist with standard
VICE. For a portable archive, extract it and run `./x64sc`.

## Local builds

Install the dependencies listed in `.github/workflows/release.yml`. Set
`KAWARI_RELEASE_TAG` to the desired tag before running the scripts:

```sh
export KAWARI_RELEASE_TAG=v1.20-kawari-build8
bash tools/release-linux.sh headless
bash tools/release-linux.sh gtk3
# From an MSYS2 UCRT64 shell on Windows:
bash tools/release-windows.sh
```

Outputs are written to `release-output/`. Windows exports the committed source
with `git archive`, so commit local edits before building. The scripts normalize
upstream's CRLF Texinfo file before generating the contributor header, and
generate the monitor lexer and parser together in the build tree so checkout
timestamps cannot mix incompatible token headers. Linux's installed-package
check is performed by the workflow after local packaging.
