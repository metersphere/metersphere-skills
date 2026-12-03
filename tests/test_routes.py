"""Exercise the installed v3 lookup through the normal shell entry point."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / 'skills'


class RouteLookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.installed = Path(cls.temp.name)
        for name in ('scripts/ms.sh', 'scripts/ms_routes.py', 'references/api-routes.tsv'):
            dest = cls.installed / name
            dest.parent.mkdir(exist_ok=True)
            shutil.copy2(SKILL / name, dest)
        # Offline discovery must work even if the live connection configuration is unusable.
        (cls.installed / '.env').write_text('exit 42\n')

    def routes(self, *args):
        return subprocess.run([str(self.installed / 'scripts/ms.sh'), 'routes', *args],
                              cwd=self.installed.parent, capture_output=True, text=True)

    def test_overview_and_bounded_keyword_search(self):
        overview = self.routes()
        self.assertEqual(overview.returncode, 0, overview.stderr)
        self.assertIn('bug-management', overview.stdout)
        self.assertNotIn('/bug/page', overview.stdout)
        result = self.routes('缺陷', '--module', 'bug-management', '分页', '--limit', '1')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 2)
        self.assertIn('POST /bug/page\t', result.stdout)

    def test_detail_distinguishes_body_and_multipart(self):
        for path, expected in (('/bug/page', '@RequestBody BugPageRequest'),
                               ('/functional/case/add', '@RequestPart("request")')):
            result = self.routes('POST', path, '--limit', '1', '--detail')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('POST ' + path + '\t', result.stdout)
            self.assertIn(expected, result.stdout)
        self.assertNotIn('POST /bug/page', self.routes('GET', '/bug/page').stdout)

    def test_no_match_and_invalid_filters(self):
        result = self.routes('route-that-does-not-exist')
        self.assertEqual(result.returncode, 0)
        self.assertIn('匹配 0 条', result.stdout)
        self.assertNotEqual(self.routes('--module', 'unknown').returncode, 0)
        self.assertNotEqual(self.routes('--limit', '0').returncode, 0)
