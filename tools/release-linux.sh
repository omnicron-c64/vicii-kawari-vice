#!/usr/bin/env bash
set -euo pipefail
export CONFIG_SHELL=/bin/bash
root="$(cd "$(dirname "$0")/.." && pwd)"
ui="${1:-headless}"
case "$ui" in
  headless) options=(--enable-headlessui --without-alsa --without-pulse --without-oss);;
  gtk3) options=(--enable-gtk3ui);;
  *) echo 'Choose headless or gtk3' >&2; exit 1;;
esac
build="${RUNNER_TEMP:-${TMPDIR:-/tmp}}/kawari-linux-release-$ui"
mkdir -p "$build" "$root/release-output"
trap 'if [ -f "$build/smoke.log" ]; then cat "$build/smoke.log"; cp "$build/smoke.log" "$root/release-output/linux-$ui-smoke.log"; fi' EXIT
cd "$build"
# The upstream Texinfo file contains CRLF; its contributor parser requires LF.
dos2unix "$root/doc/vice.texi"
find "$root" -type f -name '*.sh' -exec chmod +x {} +
bash "$root/configure" "${options[@]}" --disable-arch \
  --disable-dependency-tracking --disable-pdf-docs --disable-html-docs
bash "$root/tools/prepare-release-monitor.sh" "$root" "$build"
make -j2 -C src x64sc-program c1541-program SHELL=/bin/bash ACLOCAL=true AUTOCONF=true AUTOHEADER=true AUTOMAKE=true
make -j2 -C src/tools SHELL=/bin/bash ACLOCAL=true AUTOCONF=true AUTOHEADER=true AUTOMAKE=true
bash "$root/tests/kawari-raster-palette/run-render-test.sh" "$build"
package="$build/vicii-kawari-vice-linux-x86_64-$ui"
mkdir -p "$package/bin" "$package/data"
cp src/x64sc src/c1541 src/tools/petcat/petcat src/tools/cartconv/cartconv "$package/bin/"
strip "$package"/bin/*
for directory in C64 DRIVES PRINTER GLSL common; do
  cp -a "$root/data/$directory" "$package/data/"
done
if [ "$ui" = gtk3 ]; then
  glib-compile-resources --sourcedir="$root" --target="$package/data/common/vice.gresource" "$root/data/common/vice.gresource.xml"
fi
cp "$root/COPYING" "$package/"
cp "$root/README.md" "$package/README-kawari.md"
git -C "$root" rev-parse HEAD > "$package/BUILD-COMMIT.txt"
cat > "$package/x64sc" <<'WRAPPER'
#!/bin/sh
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$root/bin/x64sc" "$@" -directory "$root/data"
WRAPPER
chmod +x "$package/x64sc"
for tool in c1541 petcat cartconv; do ln -sf "bin/$tool" "$package/$tool"; done
printf 'quit\n' > "$build/smoke.mon"
if [ "$ui" = gtk3 ]; then
  xvfb-run -a "$package/x64sc" -default -warp -sounddev dummy -moncommands "$build/smoke.mon" -initbreak ready -limitcycles 12000000 > "$build/smoke.log" 2>&1
else
  "$package/x64sc" -default -warp -sounddev dummy -moncommands "$build/smoke.mon" -initbreak ready -limitcycles 12000000 > "$build/smoke.log" 2>&1
fi
tar -C "$build" -czf "$root/release-output/vicii-kawari-vice-linux-x86_64-$ui.tar.gz" "$(basename "$package")"
cp "$build/smoke.log" "$root/release-output/linux-$ui-smoke.log"
python3 "$root/tools/package-debian.py" "$package" "$ui" "$root/release-output"
python3 "$root/tools/release_manifest.py" "$root/release-output" "$ui"
