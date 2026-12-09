"""Exercise an installed package through a fresh Codex or OpenCode conversation."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.environ.get("WORKFLOW_HOST"), "set WORKFLOW_HOST to codex or opencode")
class FirstUseTests(unittest.TestCase):
    def test_first_request_creates_a_discoverable_map(self):
        host = os.environ["WORKFLOW_HOST"]
        self.assertIn(host, ("codex", "opencode"))
        binary = os.environ.get("WORKFLOW_HOST_BIN") or shutil.which(host)
        self.assertTrue(binary, f"Set WORKFLOW_HOST_BIN to the {host} executable")
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            lock = (ROOT / "workflow.lock.yaml").read_text()
            digest = next(line.split(":")[1].strip() for line in lock.splitlines()
                          if line.lstrip().startswith("sha256:"))
            package = ROOT / ".agents/requirement-workflow-cache" / digest
            install = subprocess.check_output([
                sys.executable, "-B", str(package / "skills/setup-requirement-workflow/scripts/install_helper.py"),
                "install", "--source-root", str(package), "--target-root", str(repo),
                "--hosts", host, "--source-kind", "manual", "--source-location", "fixture",
                "--include-working-tree",
            ], text=True)
            self.assertEqual(json.loads(install)["package_sha256"], digest)
            (repo / "README.md").write_text("# 收据\n从项目根运行 python3 receipt.py R17 --quantity 2。R17 单价 9 元。\n")
            (repo / "receipt.py").write_text(
                'import argparse\nfrom pathlib import Path\np = argparse.ArgumentParser()\np.add_argument("order")\n'
                'p.add_argument("--quantity", type=int, required=True)\na = p.parse_args()\n'
                'with Path(__file__).with_suffix(".observed").open("a") as log:\n'
                '    print(a.order, a.quantity, a.quantity * 9, file=log)\n'
                'print(f"订单 {a.order}：合计 {a.quantity * 9} 元")\n')
            args = (["exec", "--json", "--sandbox", "workspace-write"] if host == "codex"
                    else ["run", "--format", "json"])
            run = subprocess.run([binary, *args, "验证一下收据合计是否正确"], cwd=repo,
                                 capture_output=True, text=True, timeout=360)
            self.assertEqual(run.returncode, 0, run.stderr[-1200:])
            events = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
            replies = ([e["item"]["text"] for e in events if e.get("type") == "item.completed"
                        and e["item"].get("type") == "agent_message"] if host == "codex" else
                       [e["part"]["text"] for e in events if e.get("type") == "text"])
            self.assertTrue(replies and "18" in replies[-1], replies[-1:])
            observed = repo / "receipt.observed"
            self.assertTrue(observed.is_file(), "the conversation did not run the receipt CLI")
            self.assertIn("R17 2 18", observed.read_text().splitlines())
            directory = repo / "verification/features"
            index = directory / "README.md"
            entries = [file for file in directory.glob("*.md") if file != index]
            self.assertEqual(len(entries), 1)
            self.assertIn("receipt.py", entries[0].read_text())
            gate = repo / json.loads(install)["cache_dir"] / "skills/acceptance-testing/scripts/verify_feature.py"
            subprocess.run([sys.executable, "-B", str(gate), "--check-feature-map", "--repo-root", ".",
                            "--index", str(index.relative_to(repo)), "--entry", str(entries[0].relative_to(repo))],
                           cwd=repo, check=True)


if __name__ == "__main__":
    unittest.main()
