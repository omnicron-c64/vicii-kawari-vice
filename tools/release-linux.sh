#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
build="${RUNNER_TEMP:-${TMPDIR:-/tmp}}/kawari-linux-release"
mkdir -p "$build" "$root/release-output"
cd "$build"
bash "$root/configure" --enable-headlessui --disable-arch \
  --disable-dependency-tracking --disable-pdf-docs --disable-html-docs \
  --without-alsa --without-pulse --without-oss
make -j2 -C src x64sc-program c1541-program ACLOCAL=true AUTOCONF=true AUTOHEADER=true AUTOMAKE=true
make -j2 -C src/tools ACLOCAL=true AUTOCONF=true AUTOHEADER=true AUTOMAKE=true
bash "$root/tests/kawari-raster-palette/run-render-test.sh" "$build"
package="$build/vicii-kawari-vice-linux-x86_64-headless"
mkdir -p "$package/bin" "$package/data"
cp src/x64sc src/c1541 src/tools/petcat/petcat src/tools/cartconv/cartconv "$package/bin/"
strip "$package"/bin/*
for directory in C64 DRIVES PRINTER common; do
  cp -a "$root/data/$directory" "$package/data/"
done
cp "$root/COPYING" "$package/"
cp "$root/README.md" "$package/README-kawari.md"
git -C "$root" rev-parse HEAD > "$package/BUILD-COMMIT.txt"
cat > "$package/x64sc" <<'WRAPPER'
#!/bin/sh
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$root/bin/x64sc" -directory "$root/data" "$@"
WRAPPER
chmod +x "$package/x64sc"
for tool in c1541 petcat cartconv; do ln -sf "bin/$tool" "$package/$tool"; done
"$package/x64sc" -default -console -sounddev dummy -limitcycles 1000000 > "$build/smoke.log" 2>&1
tar -C "$build" -czf "$root/release-output/vicii-kawari-vice-linux-x86_64-headless.tar.gz" "$(basename "$package")"
cp "$build/smoke.log" "$root/release-output/linux-smoke.log"
