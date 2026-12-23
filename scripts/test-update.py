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


if __name__ == '__main__':
    unittest.main()
