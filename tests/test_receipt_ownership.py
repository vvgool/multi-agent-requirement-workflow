import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_verify_feature import ROOT, _run_cli, _valid_regular_task


class ReceiptOwnershipTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "consumer"
        self.item = self.root / "ongoing" / "sample"
        self.item.mkdir(parents=True)
        self.config = self.root / "workflow.yaml"
        self.config.write_text("workspace:\n  features_dir: next\n")
        shutil.copyfile(ROOT / "workflow.lock.yaml", self.root / "workflow.lock.yaml")
        evidence = self.root / "example.txt"
        evidence.write_text("observed\n")
        checklist = {"files": {evidence.name: hashlib.sha256(evidence.read_bytes()).hexdigest()}, "env": []}
        pending = _valid_regular_task(state="pending_approval", approval="待确认", tasks="- [ ] T1 完成")
        (self.item / "task.md").write_text(pending)
        guide = self.root / "AGENTS.md"
        guide.write_text("[旧事项](ongoing/sample/task.md)\n")
        ro_task = _valid_regular_task(state="verified", approval="已批", tasks="- [x] T1 完成",
                                      include_confirm_section=False, table_rows="| AC-01 | 通过 | exit=0 |")
        (self.item / "task.md").write_text(ro_task)
        scope_sha = json.loads(_run_cli("--feature-dir", str(self.item), "--phase", "verified").stdout)["scope_sha256"]
        guide.unlink()
        task = _valid_regular_task(state="verified", approval=f"已批 <!-- scope-v1={scope_sha} -->", tasks="- [x] T1 完成",
                                   include_confirm_section=False, table_rows="| AC-01 | 通过 | exit=0 |\n| 反例 | 通过 | 空行未导出 |")
        (self.item / "task.md").write_text(task + "\n## 交付清单\n\n```json\n" + json.dumps(checklist) + "\n```\n")
        self.receipt = self.item / "delivery-receipt.json"

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), "-c", "user.name=test",
                                        "-c", "user.email=test@example.invalid", *args], text=True).strip()

    def issue(self):
        result = _run_cli("--feature-dir", str(self.item), "--phase", "verified", "--receipt")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(self.receipt.read_bytes())

    def check(self, expected, item=None):
        result = _run_cli("--check-ownership", "--feature-dir", str(item or self.item))
        self.assertEqual(result.returncode, expected, result.stderr)
        self.assertEqual(json.loads(result.stderr if expected else result.stdout)["ok"], expected == 0)

    def test_guide_hash_and_missing_old_record(self):
        r_missing = _run_cli("--check-ownership", "--feature-dir", str(self.item))
        self.assertEqual(r_missing.returncode, 2)
        self.assertEqual(json.loads(r_missing.stderr)["error"], "missing_delivery_receipt")
        self.receipt.symlink_to(self.root / "nonexistent-target.json")
        r_sym = _run_cli("--check-ownership", "--feature-dir", str(self.item))
        self.assertEqual(r_sym.returncode, 2)
        self.assertIn("symlink_rejected", json.loads(r_sym.stderr)["error"])
        self.receipt.unlink()

        guide = self.root / "AGENTS.md"
        guide.write_text("[旧事项](ongoing/sample/task.md)\n")
        record = self.issue()
        self.assertEqual(record["sha256"]["AGENTS.md"], hashlib.sha256(guide.read_bytes()).hexdigest())
        self.check(0)
        original = self.receipt.read_bytes()
        guide.write_text("# 无旧目录归属\n")
        self.check(2)
        self.assertEqual(self.receipt.read_bytes(), original)
        guide.write_text("[旧事项](ongoing/sample/task.md)\n")
        record.pop("ownership")
        record["schema_version"] = 1
        self.receipt.write_text(json.dumps(record))
        self.check(2)

    def test_history_bound_to_visible_config_and_safe_across_unrelated_commits(self):
        self.git("init", "-q")
        self.config.write_text("workspace:\n  features_dir: ongoing\n")
        self.git("add", ".")
        self.git("commit", "-qm", "old directory")
        old = self.git("rev-parse", "HEAD")
        self.config.write_text("workspace:\n  features_dir: next\n")
        self.git("commit", "-qam", "changed directory")
        record = self.issue()
        self.assertEqual(record["ownership"]["revision"], old)
        self.git("add", ".")
        self.git("commit", "-qm", "deliver unchanged input")
        self.check(0)
        shallow = self.root.parent / "shallow"
        subprocess.run(["git", "clone", "--quiet", "--depth", "1", self.root.resolve().as_uri(), shallow], check=True)
        self.check(2, shallow / "ongoing/sample")
        # The same printed revision resolves to different config bytes under a replacement.
        tree = self.git("rev-parse", "HEAD^{tree}")
        replacement = self.git("commit-tree", tree, "-m", "changed old directory")
        self.git("replace", old, replacement)
        self.check(2)
