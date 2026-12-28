"""Create independently installable headless and GTK3 Debian packages."""
from pathlib import Path
import shutil
import subprocess
import sys
from release_version import release_version

portable, ui, output = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
assert ui in ('headless', 'gtk3')
name = 'vicii-kawari-vice-' + ui
version = release_version()['debian']
stage = portable.parent / ('deb-' + ui)
library = stage / 'usr/lib' / name
data = stage / 'usr/share' / name
doc = stage / 'usr/share/doc' / name
commands = stage / 'usr/bin'
control = stage / 'DEBIAN'
for directory in (library, data, doc, commands, control):
    directory.mkdir(parents=True, exist_ok=True)
shutil.copytree(portable / 'bin', library, dirs_exist_ok=True)
shutil.copytree(portable / 'data', data, dirs_exist_ok=True)
for filename in ('COPYING', 'README-kawari.md', 'BUILD-COMMIT.txt'):
    shutil.copy2(portable / filename, doc / ('copyright' if filename == 'COPYING' else filename))
suffix = '-kawari-headless' if ui == 'headless' else '-kawari'
for tool in ('x64sc', 'c1541', 'petcat', 'cartconv'):
    wrapper = commands / (tool + suffix)
    options = f' -directory "/usr/share/{name}"' if tool == 'x64sc' else ''
    wrapper.write_text(f'#!/bin/sh\nexec /usr/lib/{name}/{tool} "$@"{options}\n')
    wrapper.chmod(0o755)
if ui == 'gtk3':
    desktop = stage / 'usr/share/applications/vicii-kawari-vice.desktop'
    desktop.parent.mkdir(parents=True, exist_ok=True)
    desktop.write_text('[Desktop Entry]\nType=Application\nName=Kawari VICE\n'
                       'Comment=Commodore 64 emulator with VIC-II Kawari extensions\n'
                       'Exec=x64sc-kawari %f\nIcon=vicii-kawari-vice\nTerminal=false\n'
                       'Categories=Game;Emulator;\n')
    icon = stage / 'usr/share/icons/hicolor/scalable/apps/vicii-kawari-vice.svg'
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(data / 'common/C64_1024.svg', icon)
# Let Debian compute ABI-appropriate library dependencies from every ELF binary.
debian = stage / 'debian'
debian.mkdir(exist_ok=True)
(debian / 'control').write_text(f'Source: {name}\nSection: otherosfs\nPriority: optional\n'
                               'Maintainer: omnicron-c64 <351252017+omnicron-c64@users.noreply.github.com>\n\n'
                               f'Package: {name}\nArchitecture: amd64\nDescription: Kawari VICE\n')
deps = subprocess.check_output(['dpkg-shlibdeps', '-O', *['-e'+str(p) for p in library.iterdir()]],
                               cwd=stage, text=True).strip().split('shlibs:Depends=', 1)[1]
if ui == 'gtk3':
    # SVG loaders are loaded at runtime, so ELF dependency scanning misses them.
    deps += ', librsvg2-common'
shutil.rmtree(debian)
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file()) // 1024
(control / 'control').write_text(
    f'Package: {name}\nVersion: {version}\nArchitecture: amd64\nSection: otherosfs\nPriority: optional\n'
    'Maintainer: omnicron-c64 <351252017+omnicron-c64@users.noreply.github.com>\n'
    f'Depends: {deps}\nInstalled-Size: {size}\n'
    'Homepage: https://github.com/omnicron-c64/vicii-kawari-vice\n'
    f'Description: VIC-II Kawari Commodore 64 emulator ({ui})\n'
    ' Unofficial VICE build with Kawari 1.20 extensions, palette rendering,\n'
    ' flash/EEPROM emulation, and development tools.\n')
subprocess.run(['dpkg-deb', '--root-owner-group', '--build', str(stage),
                str(output / f'{name}_{version}_amd64.deb')], check=True)
