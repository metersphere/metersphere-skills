import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / 'skills' / 'scripts'
CASE = {'projectId': 'p1', 'templateId': 't1', 'moduleId': 'm1',
        'name': '用例', 'caseEditType': 'TEXT'}


class FunctionalCreateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.scripts = self.tmp / 'scripts'
        self.scripts.mkdir()
        for filename in ('ms.sh', 'ms.py', 'ms_batch.py', 'ms_generate.py'):
            shutil.copy2(SCRIPTS / filename, self.scripts / filename)
        self.log = self.tmp / 'requests'
        curl = self.tmp / 'curl'
        curl.write_text("""#!/usr/bin/env python3
import json, os, sys
body = json.load(sys.stdin)
with open(os.environ['REQUESTS_LOG'], 'a', encoding='utf-8') as log:
    print(json.dumps([sys.argv[1:], body]), file=log)
print(json.dumps({'code': 123 if body['name'] == '出错' else 100200}))
print('200', end='')
""", encoding='utf-8')
        curl.chmod(0o755)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith('METERSPHERE_')}
        self.env.update(PATH=f"{self.tmp}:{self.env['PATH']}", REQUESTS_LOG=str(self.log),
                        METERSPHERE_BASE_URL='http://test.invalid',
                        METERSPHERE_ACCESS_KEY='access-key-12345', METERSPHERE_SECRET_KEY='secret-key-12345')

    def cli(self, *args, command=None, data=None):
        return subprocess.run([*(command or [str(self.scripts / 'ms.sh')]), 'functional-case', *args],
                              input=data, text=True, capture_output=True, env=self.env)

    def test_generate_clean_json_with_optional_version(self):
        req = self.tmp / '需求'
        req.write_text('用户可以导出报表', encoding='utf-8')
        for version in ('', 'v9'):
            with self.subTest(version=version):
                self.env['METERSPHERE_DEFAULT_VERSION_ID'] = version
                result = self.cli('generate', 'p1', 'm1', 't1', str(req))
                self.assertEqual(result.returncode, 0, result.stderr)
                drafts = json.loads(result.stdout)
                self.assertEqual(len(drafts), 3)
                self.assertTrue(all(case['description'] for case in drafts))
                self.assertTrue(all(case.get('versionId', '') == version for case in drafts))
        self.assertFalse(self.log.exists())

    def test_single_signed_multipart_and_overrides(self):
        self.env.update(METERSPHERE_FUNCTIONAL_CASE_CREATE_PATH='/custom/case',
                        METERSPHERE_HEADERS_JSON='{"X-Tenant": "test"}',
                        METERSPHERE_DEFAULT_VERSION_ID='v7')
        for command in ([str(self.scripts / 'ms.sh')], [sys.executable, str(self.scripts / 'ms.py')]):
            with self.subTest(command=command):
                result = self.cli('create', json.dumps(dict(CASE, remark='旧草稿')), command=command)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {'code': 100200})
                args, sent = json.loads(self.log.read_text().splitlines()[-1])
                self.assertEqual(args[-1], 'http://test.invalid/custom/case')
                self.assertIn('request=@-;type=application/json', args)
                self.assertIn('X-Tenant: test', args)
                self.assertIn('accessKey: access-key-12345', args)
                self.assertTrue(any(h.startswith('signature: ') and len(h) > 20 for h in args))
                self.assertNotIn('Content-Type: application/json', args)
                self.assertEqual(sent['versionId'], 'v7')
                self.assertEqual(sent['description'], '旧草稿')

    def test_batch_validates_every_row_before_sending(self):
        invalid = dict(CASE, templateId='')
        result = self.cli('batch-create', '-', data=json.dumps([CASE, invalid]))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('templateId', result.stderr)
        self.assertFalse(self.log.exists())

    def test_batch_retains_server_error_and_fails(self):
        result = self.cli('batch-create', '-', data=json.dumps([CASE, dict(CASE, name='出错')]))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), [{'code': 100200}, {'code': 123}])
        self.assertNotIn('versionId', json.loads(self.log.read_text().splitlines()[0])[1])
