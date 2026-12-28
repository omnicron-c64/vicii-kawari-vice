"""Check release versioning, artifact integrity and publication failure handling."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.parse

TOOLS = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(TOOLS))
from release_version import release_version


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


assemble = load('assemble-release')
publisher = load('publish-release')


class FakeAPI:
    def __init__(self, release=None, fail_upload=False):
        self.release = release
        self.fail_upload = fail_upload
        self.calls = []

    def request(self, path, data=None, method=None, missing_ok=False, upload=False):
        self.calls.append((path, method, upload))
        if path.startswith('/releases/tags/'):
            return self.release
        if path.startswith('/releases?'):
            return [] if self.release is None else [self.release]
        if path == '/releases':
            self.release = dict(data, id=1, assets=[], html_url='https://example.test/release')
        elif upload:
            if self.fail_upload:
                raise RuntimeError('Upload interrupted')
            asset = {'name': urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)['name'][0],
                     'id': len(self.release['assets']) + 1, 'state': 'uploaded',
                     'digest': 'sha256:' + hashlib.sha256(data).hexdigest()}
            self.release['assets'].append(asset)
            return asset
        elif method == 'PATCH':
            self.release.update(data, published_at='2026-12-28T00:00:00Z')
        return self.release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.version = release_version('v1.20-kawari-build8')
        self.commit = 'a' * 40

    def platform_artifacts(self):
        names = {
            'windows-gtk3': ['vicii-kawari-vice-windows-x64-gtk3.zip'],
            'linux-headless': ['vicii-kawari-vice-linux-x86_64-headless.tar.gz',
                               'vicii-kawari-vice-headless_1.20+build8_amd64.deb'],
            'linux-gtk3': ['vicii-kawari-vice-linux-x86_64-gtk3.tar.gz',
                           'vicii-kawari-vice-gtk3_1.20+build8_amd64.deb'],
        }
        for platform, files in names.items():
            digests = {}
            for filename in files:
                (self.root / filename).write_bytes(b'package fixture')
                digests[filename] = hashlib.sha256(b'package fixture').hexdigest()
            report = {'platform': platform, 'tag': self.version['tag'], 'commit': self.commit,
                      'tests': dict.fromkeys(('converter_regression', 'portable_boot', 'debian_install_and_boot'), 'passed'),
                      'assets': digests}
            (self.root / f'{platform}-verification.json').write_text(json.dumps(report))

    def bundle(self):
        for number in range(6):
            (self.root / f'package-{number}').write_bytes(b'package fixture')
        (self.root / 'verification.json').write_text(json.dumps({'tag': self.version['tag'], 'commit': self.commit}))
        sums = ''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n' for p in sorted(self.root.iterdir()))
        (self.root / 'SHA256SUMS.txt').write_text(sums)

    def test_tag_sets_debian_version(self):
        self.assertEqual(self.version['debian'], '1.20+build8')
        self.assertEqual(release_version('v2.0.1-kawari-build19')['debian'], '2.0.1+build19')

    def test_invalid_tags_are_rejected(self):
        for tag in ('main', '../v1.20-kawari-build8', 'v1.20-kawari-build8;echo', 'v1.20-kawari-build08'):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                release_version(tag)

    def test_all_platforms_required(self):
        self.platform_artifacts()
        reports, assets = assemble.validate_reports(self.root, self.version, self.commit)
        self.assertEqual((len(reports), len(assets)), (3, 5))
        (self.root / 'windows-gtk3-verification.json').unlink()
        with self.assertRaises(FileNotFoundError):
            assemble.validate_reports(self.root, self.version, self.commit)

    def test_corrupt_package_blocks_assembly(self):
        self.platform_artifacts()
        (self.root / 'vicii-kawari-vice-windows-x64-gtk3.zip').write_bytes(b'corrupted')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            assemble.validate_reports(self.root, self.version, self.commit)

    def test_wrong_revision_blocks_assembly(self):
        self.platform_artifacts()
        with self.assertRaisesRegex(ValueError, 'revision'):
            assemble.validate_reports(self.root, self.version, 'b' * 40)

    def test_missing_install_check_blocks_assembly(self):
        self.platform_artifacts()
        path = self.root / 'linux-gtk3-verification.json'
        report = json.loads(path.read_text())
        del report['tests']['debian_install_and_boot']
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, 'required checks'):
            assemble.validate_reports(self.root, self.version, self.commit)

    @patch('builtins.print')
    def test_complete_upload_publishes(self, _):
        self.bundle()
        api = FakeAPI()
        result = publisher.publish(api, self.version, self.commit, self.root)
        self.assertFalse(result['draft'])
        self.assertEqual(len(result['assets']), 8)
        self.assertEqual(api.calls[-1][1], 'PATCH')

    def test_failed_upload_stays_draft(self):
        self.bundle()
        api = FakeAPI(fail_upload=True)
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            publisher.publish(api, self.version, self.commit, self.root)
        self.assertTrue(api.release['draft'])
        self.assertFalse(any(method == 'PATCH' for _, method, _ in api.calls))

    @patch('builtins.print')
    def test_published_release_is_unchanged_on_rerun(self, _):
        self.bundle()
        api = FakeAPI({'draft': False, 'html_url': 'https://example.test/existing'})
        publisher.publish(api, self.version, self.commit, self.root)
        self.assertEqual(len(api.calls), 1)

    def test_bad_checksum_prevents_network_requests(self):
        self.bundle()
        (self.root / 'package-0').write_bytes(b'corrupted')
        api = FakeAPI()
        with self.assertRaisesRegex(ValueError, 'checksums'):
            publisher.publish(api, self.version, self.commit, self.root)
        self.assertFalse(api.calls)

    def test_wrong_source_prevents_network_requests(self):
        self.bundle()
        api = FakeAPI()
        with self.assertRaisesRegex(ValueError, 'source revision'):
            publisher.publish(api, self.version, 'b' * 40, self.root)
        self.assertFalse(api.calls)


if __name__ == '__main__':
    unittest.main()
