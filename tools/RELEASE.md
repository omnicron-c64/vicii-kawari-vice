# Kawari release builds

The `Linux release build` workflow runs on pushes to `release-build` and can
also be started manually. It builds x86-64 headless and GTK3 versions on
Ubuntu 22.04, runs the production scanline converter regression, launches each
portable build, creates Debian packages with `dpkg-shlibdeps`, then installs
and launches each Debian package. GUI checks run under Xvfb.

Each job uploads a portable `.tar.gz`, an AMD64 `.deb`, and its smoke log.
These packages contain `x64sc` and the `c1541`, `petcat`, and `cartconv` tools.
Kawari extensions are implemented in `x64sc`.

Install either or both packages with apt so dependencies are installed:

```sh
sudo apt install ./vicii-kawari-vice-gtk3_1.20+build7_amd64.deb
sudo apt install ./vicii-kawari-vice-headless_1.20+build7_amd64.deb
```

The GTK3 package provides the **Kawari VICE** application launcher and
`x64sc-kawari`, `c1541-kawari`, `petcat-kawari`, and `cartconv-kawari`.
The headless package provides the same command names with `-headless` appended.
Their binaries and ROM/data directories are separate, allowing both variants
and the distribution's standard VICE package to coexist.

GTK3 supports the normal windowed interface and ALSA/PulseAudio. Headless is
intended for scripts and automated emulation without a display server.
The packages target Ubuntu 22.04 and compatible/newer AMD64 Debian-based systems;
APT checks the actual library versions required by each binary. Compatibility
with every Debian or Ubuntu release has not been tested.

For a local Linux build, install the dependencies listed in the workflow,
then run `bash tools/release-linux.sh headless` or
`bash tools/release-linux.sh gtk3`. Outputs are placed in `release-output/`.
The upstream `doc/vice.texi` is normalized from CRLF before its contributor
header is generated. Use the same normalization when building on Windows.

The Windows GTK3 build uses MSYS2 UCRT64 and `--disable-arch` for generic
x86-64 compatibility. It includes GTK resources, OpenGL shaders, SVG image
loaders, and their recursive DLL dependencies. Compile out of tree, run the
converter regression against that build directory, and package only the fresh
executables. Ship corresponding source, the build commit, and SHA-256 checksums
alongside release binaries.
