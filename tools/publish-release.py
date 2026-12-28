"""Publish a complete, validated tag release using the workflow token."""
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.parse
import urllib.request
from release_version import release_version


class GitHub:
    def __init__(self):
        self.repository = os.environ['GITHUB_REPOSITORY']
        self.token = os.environ['GH_TOKEN']

    def request(self, path, data=None, method=None, missing_ok=False, upload=False):
        base = 'https://uploads.github.com' if upload else 'https://api.github.com'
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        request = urllib.request.Request(base + '/repos/' + self.repository + path,
            data=data, method=method, headers={'Authorization': 'Bearer ' + self.token,
            'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28',
            'Content-Type': 'application/octet-stream' if upload else 'application/json',
            'User-Agent': 'kawari-release-workflow'})
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                content = response.read()
                return json.loads(content) if content else None
        except urllib.error.HTTPError as error:
            if error.code == 404 and missing_ok:
                return None
            raise RuntimeError(f'GitHub request failed: HTTP {error.code}') from None


def publish(api, version, commit, directory):
    report = json.loads((directory / 'verification.json').read_text())
    if (report['tag'], report['commit']) != (version['tag'], commit):
        raise ValueError('Release source revision or tag mismatch')
    if version['build'] == 0:
        raise ValueError('Preview build 0 cannot be published')
    files = sorted(path for path in directory.iterdir() if path.is_file())
    if len(files) != 8:
        raise ValueError('A complete release must contain eight assets')
    sums = (directory / 'SHA256SUMS.txt').read_text().splitlines()
    expected = {path.name for path in files} - {'SHA256SUMS.txt'}
    checked = set()
    for line in sums:
        digest, name = line.split('  ', 1)
        if name not in expected or hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError('Invalid release checksums')
        checked.add(name)
    if checked != expected:
        raise ValueError('Missing release checksums')
    release = api.request('/releases/tags/' + urllib.parse.quote(version['tag'], safe=''), missing_ok=True)
    if release is None:
        release = next((item for item in api.request('/releases?per_page=100')
                        if item['tag_name'] == version['tag']), None)
    if release and not release['draft']:
        print('Already published; leaving the existing release unchanged: ' + release['html_url'])
        return release
    notes = (f'Automated {version["tag"]} build from `{commit}`.\n\n'
        '- Windows x64 GTK3 ZIP, including GTK runtime, ROM/data files and tools.\n'
        '- Linux x86-64 GTK3 and headless portable archives and AMD64 Debian packages.\n'
        '- Debian GUI command: `x64sc-kawari`; headless: `x64sc-kawari-headless`.\n'
        '- All platform builds passed the scanline converter regression and boot tests. '
        'Both Debian packages passed installation and boot tests; Linux GUI tests use Xvfb.\n'
        '- Corresponding source, SHA-256 checksums and verification results are included.\n\n'
        'Unofficial VICE/Kawari builds. VICE is GPL-2.0-or-later; see COPYING.\n')
    if release is None:
        release = api.request('/releases', data={'tag_name': version['tag'], 'target_commitish': commit,
            'name': version['title'], 'body': notes, 'draft': True, 'prerelease': False})
    elif release['target_commitish'] != commit:
        raise ValueError('Existing draft targets a different source revision')
    release_id = release['id']
    existing = {asset['name']: asset for asset in release.get('assets', [])}
    for path in files:
        digest = 'sha256:' + hashlib.sha256(path.read_bytes()).hexdigest()
        asset = existing.get(path.name)
        if asset and asset.get('state') == 'uploaded' and asset.get('digest') == digest:
            continue
        if asset:
            api.request(f'/releases/assets/{asset["id"]}', method='DELETE')
        uploaded = api.request(f'/releases/{release_id}/assets?name=' + urllib.parse.quote(path.name),
            data=path.read_bytes(), upload=True)
        if uploaded.get('state') != 'uploaded' or uploaded.get('digest') != digest:
            raise ValueError('Release asset upload verification failed')
    release = api.request(f'/releases/{release_id}')
    if {asset['name'] for asset in release['assets']} != {path.name for path in files}:
        raise ValueError('Release has missing or unexpected assets')
    # Only expose the release after every upload has succeeded.
    release = api.request(f'/releases/{release_id}', data={'draft': False, 'make_latest': 'true'}, method='PATCH')
    if release['draft'] or not release.get('published_at'):
        raise ValueError('GitHub did not publish the release')
    print(release['html_url'])
    return release


if __name__ == '__main__':
    version = release_version()
    if os.environ.get('GITHUB_REF') != 'refs/tags/' + version['tag'] or os.environ.get('GITHUB_EVENT_NAME') != 'push':
        raise SystemExit('Publication is only allowed for a pushed release tag')
    publish(GitHub(), version, os.environ['GITHUB_SHA'], Path(sys.argv[1]).resolve())
