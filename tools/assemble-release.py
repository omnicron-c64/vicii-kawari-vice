"""Validate all platform artifacts, then bundle source, reports and checksums."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from release_version import release_version


def validate_reports(directory, version, commit):
    expected = {
        'windows-gtk3': {'vicii-kawari-vice-windows-x64-gtk3.zip'},
        'linux-headless': {'vicii-kawari-vice-linux-x86_64-headless.tar.gz',
                           f'vicii-kawari-vice-headless_{version["debian"]}_amd64.deb'},
        'linux-gtk3': {'vicii-kawari-vice-linux-x86_64-gtk3.tar.gz',
                       f'vicii-kawari-vice-gtk3_{version["debian"]}_amd64.deb'},
    }
    reports, assets = [], []
    for platform, names in expected.items():
        report = json.loads((directory / f'{platform}-verification.json').read_text())
        if (report['platform'], report['tag'], report['commit']) != (platform, version['tag'], commit):
            raise ValueError(f'{platform}: source revision or tag mismatch')
        required = {'converter_regression', 'portable_boot'}
        if platform.startswith('linux-'):
            required.add('debian_install_and_boot')
        if any(report['tests'].get(test) != 'passed' for test in required):
            raise ValueError(f'{platform}: required checks have not passed')
        if set(report['assets']) != names:
            raise ValueError(f'{platform}: unexpected or missing packages')
        for name, digest in report['assets'].items():
            path = directory / name
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f'{name}: checksum mismatch')
            assets.append(path)
        reports.append(report)
    return reports, assets


def main():
    root = Path(__file__).resolve().parents[1]
    artifacts, output = map(lambda p: Path(p).resolve(), sys.argv[1:3])
    version = release_version()
    commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    reports, assets = validate_reports(artifacts, version, commit)
    output.mkdir(parents=True, exist_ok=True)
    for path in assets:
        shutil.copy2(path, output / path.name)
    subprocess.run(['git', '-C', str(root), 'archive', '--format=tar.gz',
                    f'--prefix=vicii-kawari-vice-{version["tag"]}/',
                    '-o', str(output / version['source']), 'HEAD'], check=True)
    server = os.environ.get('GITHUB_SERVER_URL', 'https://github.com')
    repository = os.environ.get('GITHUB_REPOSITORY', 'omnicron-c64/vicii-kawari-vice')
    run = os.environ.get('GITHUB_RUN_ID', '')
    verification = {'tag': version['tag'], 'commit': commit, 'platforms': reports,
                    'workflow': f'{server}/{repository}/actions/runs/{run}'}
    (output / 'verification.json').write_text(json.dumps(verification, indent=2) + '\n')
    files = sorted(output.iterdir())
    if len(files) != 7:
        raise ValueError('Expected five binary packages, source, and verification.json')
    (output / 'SHA256SUMS.txt').write_text(''.join(
        hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + path.name + '\n' for path in files))
    print(json.dumps(verification, indent=2))


if __name__ == '__main__':
    main()
