"""Record the hashes and source revision of tested build outputs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from release_version import release_version


def write_manifest(output, platform, assets):
    root = Path(__file__).resolve().parents[1]
    commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    report = {'platform': platform, 'commit': commit, 'tag': release_version()['tag'],
              'tests': {'converter_regression': 'passed', 'portable_boot': 'passed'},
              'assets': {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in assets}}
    (output / f'{platform}-verification.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    output = Path(sys.argv[1]).resolve()
    ui = sys.argv[2]
    if sys.argv[3:] == ['--installed']:
        path = output / f'linux-{ui}-verification.json'
        report = json.loads(path.read_text())
        report['tests']['debian_install_and_boot'] = 'passed'
        path.write_text(json.dumps(report, indent=2) + '\n')
    else:
        write_manifest(output, 'linux-' + ui,
                       [output / f'vicii-kawari-vice-linux-x86_64-{ui}.tar.gz',
                        output / f'vicii-kawari-vice-{ui}_{release_version()["debian"]}_amd64.deb'])
