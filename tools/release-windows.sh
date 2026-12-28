#!/usr/bin/env bash
set -euo pipefail
export CONFIG_SHELL=/bin/bash
root="$(cd "$(dirname "$0")/.." && pwd)"
export PATH=/ucrt64/bin:/usr/bin:$PATH
python "$root/tools/release_version.py"
work="$(cygpath -u "${RUNNER_TEMP:-$TEMP}")/kawari-windows-release"
source="$work/source"
build="$work/build"
mkdir -p "$source" "$build" "$root/release-output"
git -C "$root" archive HEAD | tar -x -C "$source"
dos2unix "$source/doc/vice.texi"
find "$source" -type f -name '*.sh' -exec chmod +x {} +
trap 'if [ -f "$build/config.log" ]; then cp "$build/config.log" "$root/release-output/windows-config.log"; fi' EXIT
cd "$build"
bash "$source/configure" --host=x86_64-w64-mingw32 --build=x86_64-pc-msys \
  --enable-gtk3ui --disable-arch --disable-dependency-tracking \
  --disable-pdf-docs --disable-html-docs --without-alsa --without-pulse --without-oss
bash "$root/tools/prepare-release-monitor.sh" "$source" "$build"
make -j4 -C src x64sc-program c1541-program SHELL=/bin/bash ACLOCAL=true AUTOCONF=true AUTOHEADER=true AUTOMAKE=true
make -j4 -C src/tools SHELL=/bin/bash ACLOCAL=true AUTOCONF=true AUTOHEADER=true AUTOMAKE=true
bash "$source/tests/kawari-raster-palette/run-render-test.sh" "$build"
python "$root/tools/package-windows.py" --source "$(cygpath -m "$source")" \
  --build "$(cygpath -m "$build")" --ucrt "$(cygpath -m /ucrt64)" \
  --output "$(cygpath -m "$root/release-output")"
