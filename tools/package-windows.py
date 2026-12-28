"""Bundle and boot-test a self-contained MSYS2 UCRT64 GTK3 build."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile
from release_manifest import write_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'build', 'ucrt', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    package = args.build / 'vicii-kawari-vice-windows-x64-gtk3'
    binaries = package / 'bin'
    binaries.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    for name, relative in {'x64sc': 'x64sc', 'c1541': 'c1541',
                           'petcat': 'tools/petcat/petcat', 'cartconv': 'tools/cartconv/cartconv'}.items():
        target = binaries / (name + '.exe')
        shutil.copy2(args.build / 'src' / (relative + '.exe'), target)
        subprocess.run([str(args.ucrt / 'bin/strip.exe'), str(target)], check=True)
    for relative in ('lib/gdk-pixbuf-2.0', 'share/glib-2.0/schemas',
                     'share/icons/Adwaita', 'share/icons/hicolor'):
        shutil.copytree(args.ucrt / relative, package / relative, dirs_exist_ok=True)
    for helper in (args.ucrt / 'bin').glob('gspawn-win64-helper*.exe'):
        shutil.copy2(helper, binaries / helper.name)
    pending = list(package.rglob('*.exe')) + list(package.rglob('*.dll'))
    seen = set()
    while pending:
        imports = subprocess.check_output([str(args.ucrt / 'bin/objdump.exe'), '-p', str(pending.pop())], text=True)
        for name in re.findall(r'DLL Name:\s*(\S+)', imports):
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            source = args.ucrt / 'bin' / name
            if source.exists():
                target = binaries / name
                shutil.copy2(source, target)
                pending.append(target)
    if not list(package.glob('lib/gdk-pixbuf-2.0/*/loaders/*svg*.dll')):
        raise RuntimeError('The GTK SVG loader is missing')
    for name in ('C64', 'DRIVES', 'PRINTER', 'GLSL', 'common'):
        shutil.copytree(args.source / 'data' / name, package / name, dirs_exist_ok=True)
    subprocess.run([str(args.ucrt / 'bin/glib-compile-resources.exe'),
                    '--sourcedir=' + str(args.source), '--target=' + str(package / 'common/vice.gresource'),
                    str(args.source / 'data/common/vice.gresource.xml')], check=True)
    for name in ('COPYING', 'README', 'NEWS'):
        shutil.copy2(args.source / name, package / name)
    shutil.copy2(args.source / 'README.md', package / 'README-kawari.md')
    root = Path(__file__).resolve().parents[1]
    commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    (package / 'BUILD-COMMIT.txt').write_text(commit + '\n')
    (package / 'Start Kawari VICE.cmd').write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\n"%~dp0bin\\x64sc.exe" %*\r\n')
    # Test the stripped distribution, without MSYS2 or its DLLs on PATH.
    env = dict(os.environ)
    windows = Path(env.get('SystemRoot', 'C:/Windows'))
    env['PATH'] = str(windows / 'System32') + os.pathsep + str(windows)
    for name in ('GDK_PIXBUF_MODULE_FILE', 'GDK_PIXBUF_MODULEDIR', 'GTK_PATH', 'GI_TYPELIB_PATH'):
        env.pop(name, None)
    monitor = args.build / 'smoke.mon'
    monitor.write_text('quit\n')
    for color in ('rgb', 'yuv'):
        log = output / f'windows-{color}-smoke.log'
        with log.open('w') as stream:
            result = subprocess.run([str(binaries / 'x64sc.exe'), '-default', '-warp', '-sounddev', 'dummy',
                '-VICIIkawaricolor', color, '-moncommands', str(monitor), '-initbreak', 'ready',
                '-limitcycles', '12000000'], cwd=args.build, env=env,
                stdout=stream, stderr=subprocess.STDOUT, timeout=60)
        if result.returncode:
            raise RuntimeError(log.read_text(errors='replace'))
    archive = output / (package.name + '.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as target:
        for path in package.rglob('*'):
            if path.is_file():
                target.write(path, Path(package.name) / path.relative_to(package))
    write_manifest(output, 'windows-gtk3', [archive])


if __name__ == '__main__':
    main()
