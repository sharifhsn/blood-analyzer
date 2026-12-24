"""Offline tests for the release detector and three-way source updates."""
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

update = runpy.run_path(str(Path(__file__).with_name('update-blood.py')))


class Update(unittest.TestCase):
    def test_official_archive_set(self):
        assets = []
        for target in update['TARGETS']:
            name = f'blood-0.0.20-{target}.tar.gz'
            assets.append(dict(name=name, digest='sha256:' + '1' * 64,
                               browser_download_url=f'https://github.com/anomalyco/blood/releases/download/v0.0.20/{name}'))
        release = dict(tag_name='v0.0.20', assets=assets, draft=False, prerelease=False)
        plan = update['plan_release'](release, 'a' * 40)
        self.assertEqual(plan['version'], '0.0.20')
        for bad in [dict(release, draft=True), dict(release, prerelease=True),
                    dict(release, assets=assets[:-1]), dict(release, tag_name='v0.0.20-beta')]:
            with self.assertRaises(ValueError):
                update['plan_release'](bad, 'a' * 40)
        assets[0]['digest'] = None
        with self.assertRaises(ValueError):
            update['plan_release'](release, 'a' * 40)

    def test_preserve_additions_and_take_upstream_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            merge = update['merged_source']
            tmp = Path(directory)
            self.assertEqual(merge(None, b'new', None, tmp), b'new')
            self.assertEqual(merge(b'a', b'a', b'b', tmp), b'b')
            self.assertEqual(merge(b'a\nb\nc\n', b'A\nb\nc\n', b'a\nb\nC\n', tmp), b'A\nb\nC\n')
            with self.assertRaises(subprocess.CalledProcessError):
                merge(b'old', b'ours', b'theirs', tmp)
            with self.assertRaises(ValueError):
                merge(b'old', b'ours', None, tmp)

    def test_features_raise_the_minor_number(self):
        number, notes = update['release_number'], update['release_changelog']
        plain = '# Changelog\n\n## 0.1.3\n\nOld.\n'
        waiting = '# Changelog\n\n## Unreleased\n\n- New.\n\n## 0.1.3\n\nOld.\n'
        self.assertEqual(number('0.1.3', plain), '0.1.4')
        self.assertEqual(number('0.1.3', waiting), '0.2.0')
        self.assertEqual(notes(waiting, '0.2.0', '0.0.22', False), waiting.replace('Unreleased', '0.2.0'))
        both = notes(waiting, '0.2.0', '0.0.23', True)
        self.assertIn('## 0.2.0\n\nUpdated the native server and standard library to Blood 0.0.23.\n\n- New.', both)
        self.assertNotIn('Unreleased', both)
        self.assertTrue(notes(plain, '0.1.4', '0.0.23', True).startswith(
            '# Changelog\n\n## 0.1.4\n\nUpdated the native server and standard library to Blood 0.0.23.\n\n## 0.1.3'))

    def test_feature_release_keeps_the_packaged_blood(self):
        plan = update['feature_plan']
        manifest = dict(version='0.0.22', archives={t: '1' * 64 for t in update['TARGETS']})
        waiting = '# Changelog\n\n## Unreleased\n\n- New.\n'
        self.assertEqual(plan(dict(bloodVersion='0.0.22'), manifest, 'a' * 40, waiting)['version'], '0.0.22')
        for package, changelog in [(dict(bloodVersion='0.0.21'), waiting), (dict(bloodVersion='0.0.22'), '# Changelog\n')]:
            with self.assertRaises(ValueError):
                plan(package, manifest, 'a' * 40, changelog)

    def test_highlighting_link_follows_the_release(self):
        link = 'https://raw.githubusercontent.com/sharifhsn/blood-analyzer/v{}/zed/languages/blood/highlights.scm'
        self.assertEqual(update['highlight_link'](link.format('0.1.2'), '0.2.0'), link.format('0.2.0'))
        with self.assertRaises(ValueError):
            update['highlight_link']('no link', '0.2.0')


if __name__ == '__main__':
    unittest.main()
