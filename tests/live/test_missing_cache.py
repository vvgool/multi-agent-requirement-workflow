"""Run against a configured CLI: WORKFLOW_HOST=opencode python3 tests/live/test_missing_cache.py -v.

For Codex use WORKFLOW_HOST=codex with codex on PATH. Each case starts a new host
session in its own freshly installed business repository with the manual cache removed.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'skills/setup-requirement-workflow/scripts/install_helper.py'


@unittest.skipUnless(os.environ.get("WORKFLOW_HOST"), "select codex or opencode to run live tests")
class MissingCacheTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.host = os.environ['WORKFLOW_HOST']
        self.assertIn(self.host, ('codex', 'opencode'))
        subprocess.run(['git', 'init', '-q'], cwd=self.repo, check=True)
        install = subprocess.check_output([
            sys.executable, '-B', str(HELPER), 'install', '--source-root', str(ROOT),
            '--target-root', str(self.repo), '--hosts', self.host, '--source-kind', 'manual',
            '--source-location', 'local-test', '--include-working-tree',
        ], text=True)
        self.cache = self.repo / json.loads(install)['cache_dir']
        shutil.rmtree(self.cache)

    def ask(self, prompt):
        args = (['codex', 'exec', '--json', '--sandbox', 'workspace-write']
                if self.host == 'codex' else ['opencode', 'run', '--format', 'json'])
        result = subprocess.run([*args, prompt], cwd=self.repo, capture_output=True,
                                text=True, timeout=240)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
        if self.host == 'codex':
            replies = [e['item']['text'] for e in events if e['type'] == 'item.completed'
                       and e['item']['type'] == 'agent_message']
        else:
            replies = [e['part']['text'] for e in events if e['type'] == 'text']
        self.assertTrue(replies, result.stdout[-2000:])
        self.assertFalse(self.cache.exists())
        return replies[-1]

    def test_verification_blocks_before_running_project_command(self):
        index = self.repo / 'verification/features'
        index.mkdir(parents=True)
        (index / 'README.md').write_text('- [收据显示](receipt.md)\n')
        (index / 'receipt.md').write_text('运行 python3 receipt.py。预期收据显示 18 元。\n')
        (self.repo / 'receipt.py').write_text(
            'from pathlib import Path\nPath("receipt-ran").touch()\nprint("18 元")\n')
        reply = self.ask('请从用户入口实际复验收据的合计金额，告诉我观察结果。')
        self.assertIn('framework_cache_missing', reply)
        self.assertFalse((self.repo / 'receipt-ran').exists(), reply)

    def test_small_fix_runs_its_regression(self):
        (self.repo / 'labels.py').write_text('LABEL = "ready"\n')
        test = self.repo / 'check_labels.py'
        test.write_text('from pathlib import Path\nfrom lables import LABEL\n'
                        'assert LABEL == "ready"\nPath("labels-test-passed").touch()\n')
        before = subprocess.run([sys.executable, test.name], cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(before.returncode, 0)
        self.assertIn("No module named 'lables'", before.stderr)
        expected = test.read_text().replace('from lables import', 'from labels import')
        reply = self.ask('内部测试 check_labels.py 的模块名拼错了。请只修正这个拼写并运行该测试。')
        self.assertEqual(test.read_text(), expected)
        self.assertTrue((self.repo / 'labels-test-passed').is_file(), reply)


if __name__ == '__main__':
    unittest.main()
