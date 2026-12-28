"""Shared release tag and Debian version handling."""
import os
import re


def release_version(tag=None):
    tag = tag or os.environ.get('KAWARI_RELEASE_TAG', 'v1.20-kawari-build0')
    match = re.fullmatch(r'v([0-9]+(?:\.[0-9]+)+)-kawari-build(0|[1-9][0-9]*)', tag)
    if not match:
        raise ValueError('Expected a tag such as v1.20-kawari-build8')
    version, build = match.groups()
    return {'tag': tag, 'version': version, 'build': int(build),
            'debian': f'{version}+build{build}',
            'title': f'Kawari VICE {version} - unofficial build {build} (Windows + Linux GUI/headless)',
            'source': f'vicii-kawari-vice-{tag}-source.tar.gz'}


if __name__ == '__main__':
    import json
    print(json.dumps(release_version()))
