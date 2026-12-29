"""Contract-First TDD tests for skills/acceptance-testing/scripts/verify_feature.py (AC-05, AC-06)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "skills/acceptance-testing/scripts/verify_feature.py"
LEGACY_FEATURE_DIR = ROOT / "agent-features/工作流最优收敛演进"
V3_SPEC_PATH = ROOT / "agent-features/工作流v3全局最优重构/spec.md"


def _load_verify_module():
    assert SCRIPT_PATH.is_file(), f"script_not_found: {SCRIPT_PATH}"
    spec = importlib.util.spec_from_file_location("verify_feature", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_cli(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    if not SCRIPT_PATH.is_file():
        return subprocess.CompletedProcess(
            args=[sys.executable, "-B", str(SCRIPT_PATH), *args],
            returncode=127,
            stdout="",
            stderr=json.dumps({"ok": False, "error": "script_missing"}),
        )
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT_PATH), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=cwd,
    )


def _valid_regular_task(
    *,
    state: str = "pending_approval",
    approval: str = "待确认",
    colon: str = "：",
    include_confirm_section: bool = True,
    tasks: str = "- [ ] T-01 [P] [AC-01]：实现导出逻辑\n- [ ] T2 [依赖 T1] [AC-01]：独立验收",
    table_rows: str = "| AC-01 空表导出 | 未执行 | 待运行 `python3 -m unittest` |",
    blocker: str = "无 <!-- 注释不应干扰无阻塞判定 -->",
    ac_line: str = "- **目标与验收标准（AC）**：AC-01 空表导出返回仅表头且退出码为 0",
) -> str:
    confirm_block = (
        "\n## 本次请确认\n- **[Q1 | 影响 AC-01] 分隔符**：推荐逗号\n"
        if include_confirm_section
        else ""
    )
    return (
        "# 常规导出优化\n\n"
        f"> **阶段状态**{colon}`{state}` <!-- 状态注释 -->\n"
        f"> **批准记录**{colon}{approval}\n\n"
        "**当前结论**：常规单文件事项测试。\n"
        f"{confirm_block}\n"
        "## 目标、AC 与文档\n"
        f"{ac_line}\n\n"
        "## 任务进度\n"
        f"{tasks}\n\n"
        "## 验证摘要与阻塞\n\n"
        "| 检查范围 | 状态 | 证据 |\n"
        "| --- | --- | --- |\n"
        f"{table_rows}\n| Feature Map | 不适用（内部检查器回归） | 结构测试 |\n\n"
        f"- **当前阻塞**{colon}{blocker}\n"
    )


def _valid_complex_spec(
    *,
    unit_rows: str = (
        "| **T1..T2**（可与 T3 并行） | `src/a.py` | `AC-01`：核心实现 | `python3 -m unittest` |\n"
        "| **T3**（依赖 T1, T2） | `src/b.py` | `AC-02`：边界处理 | `python3 -m unittest` |\n"
        "| **T4** (依赖 T3) | `verification.md` | `AC-01..02`：独立验收 | `python3 -m unittest` |"
    ),
    extra_body: str = "",
) -> str:
    return (
        "# 复杂事项规格：统一规格与架构契约（Spec）\n\n"
        "**核心结论**：状态统一由 `task.md` 维护（如 `阶段状态`、`批准记录`、`[x]`、`{{...}}` 仅在反引号内讨论）。\n\n"
        "---\n\n"
        "## 1. 目标、边界与验收标准\n\n"
        "| AC | 触发条件 | 预期结果 |\n"
        "| --- | --- | --- |\n"
        "| AC-01 | 正常请求 | 返回 200 |\n"
        "| AC-02 | 非法参数 | 返回 400 |\n\n"
        f"{extra_body}\n"
        "## 2. 架构取舍、接口契约与单元切分\n\n"
        "### 2.1 架构取舍\n\n"
        "| 编号 | 决策点 | 选定方案 | 放弃方案 | 关联 AC |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| D-01（影响 T1） | 存储 | 内存结构 | 外部依赖 | AC-01 |\n\n"
        "### 2.3 AC → 验证映射与实施单元切分\n\n"
        "| 单元与依赖 | 允许写入文件 | 关联 AC | 验证命令 |\n"
        "| --- | --- | --- | --- |\n"
        f"{unit_rows}\n"
    )


def _valid_verification_md(*, status: str = "通过", extra: str = "") -> str:
    return (
        "# 复杂事项：验证报告\n\n"
        f"> **验收结论状态**：`{status}` <!-- 通过 | 有条件通过 | 未完成 | 阻塞 -->\n"
        "> **写入人**：testing-agent\n\n"
        "**结论与证据摘要**：独立上下文实测通过（反例注入 `- [ ]` 或 `阶段状态` 均在反引号中记录）。\n\n"
        "## AC 与反例检查\n\n"
        "| 验收项 | 角色 | 命令 | 状态 | 证据 |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| AC-01 | 独立验收 | `python3 -m unittest` | 通过 | `exit=0` |\n"
        f"{extra}\n"
    )


class VerifyFeatureGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.base = root / "agent-features"
        self.base.mkdir()
        (root / "workflow.yaml").write_text("schema_version: 1\nworkspace:\n  features_dir: agent-features\n")
        shutil.copyfile(ROOT / "workflow.lock.yaml", root / "workflow.lock.yaml")

    def test_template_keeps_business_and_map_rows_in_one_table(self):
        mod = _load_verify_module()
        template = (ROOT / "templates/task.md").read_text().split("## 验证摘要与阻塞", 1)[1]
        tables = mod._tables(mod.strip_code_and_comments(template))
        self.assertEqual(len(tables), 1)
        self.assertEqual(len(tables[0][1]), 3)
        self.assertTrue(mod._pce(tables[0][1][-1][0]))

    def test_verified_receipt_compares_approved_result_and_requires_counterexample(self):
        root, feature = self.base.parent, self.base / "receipt"
        feature.mkdir()
        task, receipt = feature / "task.md", feature / "delivery-receipt.json"
        index = root / "verification/features/README.md"
        index.parent.mkdir(parents=True)
        index.write_text("[收据](receipt.md)\n")
        index.with_name("receipt.md").write_text("# 收据\n运行 `python3 receipt.py 2`\n")
        script = root / "receipt.py"
        script.write_text("import sys\nn=int(sys.argv[1])\nif n<=0: print('invalid'); sys.exit(2)\nprint(n*9, '元')\n")
        manifest = {"files": {"receipt.py": hashlib.sha256(script.read_bytes()).hexdigest()}, "env": []}
        goal = "- AC-01 单价 9 元，数量 2，收据应显示 18 元。"
        def visible(body):
            return body.replace("不适用（内部检查器回归） | 结构测试", "通过 | `verification/features/README.md` `verification/features/receipt.md`")
        task.write_text(visible(_valid_regular_task(ac_line=goal)).replace("Feature Map | 通过", "Feature Map | 未执行"))
        args = ("--feature-dir", str(feature), "--phase")
        scope = json.loads(_run_cli(*args, "spec-gate").stdout)["scope_sha256"]
        def probe(n):
            run = subprocess.run([sys.executable, script.name, str(n)], cwd=root, capture_output=True, text=True)
            return f"`python3 receipt.py {n}`，exit={run.returncode}，实测：{run.stdout.strip()}"
        normal, negative = probe(2), probe(0)
        self.assertEqual(normal, "`python3 receipt.py 2`，exit=0，实测：18 元")
        self.assertEqual(negative, "`python3 receipt.py 0`，exit=2，实测：invalid")
        row = f"| 反例 | 通过 | {negative} |"
        valid = visible(_valid_regular_task(
            state="verified", approval=f"已批 <!-- scope-v1={scope} -->", tasks="- [x] T1：验收",
            ac_line=goal, include_confirm_section=False, table_rows=f"| AC-01 | 通过 | {normal} |\n{row}",
        ))
        valid += "\n## 交付清单\n\n```json\n" + json.dumps(manifest) + "\n```\n"
        def issue(body):
            task.write_text(body)
            return _run_cli(*args, "verified", "--receipt")
        first = issue(valid.replace(row + "\n", ""))
        self.assertEqual(first.returncode, 2, first.stdout)
        self.assertEqual(json.loads(first.stderr)["error"], "missing_counterexample")
        self.assertFalse(receipt.exists())
        for value in ("18 元", "18.00元", "total=18 元"):
            ok = issue(valid.replace("实测：18 元", "实测：" + value))
            self.assertEqual(ok.returncode, 0, ok.stderr)
        saved = receipt.read_bytes(), receipt.stat().st_mtime_ns
        for bad in (
            *(valid.replace("实测：18 元", "实测：" + v) for v in (
                "20 元", "18 美元", "18", "total=20 元", "ok", "18 元，实测：20 元", "20 元，预期：18 元")),
            valid.replace(row + "\n", ""), valid.replace("反例 | 通过", "反例 | 不适用（跳过）"),
            valid.replace("反例 |", "无需反例 |"), valid.replace("反例 |", "AC-01（含反例） |"),
            valid.replace(negative, normal), valid.replace(negative, "未运行"),
            valid.replace(negative, normal.replace("，", "；").replace("18 元", "18.00元")),
            valid.replace(negative, normal.replace("python3 ", "python3   ")),
            valid.replace(negative, normal.replace("receipt.py", "'receipt.py'")),
            valid.replace("| AC-01 | 通过", "| AC-01 | 不适用（跳过）"),
        ):
            with self.subTest(rows=bad.split("证据 |")[1].split("Feature Map")[0]):
                denied = issue(bad)
                self.assertEqual(denied.returncode, 2, denied.stdout)
                self.assertEqual((receipt.read_bytes(), receipt.stat().st_mtime_ns), saved)

    def test_approved_result_literals_distinguish_inputs_and_exclusions(self):
        gate = _load_verify_module()
        for goal, actual, wrong in (
            ("2 件应显示 `18 元`（expected_exit=0）。", "18.00元", "20 元"),
            ("单价 9 元，合计为 18 元.", "18 元", "9 元"),
            ("| AC-01 | 原输出 400 | 返回 200 |", "status=200", "400"),
            ("应显示 1,800 元。", "1800 元", "1"),
            ("耗时预期值为 1250 ms", "1,250 ms", "1,250 s"),
            ("必须输出“00005”", "「00005」", "5"),
        ):
            with self.subTest(goal=goal):
                def compare(value):
                    gate._check_results({"AC-01": goal}, ["AC-01"], gate._observations("exit=0，实测：" + value), {})
                compare(actual)
                with self.assertRaisesRegex(gate.GateViolation, "ac_result_mismatch:AC-01"):
                    compare(wrong)
        for goal in ("单价 9 元，数量 2", "不得显示 18 元", "不允许返回 200", "不应返回状态码 400",
                     "若显示 18 元，保持原样", "输出不超过 3 个", "输出 2 至 4 项", "输出 18 元，或输出 20 元"):
            with self.subTest(goal=goal):
                self.assertIsNone(gate._approved_result(goal))

    def test_verified_receipt_binds_exact_inputs_and_leaves_read_only_checks_untouched(self):
        root = self.base.parent
        feature = self.base / "export"
        feature.mkdir()
        task = feature / "task.md"
        pending = _valid_regular_task(state="pending_approval", approval="待确认", tasks="- [ ] T1：导出")
        task.write_text(pending, encoding="utf-8")
        sg = _run_cli("--feature-dir", str(feature), "--phase", "spec-gate")
        self.assertEqual(sg.returncode, 0, sg.stderr)
        scope_sha = json.loads(sg.stdout)["scope_sha256"]
        self.assertRegex(scope_sha, r"^[0-9a-f]{64}$")
        body = _valid_regular_task(
            state="verified",
            approval=f"2026-12-14 已批 <!-- scope-v1={scope_sha} -->",
            tasks="- [x] T1：导出",
            include_confirm_section=False,
            table_rows="| AC-01 | 通过 | `make export`，exit=0，实测 header |\n| 反例 | 通过 | 空行未导出 |",
        )
        artifact = root / "export.bin"
        artifact.write_bytes(b"exported\x00\xff")
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        manifest = {"files": {"export.bin": digest}, "env": []}
        body += "\n## 交付清单\n\n```json\n" + json.dumps(manifest) + "\n```\n"
        task.write_bytes(body.replace("\n", "\r\n").encode("utf-8"))
        args = ("--feature-dir", str(feature), "--phase", "verified")
        output = feature / "delivery-receipt.json"
        self.assertEqual(_run_cli(*args).returncode, 0)
        self.assertFalse(output.exists())
        result = _run_cli(*args, "--receipt")
        self.assertEqual(result.returncode, 0, result.stderr)
        gate = json.loads(result.stdout)
        self.assertEqual(gate.pop("receipt"), output.relative_to(root).as_posix())
        record = json.loads(output.read_bytes())
        self.assertEqual(record["gate"], gate)
        self.assertEqual(record["task"], task.relative_to(root).as_posix())
        for file in [task, artifact, root / "workflow.lock.yaml", root / "workflow.yaml"]:
            self.assertEqual(record["sha256"][file.relative_to(root).as_posix()], hashlib.sha256(file.read_bytes()).hexdigest())

        issued = output.stat().st_mtime_ns
        self.assertEqual(_run_cli(*args, "--receipt").returncode, 0)
        self.assertEqual(output.stat().st_mtime_ns, issued)
        saved = output.read_bytes()
        valid = json.dumps(manifest)
        for bad in ("{", valid.replace(digest, "0" * 64), valid.replace("export.bin", "missing.bin"),
                    '{"files": {}, "env": []}', valid.replace('"env": []', '"env": [{}]'),
                    valid.replace("export.bin", "../export.bin"),
                    valid.replace('"env": []', '"env": [], "env": []')):
            with self.subTest(checklist=bad):
                task.write_text(body.replace(valid, bad))
                rejected = _run_cli(*args, "--receipt")
                self.assertEqual(rejected.returncode, 2, rejected.stdout)
                self.assertEqual(_run_cli(*args).returncode, 2)
                self.assertEqual(output.read_bytes(), saved)
                self.assertEqual(output.stat().st_mtime_ns, issued)
        task.write_text(body.split("## 交付清单")[0])
        self.assertEqual(_run_cli(*args, "--receipt").returncode, 2)
        self.assertEqual(_run_cli(*args).returncode, 0)
        task.write_text(body.replace("- [x] T1", "- [ ] T1"))
        for mode in [("--phase", "verified"), ("--phase", "spec-gate"), ("--check-archive",)]:
            self.assertEqual(_run_cli("--feature-dir", str(feature), *mode, "--receipt").returncode, 2)
        self.assertEqual(output.stat().st_mtime_ns, issued)
        self.assertNotEqual(record["sha256"][record["task"]], hashlib.sha256(task.read_bytes()).hexdigest())
        output.unlink()
        output.symlink_to(root / "workflow.lock.yaml")
        task.write_text(body)
        self.assertEqual(_run_cli(*args, "--receipt").returncode, 2)
        self.assertTrue(output.is_symlink())

    def test_first_use_declares_map_and_separates_archive(self):
        root = self.base.parent
        feature = self.base / "receipt"
        feature.mkdir()
        task = feature / "task.md"
        task.write_text(_valid_regular_task(state="verified", approval="已批", tasks="- [x] T1：验收",
                        include_confirm_section=False, table_rows="| AC-01 | 通过 | `python3 receipt.py`，exit=0，实测 18 元 |"))
        exempt = "| Feature Map | 不适用（内部检查器回归） | 结构测试 |"
        full = task.read_text()
        args = ("--feature-dir", str(feature), "--phase", "verified")
        task.write_text(full.replace(exempt, ""))
        self.assertEqual(_run_cli(*args).returncode, 2, "missing declaration was accepted")
        self.assertEqual(_run_cli("--check-archive", "--feature-dir", str(feature)).returncode, 0)
        index = "verification/features/README.md"
        entry = "verification/features/receipt.md"
        declaration = f"| Feature Map | 通过 | `{index}` `{entry}` |"
        task.write_text(full.replace(exempt, declaration))
        self.assertEqual(_run_cli(*args).returncode, 2, "missing map was accepted")
        (root / entry).parent.mkdir(parents=True)
        (root / entry).write_text("Expected total 18 yuan.")
        (root / index).write_text("[Receipt](receipt.md)")
        self.assertEqual(_run_cli(*args).returncode, 0)
        task.write_text(task.read_text().replace(declaration, declaration + "\n" + declaration.replace("receipt.md", "other.md")))
        self.assertEqual(_run_cli(*args).returncode, 2)
        task.write_text(full)
        (root / "workflow.lock.yaml").unlink()
        self.assertEqual(_run_cli(*args).returncode, 2, "missing lock was accepted")

    def test_first_use_prewrite_and_delivery(self):
        root = self.base.parent
        old = ".agents/skills/verify-old/features/README.md"
        index = "docs/qa/index.md"
        entry = "docs/qa/receipt.md"
        def check(i=index, e=entry, *options):
            return _run_cli("--check-feature-map", "--repo-root", str(root), "--index", i, "--entry", e, *options)
        (root / "AGENTS.md").write_text(f"Feature Map: [功能索引]({index})\n")
        (root / old).parent.mkdir(parents=True)
        (root / old).write_text("[Receipt](receipt.md)")
        (root / old).with_name("receipt.md").write_text("Run CLI.")
        result = check(old, str(Path(old).with_name("receipt.md")))
        self.assertEqual(json.loads(result.stderr)["selected_index"], index)
        guide = root / "AGENTS.md"
        pointer = guide.read_text()
        guide.write_text("项目验证索引见 [用户行为验证](docs/qa/)。")
        self.assertEqual(check(old, str(Path(old).with_name("receipt.md"))).returncode, 2)
        guide.write_text(pointer)
        self.assertEqual(check(index, entry, "--prewrite").returncode, 0)
        self.assertFalse((root / "docs").exists())
        self.assertEqual(check(index, entry, "--prewrite", "--allow", index).returncode, 2)
        self.assertEqual(check().returncode, 2)
        (root / index).parent.mkdir(parents=True)
        (root / entry).write_text("Run CLI; total 18 yuan.")
        for bad in ("orphan", "<!-- [Receipt](receipt.md) -->", "```\n[Receipt](receipt.md)\n```",
                    "`[Receipt](receipt.md)`", "![Receipt](receipt.md)"):
            (root / index).write_text(bad)
            self.assertEqual(check().returncode, 2, bad)
        (root / index).write_text("[Receipt](./receipt.md)")
        self.assertEqual(check().returncode, 0)
        with tempfile.TemporaryDirectory() as other:
            (root / "outside").symlink_to(other, target_is_directory=True)
            for invalid in ("outside/new.md", ".agents/requirement-workflow-cache/bad.md"):
                self.assertEqual(check(index, invalid, "--prewrite").returncode, 2)
        self.assertEqual(check(index, "outside/new.md", "--prewrite").returncode, 2)

    def test_project_guide_selects_named_pointer_without_command_or_environment(self):
        root = self.base.parent
        guide = root / "AGENTS.md"
        legacy = ".agents/skills/verify-game/SKILL.md"
        index = ".agents/skills/verify-game/features/README.md"
        (root / legacy).parent.mkdir(parents=True)
        (root / legacy).write_text("先在 [功能索引](features/README.md) 找条目，跑 `doctor`，见 [环境](env.md)。")
        for prose, expected in (
            (f"先读 [{legacy}]({legacy})", index),
            ("项目验证通常走 `make smoke`，见 [环境](environment.md)。", str(_load_verify_module().DEFAULT_MAP)),
            ("索引见 [功能索引](docs/qa/index.md)，环境见 [环境](docs/env.md)。", "docs/qa/index.md"),
            ("Feature Map: `docs/index.md`，执行 `make smoke`", "docs/index.md"),
        ):
            with self.subTest(prose=prose):
                guide.write_text(prose)
                r = _run_cli("--check-feature-map", "--repo-root", str(root), "--prewrite",
                             "--index", expected, "--entry", "docs/game.md")
                self.assertEqual(r.returncode, 0, r.stderr)
        for prose, error in (
            ("Feature Map: `wrong.txt`", "invalid_map_pointer"),
            ("[功能索引](one.md) 和 [Feature Map](two.md)", "ambiguous_feature_map"),
        ):
            guide.write_text(prose)
            r = _run_cli("--check-feature-map", "--repo-root", str(root), "--prewrite",
                         "--index", index, "--entry", "docs/game.md")
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn(error, json.loads(r.stderr)["error"])

    def test_old_archive_can_replay_an_ac_recorded_only_in_its_verification_table(self):
        feature = self.base / "archived"
        feature.mkdir()
        (feature / "task.md").write_text(_valid_regular_task(state="verified", approval="已批",
            tasks="- [x] T1 完成", include_confirm_section=False, ac_line="- 历史导出",
            table_rows="| AC-01 空表导出 | 通过 | 退出 0 |"))
        result = _run_cli("--check-archive", "--feature-dir", str(feature))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)["delivery"])

    def test_map_markdown_links_and_examples(self):
        root = self.base.parent
        index = Path("verification/features/README.md")
        entry = index.with_name("play.md")
        (root / index).parent.mkdir(parents=True)
        (root / entry).write_text("play")
        for content, expected in (
            ('[Play][Game  State]\n\n[game state]: <play.md#game> "game state"', 0),
            ('[Play][]\n\n[play]: play.md', 0), ('[PLAY]\n\n[play]: play.md', 0),
            ('- Controls\n    - [Play](play.md)', 0), ('> ```md\n> [Play](play.md)\n> ```', 2),
            ('> > ~~~\n> > [Play](play.md)\n> > ~~~', 2),
            ('- > ```md\n  > [Play](play.md)\n  > ```', 2),
            ('```md\n> [Play](play.md)\n```', 2),
            ('> - ~~~md\n>   [Play](play.md)\n>   ~~~\n> - [Play](play.md)', 0),
            ('    - [Play](play.md)', 2), ('[play]: play.md', 2),
            ('![play][id]\n[id]: play.md', 2), ('`[play]`\n[play]: play.md', 2),
            ('<!-- [play] -->\n[play]: play.md', 2),
            ('[abs](https://example.invalid/play.md)', 2),
        ):
            with self.subTest(content=content):
                (root / index).write_text(content)
                r = _run_cli("--check-feature-map", "--repo-root", str(root), "--index", str(index), "--entry", str(entry))
                self.assertEqual(r.returncode, expected, r.stderr)

    def test_in_flight_item_after_workspace_change(self):
        root = self.base.parent
        old = root / "ongoing work"
        self.base.rename(old)
        config = root / "workflow.yaml"
        config.write_text("workspace:\n  features_dir: ongoing work\n")
        feature = old / "export"
        feature.mkdir()
        task = feature / "task.md"
        task.write_text(_valid_regular_task())
        def git(*args):
            subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@test.invalid", *args],
                           cwd=root, check=True, capture_output=True)
        git("init", "-q")
        git("add", ".")
        git("commit", "-qm", "approved location")
        gate = ("--feature-dir", str(feature))
        self.assertEqual(_run_cli(*gate, "--phase", "spec-gate").returncode, 0)
        config.write_text("workspace:\n  features_dir: next\n")
        task.write_text(_valid_regular_task(state="verified", approval="已批", tasks="- [x] T1 完成",
                                            include_confirm_section=False, table_rows="| AC-01 | 通过 | exit=0 |"))
        for committed in (False, True):
            if committed:
                git("commit", "-qam", "new feature directory")
            result = _run_cli(*gate, "--phase", "verified")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)["delivery"])
        wrong = root / "other" / "export"
        shutil.copytree(feature, wrong)
        self.assertIn("feature_project_mismatch", _run_cli("--feature-dir", str(wrong), "--phase", "verified").stderr)
        (old / "workflow.yaml").write_text("workspace:\n  features_dir: nested\n")
        self.assertIn("invalid_project_lock", _run_cli(*gate, "--phase", "verified").stderr)

    def test_visible_delivery_requires_approved_ac_and_execution_evidence(self):
        root = self.base.parent
        feature = self.base / "export"
        feature.mkdir()
        index = Path("verification/features/README.md")
        entry = index.with_name("export.md")
        (root / index).parent.mkdir(parents=True)
        (root / index).write_text("[Export](export.md)")
        (root / entry).write_text("Run export")
        def check(row, complex_item=False):
            task = _valid_regular_task(state="verified", approval="已批", tasks="- [x] T1 完成",
                                       include_confirm_section=False, table_rows=row)
            (feature / "task.md").write_text(task.replace("不适用（内部检查器回归） | 结构测试",
                                                        f"通过 | `{index}` `{entry}`"))
            if complex_item:
                (feature / "spec.md").write_text(_valid_complex_spec(unit_rows="| T1 | export |"))
            return _run_cli("--feature-dir", str(feature), "--phase", "verified")
        for row in ("| 安装检查 | 通过 | 记录存在 |", "| AC-01 | 通过 | 记录存在 |", "| AC-01 | 通过 | 退出 0 |",
                    "| AC-99 | 通过 | `make export`，exit=0 |", "| AC-01 | 通过 | `make export` |"):
            with self.subTest(row=row):
                self.assertIn("business_ac_evidence", check(row).stderr)
        for evidence in (
            "`make export`，预期 exit=0，实测：18 元", "`make export`，exit=0，实测：未运行", "`make export`，exit=1", "`make export`，exit=0",
            "`make export`，exit=1，实测：18 元",
            "`make export`，exit=0，实测：", "`make export`，exit=0，预期：18 元", "`make export`，exit=0，预期输出：18 元",
            "`make export --fake 'exit=0，实测：18 元'`",
        ):
            with self.subTest(inline=evidence):
                self.assertIn("business_ac_evidence", check(f"| AC-01 | 通过 | {evidence} |").stderr)
        self.assertEqual(check("| AC-01 | 通过 | `make export`，exit=0，实测：18 元 |").returncode, 0)
        row = "| AC-01 | 通过 | 见 `verification.md` |"
        report = feature / "verification.md"
        report.write_text(_valid_verification_md().replace("| AC-01 |", "| AC-02 |"))
        self.assertIn("business_ac_evidence", check(row, True).stderr)
        for evidence in ("exit=1", "exit=0", "exit=1，实测：18 元", "exit=0，实测："):
            with self.subTest(reference=evidence):
                report.write_text(_valid_verification_md().replace("`exit=0`", evidence))
                self.assertIn("business_ac_evidence", check(row, True).stderr)
        report.write_text(_valid_verification_md().replace("`exit=0`", "exit=0，实测：18 元"))
        self.assertEqual(check(row, True).returncode, 0)

    def test_expected_nonzero_exit_is_scoped_to_approved_across_report_forms(self):
        gate = _load_verify_module()
        criteria = "AC-01 拒绝非法输入 expected_exit=2\nAC-02 显示收据"
        row = ["AC-01", "通过", "见 verification.md"]
        def reports(command, result):
            yield f"## AC-01\n{command}，{result}"
            yield ("| AC | 角色 | 操作 | 状态 | 证据 |\n| --- | --- | --- | --- | --- |\n"
                   f"| AC-01 | 验收 | {command} | 通过 | {result} |")
        for outcome, valid in (("exit=2，实测：error=无效数量", True), ("exit=2", False),
                               ("exit=0，实测：error=无效数量", False), ("exit=1，实测：error=无效数量", False)):
            with self.subTest(outcome=outcome):
                direct = ["AC-01", "通过", f"`make receipt`，{outcome}"]
                self.assertEqual(gate.business_evidence([direct], criteria, ""), valid)
                for report in reports("`make receipt`", outcome):
                    self.assertEqual(gate.business_evidence([row], criteria, report), valid)
        for report in reports("待补", "exit=2，实测：error=无效数量"):
            self.assertFalse(gate.business_evidence([row], criteria, report))
        for report in reports("`make receipt`", "exit=2，实测：未运行"):
            self.assertFalse(gate.business_evidence([row], criteria, report))
        direct = ["AC-02", "通过", "`make receipt`，exit=2，实测：18 元"]
        self.assertFalse(gate.business_evidence([direct], criteria, ""))

    def test_claims_without_a_business_observation_or_operation_are_rejected(self):
        gate = _load_verify_module()
        command = "`python3 receipt.py 2`"
        criteria = "AC-01 总金额"
        reference = ["AC-01", "通过", "见 verification.md"]
        def table(action, evidence):
            return ("| AC | 角色 | 操作 | 状态 | 证据 |\n| --- | --- | --- | --- | --- |\n"
                    f"| AC-01 | 测试 | {action} | 通过 | {evidence} |")
        for value in ("未观测到金额", "还没有取得收据金额", "not observed", "金额待验证", "具体结果下次再说", "no concrete result was collected"):
            outcome = f"exit=0，实测：{value}"
            with self.subTest(value=value):
                self.assertFalse(gate.business_evidence([["AC-01", "通过", f"{command}，{outcome}"]], criteria, ""))
                self.assertFalse(gate.business_evidence([reference], criteria, table(command, outcome)))
                self.assertFalse(gate.business_evidence([reference], criteria, f"## AC-01\n{command}，{outcome}"))
        for action in ("无需运行命令，仅查阅说明", "未运行 " + command, "read docs only"):
            self.assertFalse(gate.business_evidence([reference], criteria, table(action, "exit=0，实测：18 元")))
        for action in (command, "python3 receipt.py 2", "点击「结算」"):
            self.assertTrue(gate.business_evidence([reference], criteria, table(action, "exit=0，实测：18 元")))

    def test_module_uses_only_stdlib_and_disables_bytecode(self):
        mod = _load_verify_module()
        self.assertTrue(sys.dont_write_bytecode)
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        self.assertIn("sys.dont_write_bytecode = True", source)
        self.assertNotIn("import yaml", source)
        self.assertTrue(callable(getattr(mod, "strip_code_and_comments", None)))

    def test_cli_invalid_arguments_exit_2_with_single_line_json(self):
        for bad_args in (
            (),
            ("--phase", "spec-gate"),
            ("--feature-dir", str(self.base), "--phase", "spec-gate", "--check-writes"),
            ("--write-snapshot", str(self.base / "s.json")),
            ("--check-writes",),
        ):
            with self.subTest(args=bad_args):
                proc = _run_cli(*bad_args)
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout.strip(), "")
                lines = proc.stderr.strip().splitlines()
                self.assertEqual(len(lines), 1)
                payload = json.loads(lines[0])
                self.assertIs(payload["ok"], False)
                self.assertIn("error", payload)

    def test_regular_feature_spec_gate_and_verified_and_missing_ac(self):
        fdir = self.base / "regular-feature"
        fdir.mkdir()
        (fdir / "task.md").write_text(_valid_regular_task(colon=": "), encoding="utf-8")

        res = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        out = json.loads(res.stdout.strip())
        self.assertIs(out["ok"], True)
        self.assertIs(out["complex"], False)

        # Missing AC in regular task.md must fail even if Q1 in 本次请确认 mentions AC-01
        (fdir / "task.md").write_text(
            _valid_regular_task(
                tasks="- [ ] T1：仅做修改\n- [ ] T2 [依赖 T1]：收口",
                table_rows="| 基本检查 | 未执行 | 待验证 |",
                ac_line="- **背景说明**：仅调整内部变量命名",
            ),
            encoding="utf-8",
        )
        bad_ac = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(bad_ac.returncode, 2)
        self.assertIn("missing_regular_ac", json.loads(bad_ac.stderr.strip())["error"])

        # Regular verified without spec.md or verification.md succeeds
        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="已批准导出优化｜用户回复确认｜2026-11-19",
                colon=": ",
                include_confirm_section=False,
                tasks="- [x] T-01 [P] [AC-01]：实现导出逻辑\n- [X] T2 [依赖 T1] [AC-01]：独立验收",
                table_rows=(
                    "| AC-01 空表导出 | 通过 | `python3 -B -m unittest` 全绿 |\n"
                    "| 前端样式回归 | 不适用（纯后端 CLI 工具无前端界面） | 无 UI 变更 |"
                ),
                blocker="无",
            ),
            encoding="utf-8",
        )
        ver_res = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(ver_res.returncode, 0, msg=ver_res.stderr)
        self.assertIs(json.loads(ver_res.stdout.strip())["ok"], True)

    def test_regular_business_paths_do_not_declare_companion_docs(self):
        feature = self.base / "document-update"
        feature.mkdir()
        task = feature / "task.md"
        for phase, state in [("spec-gate", "pending_approval"), ("verified", "verified")]:
            with self.subTest(phase=phase):
                draft = _valid_regular_task(
                    state=state, approval="待确认" if phase == "spec-gate" else "已批",
                    include_confirm_section=phase == "spec-gate",
                    ac_line="AC-01 修改业务文件 `docs/spec.md` 和 `docs/verification.md`。",
                    tasks="- [ ] T1 修改" if phase == "spec-gate" else "- [x] T1 修改",
                    table_rows="| AC-01 | 通过 | 文件已核对 |",
                )
                for note in (
                    "本次只维护任务文件，无需另建 spec.md 或 verification.md。",
                    "本次只维护 `task.md`，无需另建 `spec.md` 或 `verification.md`。",
                    "- **文档**：`task.md`\n示例写法 `[规格](spec.md)`。",
                    "见[业务说明](docs/spec.md)。",
                    "- **目标与验收标准（AC）**：无需另建 `spec.md`。",
                    "- **目标与验收标准（AC）**：见 `docs/spec.md#外部合同`。",
                ):
                    with self.subTest(note=note):
                        task.write_text(draft + "\n" + note)
                        result = _run_cli("--feature-dir", str(feature), "--phase", phase)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertFalse(json.loads(result.stdout)["complex"])
                for declaration in (
                    "- **文档**：`./spec.md`",
                    "- **文档：** 见 `spec.md#目标`",
                    "- **目标与验收标准（AC）**：见 `spec.md#1-目标边界与验收标准`",
                    "- **统一规格与架构契约（F/AC + D/Contract）**：见 `spec.md`",
                    "- **文档**：task.md ｜ verification.md",
                    "见[验收报告](./verification.md#结果)。",
                    "见[规格][s]。\n\n[s]: spec.md",
                ):
                    with self.subTest(declaration=declaration):
                        task.write_text(draft + "\n" + declaration)
                        result = _run_cli("--feature-dir", str(feature), "--phase", phase)
                        self.assertEqual(result.returncode, 2)
                        self.assertEqual(json.loads(result.stderr)["error"], "missing_spec_md")

    def test_complex_feature_spec_gate_delta_ranges_and_pending_req_approval(self):
        fdir = self.base / "complex-feature"
        fdir.mkdir()
        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="pending_approval",
                approval="初版已批｜2026-11-18；Δ 待确认",
                tasks=(
                    "- [x] T1 [AC-01]：初版实现\n"
                    "- [x] T-02 [依赖 T1] [AC-01]：初版验证\n"
                    "- [ ] T3 [依赖 T1, T2] [AC-02]：Δ 增量边界修复\n"
                    "- [ ] T4 [依赖 T3] [AC-01..02]：Δ 独立复验"
                ),
                ac_line="- **目标与验收标准（AC）**：见 `spec.md#1-目标边界与验收标准`\n- **文档**：`spec.md` ｜ `verification.md`",
                table_rows="| 初版闭环 | 通过 | `python3 -m unittest` |\n| Δ 边界复验 | 未执行 | 待执行 |",
            ),
            encoding="utf-8",
        )
        (fdir / "spec.md").write_text(_valid_complex_spec(), encoding="utf-8")

        res = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        payload = json.loads(res.stdout.strip())
        self.assertTrue(payload["complex"])

        # T1-T2 hyphen range expansion in spec.md also works
        (fdir / "spec.md").write_text(
            _valid_complex_spec(
                unit_rows=(
                    "| **T1-T2** | `src/a.py` | `AC-01` | `unittest` |\n"
                    "| **T3..T4**（依赖 T1, T2） | `src/b.py` | `AC-02` | `unittest` |"
                )
            ),
            encoding="utf-8",
        )
        self.assertEqual(_run_cli("--feature-dir", str(fdir), "--phase", "spec-gate").returncode, 0)

        # Unit mismatch between task.md {T1..T4} and spec.md {T1..T3}
        (fdir / "spec.md").write_text(
            _valid_complex_spec(
                unit_rows="| **T1..T3** | `src/a.py` | `AC-01` | `unittest` |"
            ),
            encoding="utf-8",
        )
        mismatch = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(mismatch.returncode, 2)
        self.assertIn("task_spec_unit_mismatch", json.loads(mismatch.stderr.strip())["error"])

        # All tasks already [x] in spec-gate is forbidden
        (fdir / "spec.md").write_text(_valid_complex_spec(), encoding="utf-8")
        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="pending_approval",
                approval="初版已批；Δ 待确认",
                tasks="- [x] T1：a\n- [x] T2：b\n- [x] T3：c\n- [x] T4：d",
                ac_line="- **文档**：`spec.md`",
            ),
            encoding="utf-8",
        )
        all_checked = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(all_checked.returncode, 2)

        # pending_req_approval without unit table in spec.md §2 is allowed
        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="pending_req_approval",
                approval="待确认",
                tasks="- [ ] T1：待需求边界锁定后拆分单元",
                ac_line="- **文档**：`spec.md`",
            ),
            encoding="utf-8",
        )
        (fdir / "spec.md").write_text(
            "# 超大事项规格\n\n## 1. 目标、边界与验收标准\n- AC-01：锁边界\n\n## 2. 架构取舍、接口契约与单元切分\n待需求确认后细化单元。\n",
            encoding="utf-8",
        )
        req_gate = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(req_gate.returncode, 0, msg=req_gate.stderr)

    def test_markdown_stripping_fences_comments_and_p3a_inline_code(self):
        fdir = self.base / "strip-check"
        fdir.mkdir()
        fenced_and_comment_noise = (
            "<!--\n"
            "> **阶段状态**：`verified`\n"
            "{{未替换注释占位符}}\n"
            "- [ ] T999\n"
            "-->\n"
            "```markdown\n"
            "> **阶段状态**：`pending_approval`\n"
            "> **批准记录**：待确认\n"
            "{{代码块占位符}}\n"
            "- [ ] T888\n"
            "| 假表 | [x] | {{bad}} |\n"
            "```\n"
            "~~~\n"
            "### 结论状态：未完成\n"
            "- [x] T777\n"
            "~~~\n"
            "正文自指讨论：`> **批准记录**：待确认`、`{{模板占位符}}`、`[x]`、`- [ ]` 均在行内反引号中。\n"
        )
        (fdir / "spec.md").write_text(
            _valid_complex_spec(
                unit_rows="| **T1..T2** | `a.py` | `AC-01` | `unittest` |",
                extra_body=fenced_and_comment_noise,
            ),
            encoding="utf-8",
        )
        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="批准｜2026-11-19",
                include_confirm_section=False,
                tasks="- [x] T1：实现 `{{非占位符}}`\n- [x] T2 [依赖 T1]：核验 `[ ]` 反例",
                ac_line="- **文档**：`spec.md` ｜ `verification.md`",
                table_rows="| 核心检查 | 通过 | `verification.md` 记录 `[x]` 拦截实证 |",
            ),
            encoding="utf-8",
        )
        (fdir / "verification.md").write_text(
            _valid_verification_md(status="有条件通过", extra=fenced_and_comment_noise),
            encoding="utf-8",
        )
        ok_res = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(ok_res.returncode, 0, msg=ok_res.stderr)

        (fdir / "spec.md").write_text(
            _valid_complex_spec(
                unit_rows="| **T1..T2** | `a.py` | `AC-01` | `unittest` |",
                extra_body="残留 {{未替换字段}} 在正文中\n",
            ),
            encoding="utf-8",
        )
        ph_res = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(ph_res.returncode, 2)
        self.assertIn("unresolved_template_placeholder", json.loads(ph_res.stderr.strip())["error"])

        for bad_header in (
            "> **阶段状态**：`verified`",
            "> 批准记录: 已批准",
            "### 验收结论状态：通过",
            "## 诊断结论状态：阻塞",
        ):
            with self.subTest(bad_header=bad_header):
                (fdir / "spec.md").write_text(
                    _valid_complex_spec(
                        unit_rows="| **T1..T2** | `a.py` | `AC-01` | `unittest` |",
                        extra_body=f"{bad_header}\n",
                    ),
                    encoding="utf-8",
                )
                r = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
                self.assertEqual(r.returncode, 2)
                self.assertIn("spec_mutable_status_forbidden", json.loads(r.stderr.strip())["error"])

        for bad_cb in ("- [ ] 偷放复选框", "| [x] | 表格复选框 |"):
            with self.subTest(bad_cb=bad_cb):
                (fdir / "spec.md").write_text(
                    _valid_complex_spec(
                        unit_rows="| **T1..T2** | `a.py` | `AC-01` | `unittest` |",
                        extra_body=f"{bad_cb}\n",
                    ),
                    encoding="utf-8",
                )
                r = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
                self.assertEqual(r.returncode, 2)
                self.assertIn("spec_checkbox_forbidden", json.loads(r.stderr.strip())["error"])

    def test_task_md_redlines_lines_duplicates_statuses_volatile_evidence_and_blockers(self):
        fdir = self.base / "redlines"
        fdir.mkdir()

        base_task = _valid_regular_task(
            state="verified",
            approval="已批｜2026-11-19",
            include_confirm_section=False,
            tasks="- [x] T1：a\n- [x] T2：b",
            table_rows="| AC-01 | 通过 | `python3 -m unittest` |",
        )
        cur_lines = len(base_task.splitlines())
        exact_100 = base_task + ("\n" * (100 - cur_lines))
        self.assertEqual(len(exact_100.splitlines()), 100)
        (fdir / "task.md").write_text(exact_100, encoding="utf-8")
        self.assertEqual(_run_cli("--feature-dir", str(fdir), "--phase", "verified").returncode, 0)

        over_101 = exact_100 + "# line 101\n"
        self.assertEqual(len(over_101.splitlines()), 101)
        (fdir / "task.md").write_text(over_101, encoding="utf-8")
        r_lines = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_lines.returncode, 2)
        self.assertIn("task_lines_exceeded", json.loads(r_lines.stderr.strip())["error"])

        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="已批｜2026-11-19",
                include_confirm_section=False,
                tasks="- [x] T1：a\n- [x] T2：b",
                table_rows="| [x] AC-01 | 通过 | `python3 -m unittest` |",
            ),
            encoding="utf-8",
        )
        r_tcb = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_tcb.returncode, 2)
        self.assertIn("table_checkbox_forbidden", json.loads(r_tcb.stderr.strip())["error"])

        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="ready_to_implement",
                approval="已批｜2026-11-19",
                include_confirm_section=False,
                tasks="- [x] T1：a",
                table_rows="| AC-01 | 通过 | `unittest` |",
            ),
            encoding="utf-8",
        )
        self.assertIn(
            "invalid_stage_state",
            json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip())["error"],
        )

        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="初版已批；Δ 待确认",
                include_confirm_section=False,
                tasks="- [x] T1：a",
                table_rows="| AC-01 | 通过 | `unittest` |",
            ),
            encoding="utf-8",
        )
        self.assertIn(
            "invalid_approval_record",
            json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip())["error"],
        )

        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="已批｜2026-11-19",
                include_confirm_section=True,
                tasks="- [x] T1：a",
                table_rows="| AC-01 | 通过 | `unittest` |",
            ),
            encoding="utf-8",
        )
        self.assertIn(
            "confirmation_section_remaining",
            json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip())["error"],
        )

        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="已批｜2026-11-19",
                include_confirm_section=False,
                tasks="- [x] T1：a\n- [x] T4：b\n- [x] T-04：c",
                table_rows="| AC-01 | 通过 | `unittest` |",
            ),
            encoding="utf-8",
        )
        self.assertIn(
            "duplicate_task_id:T4",
            json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip())["error"],
        )

        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="已批｜2026-11-19",
                include_confirm_section=False,
                tasks="- [x] T1：a\n- [ ] T2：b",
                table_rows="| AC-01 | 通过 | `unittest` |",
            ),
            encoding="utf-8",
        )
        self.assertIn(
            "unchecked_tasks_remaining",
            json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip())["error"],
        )

        for corrupt_status in ("通过通过", "进行中通过", "不适用", "不适用（）"):
            with self.subTest(corrupt_status=corrupt_status):
                (fdir / "task.md").write_text(
                    _valid_regular_task(
                        state="verified",
                        approval="已批｜2026-11-19",
                        include_confirm_section=False,
                        tasks="- [x] T1：a",
                        table_rows=f"| AC-01 | {corrupt_status} | `unittest` |",
                    ),
                    encoding="utf-8",
                )
                err = json.loads(
                    _run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip()
                )["error"]
                self.assertIn(f"invalid_table_status:{corrupt_status}", err)

        for unverified_rows in (
            "| AC-01 | 通过 | `unittest` |\n| AC-02 | 未执行 | `unittest` |",
            "| AC-01 | 不适用（无前端） | 无须执行 |",
        ):
            with self.subTest(unverified_rows=unverified_rows):
                (fdir / "task.md").write_text(
                    _valid_regular_task(
                        state="verified",
                        approval="已批｜2026-11-19",
                        include_confirm_section=False,
                        tasks="- [x] T1：a",
                        table_rows=unverified_rows,
                    ),
                    encoding="utf-8",
                )
                err = json.loads(
                    _run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip()
                )["error"]
                self.assertIn("unverified_table_row", err)

        for bad_ev in (
            "`/tmp/test-output.log`",
            "详见 /private/tmp/run_1/verification.md（exit=0）",
            "输出保存在 /var/folders/ab/cd/T/tmp99/check.py",
        ):
            with self.subTest(bad_ev=bad_ev):
                (fdir / "task.md").write_text(
                    _valid_regular_task(
                        state="verified",
                        approval="已批｜2026-11-19",
                        include_confirm_section=False,
                        tasks="- [x] T1：a",
                        table_rows=f"| AC-01 | 通过 | {bad_ev} |",
                    ),
                    encoding="utf-8",
                )
                err = json.loads(
                    _run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip()
                )["error"]
                self.assertIn("volatile_evidence_only", err)

        for good_ev in (
            "`verify-host-adapters.py --scratch /tmp/adapter-sandbox`（exit=0）",
            "`unittest` 全绿（临时目录 `/var/folders/xx/yy/T/z`，归档 `evidence/run.log`）",
        ):
            with self.subTest(good_ev=good_ev):
                (fdir / "task.md").write_text(
                    _valid_regular_task(
                        state="verified",
                        approval="已批｜2026-11-19",
                        include_confirm_section=False,
                        tasks="- [x] T1：a",
                        table_rows=f"| AC-01 | 通过 | {good_ev} |",
                    ),
                    encoding="utf-8",
                )
                self.assertEqual(
                    _run_cli("--feature-dir", str(fdir), "--phase", "verified").returncode, 0
                )

        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="已批｜2026-11-19",
                include_confirm_section=False,
                tasks="- [x] T1：a",
                table_rows="| AC-01 | 通过 | `unittest` |",
                blocker="等待生产密钥授权",
            ),
            encoding="utf-8",
        )
        self.assertIn(
            "active_blocker_remaining",
            json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "verified").stderr.strip())["error"],
        )

    def test_verification_md_statuses_and_symlink_rejection(self):
        fdir = self.base / "ver-and-symlink"
        fdir.mkdir()
        (fdir / "spec.md").write_text(
            _valid_complex_spec(unit_rows="| **T1** | `a.py` | `AC-01` | `unittest` |"),
            encoding="utf-8",
        )
        (fdir / "task.md").write_text(
            _valid_regular_task(
                state="verified",
                approval="已批｜2026-11-19",
                include_confirm_section=False,
                tasks="- [x] T1：完成",
                ac_line="- **文档**：`spec.md` ｜ `verification.md`",
                table_rows="| AC-01 | 通过 | 详见 `verification.md` |",
            ),
            encoding="utf-8",
        )
        self.assertEqual(_run_cli("--feature-dir", str(fdir), "--phase", "verified").returncode, 2)

        for bad_ver_status in ("未完成", "阻塞", "待定"):
            (fdir / "verification.md").write_text(
                _valid_verification_md(status=bad_ver_status), encoding="utf-8"
            )
            r = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
            self.assertEqual(r.returncode, 2)
            self.assertIn("verification_not_passed", json.loads(r.stderr.strip())["error"])

        (fdir / "verification.md").write_text(
            _valid_verification_md(status="通过").replace("验收结论状态", "结论状态"),
            encoding="utf-8",
        )
        self.assertEqual(_run_cli("--feature-dir", str(fdir), "--phase", "verified").returncode, 0)

        sym_dir = self.base / "symlink-feature-dir"
        sym_dir.symlink_to(fdir)
        r_sym_dir = _run_cli("--feature-dir", str(sym_dir), "--phase", "verified")
        self.assertEqual(r_sym_dir.returncode, 2)
        self.assertIn("symlink_rejected", json.loads(r_sym_dir.stderr.strip())["error"])

        ext_md = self.base / "external.md"
        ext_md.write_text("# external\n", encoding="utf-8")
        (fdir / "notes.md").symlink_to(ext_md)
        try:
            r_sym_md = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
            self.assertEqual(r_sym_md.returncode, 2)
            self.assertIn("symlink_rejected", json.loads(r_sym_md.stderr.strip())["error"])
        finally:
            (fdir / "notes.md").unlink()

        ext_sub = self.base / "ext_sub"
        ext_sub.mkdir()
        (fdir / "evidence_link").symlink_to(ext_sub)
        try:
            r_sym_sub = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
            self.assertEqual(r_sym_sub.returncode, 2)
            self.assertIn("symlink_rejected", json.loads(r_sym_sub.stderr.strip())["error"])
        finally:
            (fdir / "evidence_link").unlink()

    def test_real_legacy_and_v3_specs_parse_cleanly_in_temp_copies(self):
        copy_dir = self.base / "工作流最优收敛演进"
        if LEGACY_FEATURE_DIR.is_dir():
            shutil.copytree(LEGACY_FEATURE_DIR, copy_dir)
            r_clean = _run_cli("--check-archive", "--feature-dir", str(copy_dir))
            self.assertEqual(r_clean.returncode, 0, msg=r_clean.stderr)
            self.assertEqual(json.loads(r_clean.stdout.strip())["tasks"], ["T1", "T2", "T3", "T4", "T5", "T6"])
        else:
            copy_dir.mkdir()
            (copy_dir / "spec.md").write_text(
                "# 历史收敛规格\n\n## 1. 问题与 AC\n- AC-01：收敛\n\n## 2. 单元切分\n| 单元 | 说明 |\n| --- | --- |\n| **T1..T3**（初版） | 初版 |\n| **T4** | 门禁 |\n| **T5** | 精炼 |\n| **T6** | 复验 |\n",
                encoding="utf-8",
            )
            (copy_dir / "verification.md").write_text(
                "# 验证报告\n\n> **验收结论状态**：通过\n\n正文无复选框。\n",
                encoding="utf-8",
            )
            (copy_dir / "task.md").write_text(
                "# 历史事项\n\n> **阶段状态**：`verified`\n> **批准记录**：用户批准｜2026-11-19\n\n## 任务进度\n"
                + "\n".join(f"- [x] T{i}：单元 {i}" for i in range(1, 7))
                + "\n\n## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n| 全量 | 通过 | `python3 -m unittest` |\n\n- **当前阻塞**：无\n",
                encoding="utf-8",
            )

        clean_task = (copy_dir / "task.md").read_text(encoding="utf-8")
        dup_task = clean_task.replace("- [x] T4", "- [x] T4 重复项\n- [x] T4", 1)
        (copy_dir / "task.md").write_text(dup_task, encoding="utf-8")
        r_dup = _run_cli("--check-archive", "--feature-dir", str(copy_dir))
        self.assertEqual(r_dup.returncode, 2)
        self.assertIn("duplicate_task_id:T4", json.loads(r_dup.stderr.strip())["error"])

        bad_status_task = clean_task.replace("| 通过 |", "| 通过通过 |", 1)
        (copy_dir / "task.md").write_text(bad_status_task, encoding="utf-8")
        r_status = _run_cli("--check-archive", "--feature-dir", str(copy_dir))
        self.assertEqual(r_status.returncode, 2)
        self.assertIn("invalid_table_status:通过通过", json.loads(r_status.stderr.strip())["error"])

        if V3_SPEC_PATH.is_file():
            v3_copy = self.base / "v3_copy"
            v3_copy.mkdir()
            shutil.copyfile(V3_SPEC_PATH, v3_copy / "spec.md")
            (v3_copy / "task.md").write_text(
                _valid_regular_task(
                    state="pending_approval",
                    approval="待确认",
                    tasks="\n".join(f"- [ ] T{i}：单元 {i}" for i in range(1, 6)),
                    ac_line="- **文档**：`spec.md` ｜ `verification.md`",
                ),
                encoding="utf-8",
            )
            r_v3 = _run_cli("--feature-dir", str(v3_copy), "--phase", "spec-gate")
            self.assertEqual(r_v3.returncode, 0, msg=r_v3.stderr)

    def test_scope_digest_normalization_binding_delta_mixin_and_legacy_readonly(self):
        root = self.base.parent
        artifact = root / "receipt.py"
        artifact.write_text("print('18 元')\n", encoding="utf-8")
        art_sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
        checklist = "\n## 交付清单\n\n```json\n" + json.dumps({"files": {"receipt.py": art_sha}, "env": []}) + "\n```\n"

        # 1. Dual regular target heading support & pending_req_approval null scope_sha256
        reg_dir = self.base / "regular-scope"
        reg_dir.mkdir()
        reg_task = (
            "# 收据合计\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 推荐按 9 元计算\n\n"
            "## 目标与 AC\n<!-- 模板注释不影响摘要 -->\n不得改结算逻辑。\n\n"
            "| 编号 | 场景 | 结果 |\n| --- | --- | --- |\n"
            "| AC-01 | 单价 9 元买 2 件 | 显示 18 元 |\n"
            "| AC-02 | 非法数量 0 | 拒绝并报错 expected_exit=2 |\n\n"
            "## 任务进度\n- [ ] T1 [AC-01、AC-02]：实现与验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（单测夹具） | 夹具 |\n| AC-01、AC-02 | 未执行 | 待跑 |\n\n- **当前阻塞**：无\n"
        )
        (reg_dir / "task.md").write_text(reg_task, encoding="utf-8")
        sg1 = _run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate")
        self.assertEqual(sg1.returncode, 0, sg1.stderr)
        sg1_json = json.loads(sg1.stdout)
        sha_base = sg1_json["scope_sha256"]
        self.assertRegex(sha_base, r"^[0-9a-f]{64}$")
        self.assertEqual(set(sg1_json["ac_sha256"]), {"AC-01", "AC-02"})

        # Formatting invariance: HTML comments removed, table column padding, CRLF, extra blank lines, and ## 目标、AC 与文档
        formatted_task = (
            reg_task.replace("## 目标与 AC\n<!-- 模板注释不影响摘要 -->\n", "## 目标、AC 与文档\n\n\n")
            .replace("| 编号 | 场景 | 结果 |", "| 编号     | 场景             | 结果         |   ")
            .replace("| --- | --- | --- |", "| :------- | ---------------- | ------------ |")
            .replace("| :------- |", "| -------- |")
            .replace("| AC-01 | 单价 9 元买 2 件 | 显示 18 元 |", "| AC-01    | 单价 9 元买 2 件 | 显示 18 元   |  ")
        )
        (reg_dir / "task.md").write_bytes(formatted_task.replace("\n", "\r\n").encode("utf-8"))
        sg2 = _run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate")
        self.assertEqual(sg2.returncode, 0, sg2.stderr)
        self.assertEqual(json.loads(sg2.stdout)["scope_sha256"], sha_base)

        # pending_req_approval without units returns scope_sha256=None
        req_dir = self.base / "req-only"
        req_dir.mkdir()
        (req_dir / "task.md").write_text(
            _valid_regular_task(
                state="pending_req_approval",
                approval="待确认",
                tasks="- [ ] T1：待锁边界后拆分",
                ac_line="- **文档**：`spec.md`",
            ),
            encoding="utf-8",
        )
        (req_dir / "spec.md").write_text(
            "# 超大需求\n\n## 1. 目标、边界与验收标准\n- AC-01 锁定边界\n\n## 2. 架构取舍、接口契约与单元切分\n待拆分。\n",
            encoding="utf-8",
        )
        req_res = _run_cli("--feature-dir", str(req_dir), "--phase", "spec-gate")
        self.assertEqual(req_res.returncode, 0, req_res.stderr)
        self.assertIsNone(json.loads(req_res.stdout)["scope_sha256"])

        # 2. Approval binding (HTML comment or plain, backticks/fences ignored) & post-approval tamper rejection
        delivered_base = (
            "# 收据合计\n\n```markdown\n> **批准记录**：伪代码块 scope-v1=" + ("f" * 64) + "\n```\n"
            f"> **阶段状态**：`verified`\n"
            f"> **批准记录**：2026-12-14 用户原话“按方案执行”（单价 9 元，结算不变；忽略讨论 `scope-v1={'0'*64}`） <!-- scope-v1={sha_base} -->\n\n"
            "## 目标与 AC\n不得改结算逻辑。\n\n"
            "| 编号 | 场景 | 结果 |\n| --- | --- | --- |\n"
            "| AC-01 | 单价 9 元买 2 件 | 显示 18 元 |\n"
            "| AC-02 | 非法数量 0 | 拒绝并报错 expected_exit=2 |\n\n"
            "## 任务进度\n- [x] T1 [AC-01、AC-02]：实现与验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（单测夹具） | 夹具 |\n"
            "| AC-01 | 通过 | `python3 receipt.py 2`，exit=0，实测：18 元 |\n"
            "| AC-02 | 通过 | `python3 receipt.py 0`，exit=2，实测：invalid |\n"
            "| 反例 | 通过 | `python3 receipt.py -1`，exit=2，实测：invalid |\n\n"
            "- **当前阻塞**：无\n" + checklist
        )
        (reg_dir / "task.md").write_text(delivered_base, encoding="utf-8")
        iss1 = _run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")
        self.assertEqual(iss1.returncode, 0, iss1.stderr)
        rec_path = reg_dir / "delivery-receipt.json"
        saved_bytes = rec_path.read_bytes()
        saved_mtime = rec_path.stat().st_mtime_ns
        rec1 = json.loads(saved_bytes)
        self.assertEqual(rec1["gate"]["scope_sha256"], sha_base)
        self.assertEqual(set(rec1["gate"]["ac_sha256"]), {"AC-01", "AC-02"})

        for tampered in (
            delivered_base.replace("显示 18 元", "显示 20 元"),
            delivered_base.replace("| AC-02 | 非法数量 0 | 拒绝并报错 expected_exit=2 |\n", ""),
            delivered_base.replace("不得改结算逻辑。", "允许改结算逻辑。"),
            delivered_base.replace(f"<!-- scope-v1={sha_base} -->", ""),
            delivered_base.replace(f"<!-- scope-v1={sha_base} -->", "scope-v1=not64hex"),
            delivered_base.replace(f"<!-- scope-v1={sha_base} -->", f"scope-v1={sha_base} scope-v1={sha_base}"),
        ):
            (reg_dir / "task.md").write_text(tampered, encoding="utf-8")
            bad = _run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(rec_path.read_bytes(), saved_bytes)
            self.assertEqual(rec_path.stat().st_mtime_ns, saved_mtime)

        # Within-scope progress/evidence update keeps same scope-v1 and re-issues cleanly
        within_scope = delivered_base.replace("实现与验收", "实现与独立复验通过")
        (reg_dir / "task.md").write_text(within_scope, encoding="utf-8")
        self.assertEqual(_run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt").returncode, 0)

        # 3. Delta follow-up: authorized AC-01 passes; snuck-in AC-02 or prose change rejected; multi-round trailing Δ
        delta_pending = (
            reg_task.replace("单价 9 元买 2 件 | 显示 18 元", "单价 12 元买 2 件 | 显示 24 元")
            .replace("待确认", f"2026-12-14 初版已批 <!-- scope-v1={sha_base} -->；Δ 待确认")
        )
        (reg_dir / "task.md").write_text(delta_pending, encoding="utf-8")
        sg_delta = _run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate")
        self.assertEqual(sg_delta.returncode, 0, sg_delta.stderr)
        sg_delta_json = json.loads(sg_delta.stdout)
        self.assertEqual(sg_delta_json["delta"]["changed_acs"], ["AC-01"])
        self.assertFalse(sg_delta_json["delta"]["prose_changed"])
        sha_d1 = sg_delta_json["scope_sha256"]

        # Snuck-in AC-02 mutation while only authorizing Δ [AC-01] -> rejected!
        snuck_pending = delta_pending.replace("非法数量 0", "非法数量 -5")
        (reg_dir / "task.md").write_text(snuck_pending, encoding="utf-8")
        sha_snuck = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        snuck_verified = (
            delivered_base.replace("单价 9 元买 2 件 | 显示 18 元", "单价 12 元买 2 件 | 显示 24 元")
            .replace("非法数量 0", "非法数量 -5")
            .replace(f"<!-- scope-v1={sha_base} -->", f"；Δ [AC-01] 2026-12-15 用户同意调价为 12 元 <!-- scope-v1={sha_snuck} -->")
        )
        (reg_dir / "task.md").write_text(snuck_verified, encoding="utf-8")
        r_snuck = _run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_snuck.returncode, 2)
        self.assertIn("unauthorized_delta_ac_change", json.loads(r_snuck.stderr)["error"])

        # Snuck-in non-AC prose mutation while only authorizing Δ [AC-01] -> rejected!
        prose_pending = delta_pending.replace("不得改结算逻辑。", "可调整结算精度。")
        (reg_dir / "task.md").write_text(prose_pending, encoding="utf-8")
        sha_prose = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        prose_verified = (
            delivered_base.replace("单价 9 元买 2 件 | 显示 18 元", "单价 12 元买 2 件 | 显示 24 元")
            .replace("不得改结算逻辑。", "可调整结算精度。")
            .replace(f"<!-- scope-v1={sha_base} -->", f"；Δ [AC-01] 2026-12-15 用户仅同意调价 <!-- scope-v1={sha_prose} -->")
        )
        (reg_dir / "task.md").write_text(prose_verified, encoding="utf-8")
        r_prose = _run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_prose.returncode, 2)
        self.assertIn("unauthorized_delta_prose_change", json.loads(r_prose.stderr)["error"])

        # Clean authorized Δ [AC-01] passes and updates receipt
        clean_d1 = (
            delivered_base.replace("单价 9 元买 2 件 | 显示 18 元", "单价 12 元买 2 件 | 显示 24 元")
            .replace("实测：18 元", "实测：24 元")
            .replace(f"<!-- scope-v1={sha_base} -->", f"；Δ [AC-01] 2026-12-15 用户同意调价为 12 元 <!-- scope-v1={sha_d1} -->")
        )
        (reg_dir / "task.md").write_text(clean_d1, encoding="utf-8")
        r_d1 = _run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_d1.returncode, 0, r_d1.stderr)

        # Round 3 trailing Δ [AC-02]: old Δ [AC-01] authorization must NOT leak to allow mutating AC-01 again!
        leak_pending = (
            reg_task.replace("单价 9 元买 2 件 | 显示 18 元", "单价 99 元买 2 件 | 显示 198 元")
            .replace("非法数量 0", "非法数量 -1")
        )
        (reg_dir / "task.md").write_text(leak_pending, encoding="utf-8")
        sha_leak = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        leak_verified = (
            clean_d1.replace("单价 12 元买 2 件 | 显示 24 元", "单价 99 元买 2 件 | 显示 198 元")
            .replace("非法数量 0", "非法数量 -1")
            .replace(f"<!-- scope-v1={sha_d1} -->", f"；Δ [AC-02] 2026-12-16 仅批改反例阈值 <!-- scope-v1={sha_leak} -->")
        )
        (reg_dir / "task.md").write_text(leak_verified, encoding="utf-8")
        r_leak = _run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_leak.returncode, 2)
        self.assertIn("unauthorized_delta_ac_change", json.loads(r_leak.stderr)["error"])

        # Round 4..6: Cover Δ [范围], Δ [AC-01、范围], and Δ [全文] across --check-scope and --phase verified --receipt
        # Restore clean_d1 receipt baseline (AC-01=12元/24元, AC-02=非法数量 0, prose=不得改结算逻辑。)
        (reg_dir / "task.md").write_text(clean_d1, encoding="utf-8")
        self.assertEqual(_run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt").returncode, 0)
        d1_bytes, d1_mtime = rec_path.read_bytes(), rec_path.stat().st_mtime_ns

        # 4a. Δ [范围]: prose-only passes; mixing AC-02 fails with exit=2 (unauthorized_delta_ac_change:AC-02) & preserves receipt
        p_only_pending = reg_task.replace("单价 9 元买 2 件 | 显示 18 元", "单价 12 元买 2 件 | 显示 24 元").replace("不得改结算逻辑。", "允许备注税率说明。")
        (reg_dir / "task.md").write_text(p_only_pending, encoding="utf-8")
        sha_ponly = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        p_mix_pending = p_only_pending.replace("非法数量 0", "非法数量 -2")
        (reg_dir / "task.md").write_text(p_mix_pending, encoding="utf-8")
        sha_pmix = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        p_mix_ver = (
            clean_d1.replace("不得改结算逻辑。", "允许备注税率说明。")
            .replace("非法数量 0", "非法数量 -2")
            .replace(f"<!-- scope-v1={sha_d1} -->", f"；Δ [范围] 2026-12-16 仅批改公共说明 <!-- scope-v1={sha_pmix} -->")
        )
        (reg_dir / "task.md").write_text(p_mix_ver, encoding="utf-8")
        for args in (("--check-scope", "--feature-dir", str(reg_dir)), ("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")):
            r_pm = _run_cli(*args)
            self.assertEqual(r_pm.returncode, 2, r_pm.stderr)
            self.assertEqual(json.loads(r_pm.stderr)["error"], "unauthorized_delta_ac_change:AC-02")
        self.assertEqual(rec_path.read_bytes(), d1_bytes)
        self.assertEqual(rec_path.stat().st_mtime_ns, d1_mtime)

        p_only_ver = (
            clean_d1.replace("不得改结算逻辑。", "允许备注税率说明。")
            .replace(f"<!-- scope-v1={sha_d1} -->", f"；Δ [范围] 2026-12-16 批改公共说明 <!-- scope-v1={sha_ponly} -->")
        )
        (reg_dir / "task.md").write_text(p_only_ver, encoding="utf-8")
        self.assertEqual(_run_cli("--check-scope", "--feature-dir", str(reg_dir)).returncode, 0)
        self.assertEqual(_run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt").returncode, 0)
        p_bytes, p_mtime = rec_path.read_bytes(), rec_path.stat().st_mtime_ns

        # 4b. Δ [AC-01、范围]: AC-01 + prose passes; mixing AC-02 fails with exit=2 (unauthorized_delta_ac_change:AC-02) & preserves receipt
        ap_pending = p_only_pending.replace("允许备注税率说明。", "允许备注税率与币种。").replace("单价 12 元买 2 件 | 显示 24 元", "单价 15 元买 2 件 | 显示 30 元")
        (reg_dir / "task.md").write_text(ap_pending, encoding="utf-8")
        sha_ap = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        ap_mix_pending = ap_pending.replace("非法数量 0", "非法数量 -3")
        (reg_dir / "task.md").write_text(ap_mix_pending, encoding="utf-8")
        sha_ap_mix = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        ap_mix_ver = (
            p_only_ver.replace("允许备注税率说明。", "允许备注税率与币种。")
            .replace("单价 12 元买 2 件 | 显示 24 元", "单价 15 元买 2 件 | 显示 30 元")
            .replace("非法数量 0", "非法数量 -3")
            .replace(f"<!-- scope-v1={sha_ponly} -->", f"；Δ [AC-01、范围] 2026-12-16 批改 AC-01 与范围 <!-- scope-v1={sha_ap_mix} -->")
        )
        (reg_dir / "task.md").write_text(ap_mix_ver, encoding="utf-8")
        for args in (("--check-scope", "--feature-dir", str(reg_dir)), ("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt")):
            r_apm = _run_cli(*args)
            self.assertEqual(r_apm.returncode, 2, r_apm.stderr)
            self.assertEqual(json.loads(r_apm.stderr)["error"], "unauthorized_delta_ac_change:AC-02")
        self.assertEqual(rec_path.read_bytes(), p_bytes)
        self.assertEqual(rec_path.stat().st_mtime_ns, p_mtime)

        ap_ok_ver = (
            p_only_ver.replace("允许备注税率说明。", "允许备注税率与币种。")
            .replace("单价 12 元买 2 件 | 显示 24 元", "单价 15 元买 2 件 | 显示 30 元")
            .replace("实测：24 元", "实测：30 元")
            .replace(f"<!-- scope-v1={sha_ponly} -->", f"；Δ [AC-01、范围] 2026-12-16 批改 AC-01 与范围 <!-- scope-v1={sha_ap} -->")
        )
        (reg_dir / "task.md").write_text(ap_ok_ver, encoding="utf-8")
        self.assertEqual(_run_cli("--check-scope", "--feature-dir", str(reg_dir)).returncode, 0)
        self.assertEqual(_run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt").returncode, 0)

        # 4c. Δ [全文]: mutating AC-01, AC-02, and prose all together passes both --check-scope and --phase verified --receipt
        full_pending = ap_pending.replace("允许备注税率与币种。", "允许全量调整规则。").replace("非法数量 0", "非法数量 <=0")
        (reg_dir / "task.md").write_text(full_pending, encoding="utf-8")
        sha_full = json.loads(_run_cli("--feature-dir", str(reg_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        full_ver = (
            ap_ok_ver.replace("允许备注税率与币种。", "允许全量调整规则。")
            .replace("非法数量 0", "非法数量 <=0")
            .replace(f"<!-- scope-v1={sha_ap} -->", f"；Δ [全文] 2026-12-16 批准全文重构 <!-- scope-v1={sha_full} -->")
        )
        (reg_dir / "task.md").write_text(full_ver, encoding="utf-8")
        self.assertEqual(_run_cli("--check-scope", "--feature-dir", str(reg_dir)).returncode, 0)
        self.assertEqual(_run_cli("--feature-dir", str(reg_dir), "--phase", "verified", "--receipt").returncode, 0)

        # 4. Legacy verified item without scope-v1 passes read-only check and outputs scope_sha256 for audited re-issuance
        legacy_dir = self.base / "legacy-reissue"
        legacy_dir.mkdir()
        legacy_body = (
            delivered_base.replace(f" <!-- scope-v1={sha_base} -->", "")
        )
        (legacy_dir / "task.md").write_text(legacy_body, encoding="utf-8")
        ro = _run_cli("--feature-dir", str(legacy_dir), "--phase", "verified")
        self.assertEqual(ro.returncode, 0, ro.stderr)
        ro_sha = json.loads(ro.stdout)["scope_sha256"]
        self.assertEqual(ro_sha, sha_base)
        self.assertEqual(_run_cli("--feature-dir", str(legacy_dir), "--phase", "verified", "--receipt").returncode, 2)
        (legacy_dir / "task.md").write_text(
            legacy_body.replace("结算不变；", "结算不变；原稿核实等价 ") .replace(
                "\n\n## 目标与 AC", f" <!-- scope-v1={ro_sha} -->\n\n## 目标与 AC", 1
            ),
            encoding="utf-8",
        )
        self.assertEqual(_run_cli("--feature-dir", str(legacy_dir), "--phase", "verified", "--receipt").returncode, 0)

    def test_unit_coverage_and_detail_evidence_and_conflicts(self):
        root = self.base.parent
        idx = Path("verification/features/README.md")
        ent = idx.with_name("receipt.md")
        (root / idx).parent.mkdir(parents=True, exist_ok=True)
        (root / idx).write_text("[Receipt](receipt.md)\n", encoding="utf-8")
        (root / ent).write_text("Run `python3 receipt.py 2`, expect 18 元.\n", encoding="utf-8")
        biz = root / "src_receipt.py"
        biz.write_text("print('18 元')\n", encoding="utf-8")
        biz_sha = hashlib.sha256(biz.read_bytes()).hexdigest()
        checklist = "\n## 交付清单\n\n```json\n" + json.dumps({"files": {"src_receipt.py": biz_sha}, "env": [{"ac": "AC-01..03", "source": "python3 --version", "expected": "3.x"}]}) + "\n```\n"

        # 1. AC-03: Complex spec missing AC-02 in implementation units (even when T3 verification.md lists AC-01..03 without 仅验收 tag)
        cpx_dir = self.base / "cpx-coverage"
        cpx_dir.mkdir()
        cpx_task_pending = (
            "# 跨模块收据\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 推荐直接按单价乘数量计算\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 `verification.md`。\n\n"
            "## 任务进度\n"
            "- [ ] T1 [AC-01]：计价模块\n- [ ] T2 [AC-03]：文档与展示\n- [ ] T3 [依赖 T1, T2] [AC-01..03]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 未执行 | `{idx}` `{ent}` |\n| AC-01..03 | 未执行 | 待跑 |\n\n- **当前阻塞**：无\n"
        )
        (cpx_dir / "task.md").write_text(cpx_task_pending, encoding="utf-8")

        def make_cpx_spec(t2_write: str, t2_ac: str, extra_ac: str = "") -> str:
            return (
                "# 跨模块收据规格\n\n## 1. 目标、边界与验收标准\n\n"
                "| 编号 | 场景 | 可观察结果 |\n| --- | --- | --- |\n"
                "| AC-01 | 正常购买 2 件 | 输出 18 元 |\n"
                "| AC-02 | 数量为 0 | 拒绝 expected_exit=2 |\n"
                "| AC-03 | 更新业务说明 `docs/verification.md` | 说明含 9 元规则 |\n"
                f"{extra_ac}\n"
                "## 2. 架构取舍、接口契约与单元切分\n\n"
                "| 单元与依赖 | 允许写集 | AC | 验证方式 |\n| --- | --- | --- |\n"
                "| T1 | `src_receipt.py` | AC-01 | `python3 -m unittest` |\n"
                f"| T2 | {t2_write} | {t2_ac} | `python3 -m unittest` |\n"
                "| T3（依赖 T1, T2） | `agent-features/cpx-coverage/verification.md`、`agent-features/cpx-coverage/evidence/**`（及主会话收口 `task.md`、`delivery-receipt.json`） | AC-01..03 | 独立实跑 |\n"
            )

        # AC-02 unassigned to any implementation unit -> rejected in spec-gate!
        (cpx_dir / "spec.md").write_text(make_cpx_spec("`docs/verification.md`", "AC-03"), encoding="utf-8")
        r_miss = _run_cli("--feature-dir", str(cpx_dir), "--phase", "spec-gate")
        self.assertEqual(r_miss.returncode, 2)
        self.assertIn("unassigned_implementation_ac:AC-02", json.loads(r_miss.stderr)["error"])

        # Duplicate AC declaration -> rejected!
        (cpx_dir / "spec.md").write_text(
            make_cpx_spec("`docs/verification.md`", "AC-02、03", extra_ac="| AC-01 | 重复定义 | 冲突 |"),
            encoding="utf-8",
        )
        r_dup_ac = _run_cli("--feature-dir", str(cpx_dir), "--phase", "spec-gate")
        self.assertEqual(r_dup_ac.returncode, 2)
        self.assertIn("duplicate_ac_declaration:AC-01", json.loads(r_dup_ac.stderr)["error"])

        # Unknown AC in unit table -> rejected!
        (cpx_dir / "spec.md").write_text(make_cpx_spec("`docs/verification.md`", "AC-02、03、99"), encoding="utf-8")
        r_unk = _run_cli("--feature-dir", str(cpx_dir), "--phase", "spec-gate")
        self.assertEqual(r_unk.returncode, 2)
        self.assertIn("unknown_ac_reference:AC-99", json.loads(r_unk.stderr)["error"])

        # Business path `docs/verification.md` is NOT treated as verification-only -> assigning AC-02, AC-03 to T2 passes!
        (cpx_dir / "spec.md").write_text(make_cpx_spec("`docs/verification.md`", "AC-02 与 AC-03"), encoding="utf-8")
        r_ok_sg = _run_cli("--feature-dir", str(cpx_dir), "--phase", "spec-gate")
        self.assertEqual(r_ok_sg.returncode, 0, r_ok_sg.stderr)
        cpx_sha = json.loads(r_ok_sg.stdout)["scope_sha256"]

        # 2. AC-04 & AC-05: Complex verification detail coverage, cross-exit-code range summary, counterexample & conflict checks
        cpx_task_ver = (
            f"# 跨模块收据\n\n> **阶段状态**：`verified`\n> **批准记录**：2026-12-14 已批单价 9 元 <!-- scope-v1={cpx_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 `verification.md`。\n\n"
            "## 任务进度\n"
            "- [x] T1 [AC-01]：计价模块\n- [x] T2 [AC-02、03]：校验与文档\n- [x] T3 [依赖 T1, T2] [AC-01..03]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 通过 | `{idx}` `{ent}` |\n"
            "| AC-01..03 | 通过 | 见 `verification.md` |\n\n- **当前阻塞**：无\n" + checklist
        )
        (cpx_dir / "task.md").write_text(cpx_task_ver, encoding="utf-8")

        good_report = (
            "# 跨模块收据验收\n\n> **验收结论状态**：`通过`\n> **写入人**：testing-session-2\n\n"
            "## AC 与反例检查\n\n"
            "| 验收项 / 反例 | 角色与层级 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-01、AC-03 | 独立验收 | `python3 src_receipt.py 2` | 通过 | exit=0，实测：18 元 |\n"
            "| AC-02 | 独立验收 | `python3 src_receipt.py 0` | 通过 | exit=2，实测：invalid_qty |\n"
            "| 反例：负数输入（关联 AC-01） | 独立验收 | `python3 src_receipt.py -1` | 通过 | exit=1，实测：rejected |\n\n"
            "## 分层验证与返修闭环\n首轮曾出现 exit=0 输出 20 元（判失败退回），修复单价为 9 元后复验通过。\n"
        )
        (cpx_dir / "verification.md").write_text(good_report, encoding="utf-8")
        r_ver_ok = _run_cli("--feature-dir", str(cpx_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_ver_ok.returncode, 0, r_ver_ok.stderr)

        issued = (cpx_dir / "delivery-receipt.json").read_bytes()
        # A bare amount in the approved result column also binds, even with a trailing notes column.
        spec_path = cpx_dir / "spec.md"
        original_spec = spec_path.read_text()
        spec_path.write_text(original_spec.replace("| 可观察结果 |", "| 可观察结果 | 备注 |")
                             .replace("| --- | --- | --- |\n", "| --- | --- | --- | --- |\n")
                             .replace("| 输出 18 元 |", "| 18 元 | 固定价格 |")
                             .replace("| 拒绝 expected_exit=2 |", "| 拒绝 expected_exit=2 | 负向 |")
                             .replace("| 说明含 9 元规则 |", "| 说明含 9 元规则 | 文案 |"))
        (cpx_dir / "task.md").write_text(cpx_task_pending)
        bare_scope = json.loads(_run_cli("--feature-dir", str(cpx_dir), "--phase", "spec-gate").stdout)["scope_sha256"]
        (cpx_dir / "task.md").write_text(cpx_task_ver.replace(cpx_sha, bare_scope).replace("已批单价", "Δ [全文] 已批单价"))
        (cpx_dir / "verification.md").write_text(good_report.replace("实测：18 元", "实测：20 元"))
        bare = _run_cli("--feature-dir", str(cpx_dir), "--phase", "verified", "--receipt")
        self.assertEqual(bare.returncode, 2, bare.stdout)
        self.assertEqual(json.loads(bare.stderr)["error"], "ac_result_mismatch:AC-01")
        spec_path.write_text(original_spec)
        (cpx_dir / "task.md").write_text(cpx_task_ver)
        for bad, error in (
            (good_report.replace("实测：18 元", "实测：20 元"), "ac_result_mismatch:AC-01"),
            ("\n".join(line for line in good_report.splitlines() if not line.startswith("| 反例")), "missing_counterexample"),
        ):
            (cpx_dir / "verification.md").write_text(bad)
            rejected = _run_cli("--feature-dir", str(cpx_dir), "--phase", "verified", "--receipt")
            self.assertEqual(rejected.returncode, 2, rejected.stdout)
            self.assertEqual(json.loads(rejected.stderr)["error"], error)
            self.assertEqual((cpx_dir / "delivery-receipt.json").read_bytes(), issued)

        # Partial verification (missing AC-03, even if counterexample mentions AC-03) -> rejected!
        partial_report = good_report.replace("| AC-01、AC-03 |", "| AC-01 |").replace("关联 AC-01", "关联 AC-03")
        (cpx_dir / "verification.md").write_text(partial_report, encoding="utf-8")
        r_part = _run_cli("--feature-dir", str(cpx_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_part.returncode, 2)
        self.assertIn("unverified_ac:AC-03", json.loads(r_part.stderr)["error"])

        # Summary says 通过, but detail row or unnumbered counterexample row is 失败 / 未执行 -> rejected!
        for bad_rep in (
            good_report.replace("| AC-02 | 独立验收 | `python3 src_receipt.py 0` | 通过 |", "| AC-02 | 独立验收 | `python3 src_receipt.py 0` | 失败 |"),
            good_report.replace("| 反例：负数输入（关联 AC-01） | 独立验收 | `python3 src_receipt.py -1` | 通过 |", "| 反例：无编号越权 | 独立验收 | `python3 src_receipt.py -1` | 失败 |"),
        ):
            (cpx_dir / "verification.md").write_text(bad_rep, encoding="utf-8")
            r_conf = _run_cli("--feature-dir", str(cpx_dir), "--phase", "verified", "--receipt")
            self.assertEqual(r_conf.returncode, 2)
            self.assertIn("verification_detail_not_passed", json.loads(r_conf.stderr)["error"])

        # task.md summary vs verification.md status conflict -> rejected!
        (cpx_dir / "verification.md").write_text(good_report, encoding="utf-8")
        (cpx_dir / "task.md").write_text(
            cpx_task_ver.replace("| AC-01..03 | 通过 | 见 `verification.md` |", "| AC-01..02 | 通过 | 见 `verification.md` |\n| AC-03 | 不适用（无环境） | 跳过 |"),
            encoding="utf-8",
        )
        r_sum_conf = _run_cli("--feature-dir", str(cpx_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_sum_conf.returncode, 2)
        self.assertIn("verification_summary_conflict:AC-03", json.loads(r_sum_conf.stderr)["error"])

        # 3. Regular item inline multi-AC coverage & mixed expected_exit rejection
        reg_c_dir = self.base / "reg-coverage"
        reg_c_dir.mkdir()
        reg_p = (
            "# 常规收据核验\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 确认 9 元单价\n\n"
            "## 目标与 AC\n- AC-01 2 件 18 元\n- AC-02 0 件报错 expected_exit=2\n- AC-03 1 件 9 元\n\n"
            "## 任务进度\n- [ ] T1 [AC-01..03]：实现与验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 未执行 | `{idx}` `{ent}` |\n| AC-01..03 | 未执行 | 待跑 |\n\n- **当前阻塞**：无\n"
        )
        (reg_c_dir / "task.md").write_text(reg_p, encoding="utf-8")
        reg_sha = json.loads(_run_cli("--feature-dir", str(reg_c_dir), "--phase", "spec-gate").stdout)["scope_sha256"]

        def make_reg_v(rows_md: str) -> str:
            return (
                f"# 常规收据核验\n\n> **阶段状态**：`verified`\n> **批准记录**：已批 <!-- scope-v1={reg_sha} -->\n\n"
                "## 目标与 AC\n- AC-01 2 件 18 元\n- AC-02 0 件报错 expected_exit=2\n- AC-03 1 件 9 元\n\n"
                "## 任务进度\n- [x] T1 [AC-01..03]：实现与验收\n\n"
                "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
                f"| Feature Map | 通过 | `{idx}` `{ent}` |\n{rows_md}\n\n- **当前阻塞**：无\n" + checklist
            )

        # Missing AC-03 in regular table -> rejected!
        (reg_c_dir / "task.md").write_text(
            make_reg_v("| AC-01 | 通过 | `python3 src_receipt.py 2`，exit=0，实测：18 元 |\n| AC-02 | 通过 | `python3 src_receipt.py 0`，exit=2，实测：err |"),
            encoding="utf-8",
        )
        self.assertIn("unverified_ac:AC-03", json.loads(_run_cli("--feature-dir", str(reg_c_dir), "--phase", "verified", "--receipt").stderr)["error"])

        # Mixing AC-01 (exit=0) and AC-02 (exit=2) on a single inline row -> rejected!
        (reg_c_dir / "task.md").write_text(
            make_reg_v("| AC-01、AC-02 | 通过 | `python3 src_receipt.py 2`，exit=0，实测：18 元 |\n| AC-03 | 通过 | `python3 src_receipt.py 1`，exit=0，实测：9 元 |"),
            encoding="utf-8",
        )
        self.assertEqual(_run_cli("--feature-dir", str(reg_c_dir), "--phase", "verified", "--receipt").returncode, 2)

        # Distinct amounts need separate observations even when both commands exit 0.
        (reg_c_dir / "task.md").write_text(
            make_reg_v(
                "| AC-01 | 通过 | `python3 src_receipt.py 2`，exit=0，实测：18 元 |\n"
                "| AC-03 | 通过 | `python3 src_receipt.py 1`，exit=0，实测：9 元 |\n"
                "| AC-02 | 通过 | `python3 src_receipt.py 0`，exit=2，实测：err |\n"
                "| 反例：超界输入 | 通过 | `python3 src_receipt.py 99999`，exit=1，实测：limit |"
            ),
            encoding="utf-8",
        )
        r_reg_ok = _run_cli("--feature-dir", str(reg_c_dir), "--phase", "verified", "--receipt")
        self.assertEqual(r_reg_ok.returncode, 0, r_reg_ok.stderr)

    def test_wild_markdown_semantic_tables_and_check_scope(self):
        root = self.base.parent
        idx = "verification/features/README.md"
        ent = "verification/features/wild.md"
        (root / idx).parent.mkdir(parents=True, exist_ok=True)
        (root / idx).write_text("[Wild](wild.md)\n", encoding="utf-8")
        (root / ent).write_text("Run `python3 wild_app.py 2`, expect 18 元.\n", encoding="utf-8")
        app = root / "wild_app.py"
        app.write_text("print('18 元')\n", encoding="utf-8")
        app_sha = hashlib.sha256(app.read_bytes()).hexdigest()
        checklist = "\n## 交付清单\n\n```json\n" + json.dumps({"files": {"wild_app.py": app_sha}, "env": []}) + "\n```\n"

        # 1. Wild complex spec: multi-AC intro bullets, col-0 title/Delta/F-prefix/numbers, ### 必测反例 sub-table, ## 2. Delta | AC | table, and 3-col unit table without AC header
        wdir = self.base / "wild-cpx"
        wdir.mkdir()
        wild_spec = (
            "# 野生规格兼容\n\n## 1. 目标、边界与验收标准\n\n"
            "- **AC-01 / AC-03 · 公共写保护**：表前多 AC 主题导读不得抢占正式表格声明。\n\n"
            "| 验收 | 放行条件 |\n| --- | --- |\n"
            "| AC-01 状态与命令 | 2 件输出 18 元 |\n"
            "| AC-02（`Δ1`） | 0 件拒绝 expected_exit=2 |\n"
            "| F-01 补给，AC-03 | 1 件输出 9 元 |\n"
            "| AC-04 - 1 件 48 文件上限 | 含 T7 安全反例与边界核验 |\n\n"
            "### 必测反例\n\n"
            "| 反例映射 | 注入方式 |\n| --- | --- |\n"
            "| AC-01 绕过接口 | 伪造参数不得被当成重复 AC 声明 |\n\n"
            "## 2. 架构取舍、接口契约与单元切分\n\n"
            "| AC | 差量触发条件 | 可观察结果 |\n| --- | --- | --- |\n"
            "| AC-05 | `Δ2` 附加差量表 | 输出 ok |\n\n"
            "| 单元与依赖 | 允许写入 | 完成条件与验证 |\n| --- | --- | --- |\n"
            "| T1 | `wild_app.py` | `AC-01..05`：完整实现与自验 |\n"
            "| T2（依赖 T1） | `verification.md`、`task.md` | `AC-01..05`：独立验收 |\n"
        )
        (wdir / "spec.md").write_text(wild_spec, encoding="utf-8")
        wild_task_pending = (
            "# 野生规格兼容\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 `verification.md`。\n\n"
            "## 任务进度\n- [ ] T1：实现\n- [ ] T2 [依赖 T1]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 未执行 | `{idx}` `{ent}` |\n| AC-01..05 | 未执行 | 待跑 |\n\n- **当前阻塞**：待批准\n"
        )
        (wdir / "task.md").write_text(wild_task_pending, encoding="utf-8")
        sg = _run_cli("--feature-dir", str(wdir), "--phase", "spec-gate")
        self.assertEqual(sg.returncode, 0, sg.stderr)
        sg_data = json.loads(sg.stdout)
        self.assertEqual(set(sg_data["ac_sha256"]), {"AC-01", "AC-02", "AC-03", "AC-04", "AC-05"})
        w_sha = sg_data["scope_sha256"]

        # P1-1: Mutating ## 2. Delta | AC | table MUST change scope_sha256!
        (wdir / "spec.md").write_text(wild_spec.replace("输出 ok", "输出 tampered"), encoding="utf-8")
        sg_mut = json.loads(_run_cli("--feature-dir", str(wdir), "--phase", "spec-gate").stdout)
        self.assertNotEqual(sg_mut["scope_sha256"], w_sha)
        (wdir / "spec.md").write_text(wild_spec, encoding="utf-8")

        # Still enforces AC-03 unassigned_implementation_ac when AC-05 is omitted from T1!
        (wdir / "spec.md").write_text(wild_spec.replace("`AC-01..05`：完整实现", "`AC-01..04`：未覆盖第五项"), encoding="utf-8")
        r_unassigned = _run_cli("--feature-dir", str(wdir), "--phase", "spec-gate")
        self.assertEqual(r_unassigned.returncode, 2)
        self.assertIn("unassigned_implementation_ac:AC-05", json.loads(r_unassigned.stderr)["error"])
        (wdir / "spec.md").write_text(wild_spec, encoding="utf-8")

        # 2. --check-scope works in ready_to_implement / blocked / pending_req_approval without inline python hacks
        impl_task = (
            f"# 野生规格兼容\n\n> **阶段状态**：`ready_to_implement`\n> **批准记录**：2026-12-15 已批 <!-- scope-v1={w_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 `verification.md`。\n\n"
            "## 任务进度\n- [ ] T1：实现\n- [ ] T2 [依赖 T1]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 未执行 | `{idx}` `{ent}` |\n| AC-01..05 | 未执行 | 实施中 |\n\n- **当前阻塞**：无\n"
        )
        (wdir / "task.md").write_text(impl_task, encoding="utf-8")
        cs_ok = _run_cli("--check-scope", "--feature-dir", str(wdir))
        self.assertEqual(cs_ok.returncode, 0, cs_ok.stderr)
        cs_json = json.loads(cs_ok.stdout)
        self.assertEqual(cs_json["scope_sha256"], w_sha)
        self.assertTrue(cs_json["scope_matches_approval"])

        (wdir / "spec.md").write_text(wild_spec.replace("18 元", "20 元"), encoding="utf-8")
        cs_bad = _run_cli("--check-scope", "--feature-dir", str(wdir))
        self.assertEqual(cs_bad.returncode, 2)
        self.assertIn("approval_scope_mismatch", json.loads(cs_bad.stderr)["error"])
        (wdir / "spec.md").write_text(wild_spec, encoding="utf-8")

        # 3. Semantic 3~6 col verification.md tables, bold **通过**, AC-04（含反例） coverage, and P1-2 anti-bypass checks
        ver_task = (
            f"# 野生规格兼容\n\n> **阶段状态**：`verified`\n> **批准记录**：2026-12-15 已批 <!-- scope-v1={w_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 `verification.md`。\n\n"
            "## 任务进度\n- [x] T1：实现\n- [x] T2 [依赖 T1]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 通过 | `{idx}` `{ent}` |\n| AC-01..05 | 通过 | 见 `verification.md` |\n\n- **当前阻塞**：无\n" + checklist
        )
        (wdir / "task.md").write_text(ver_task, encoding="utf-8")

        wild_verif = (
            "# 独立验收报告\n\n> **验收结论状态**：`通过`\n\n"
            "## 基线门禁汇总\n\n"
            "| 检查项 | 执行命令 | 退出码 | 结果摘要 | 状态 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| 类型检查 | `python3 -m py_compile wild_app.py` | `0` | 0 错误、0 警告 | **通过** |\n\n"
            "## AC 逐项核验（6 列含预期列 + 3 列合并表）\n\n"
            "| AC | 验收结论 | 独立执行命令 | 预期结果 | 实测结果摘要 | 关键核验依据 |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| **AC-01** | **通过** | `python3 wild_app.py 2` | 输出 18 元 | exit=0，实测：18 元 | 主路径 |\n"
            "| **AC-03** | **通过** | `python3 wild_app.py 1` | 输出 9 元 | exit=0，实测：9 元 | 单件 |\n"
            "| **AC-02** | **通过** | `python3 wild_app.py 0` | exit=2 拒绝 | exit=2，实测：invalid | 零值 |\n"
            "| **AC-04（含 T7 安全反例与边界）** | **通过** | `python3 wild_app.py 1` | 9 元 | exit=0，实测：9 元 | 含反例字样仍覆盖 AC-04 |\n"
            "| 反例：独立负数探针 | **通过** | `python3 wild_app.py -1` | 非零拒绝 | exit=1，实测：neg | 纯反例 |\n\n"
            "| 验收项 | 验证方式与关键实测结果 | 状态 |\n"
            "| --- | --- | --- |\n"
            "| **AC-05** | 执行 `python3 wild_app.py --delta`，exit=0，实测：ok | **通过** |\n"
        )
        (wdir / "verification.md").write_text(wild_verif, encoding="utf-8")
        rv_ok = _run_cli("--feature-dir", str(wdir), "--phase", "verified", "--receipt")
        self.assertEqual(rv_ok.returncode, 0, rv_ok.stderr)

        grouped = wild_verif.replace("| **AC-01** |", "| **AC-01、AC-03** |")
        (wdir / "verification.md").write_text("\n".join(l for l in grouped.splitlines() if not l.startswith("| **AC-03**")))
        mixed = _run_cli("--feature-dir", str(wdir), "--phase", "verified", "--receipt")
        self.assertEqual(mixed.returncode, 2, mixed.stdout)
        self.assertEqual(json.loads(mixed.stderr)["error"], "ac_result_mismatch:AC-03")

        # Anti-bypass A: Preceding non-AC command table hides a 失败 row -> MUST reject!
        (wdir / "verification.md").write_text(
            wild_verif.replace("| 0 错误、0 警告 | **通过** |", "| 1 错误 | 失败 |"), encoding="utf-8"
        )
        rv_hide = _run_cli("--feature-dir", str(wdir), "--phase", "verified", "--receipt")
        self.assertEqual(rv_hide.returncode, 2)
        self.assertIn("verification_detail_not_passed", json.loads(rv_hide.stderr)["error"])

        # Anti-bypass B: 6-col table puts 实测：18 元 in 预期结果 column while actual evidence column lacks observed value -> MUST reject!
        (wdir / "verification.md").write_text(
            wild_verif.replace("| 输出 18 元 | exit=0，实测：18 元 |", "| 实测：18 元 | exit=0 |"), encoding="utf-8"
        )
        rv_exp_spoof = _run_cli("--feature-dir", str(wdir), "--phase", "verified", "--receipt")
        self.assertEqual(rv_exp_spoof.returncode, 2)
        self.assertIn("invalid_ac_evidence", json.loads(rv_exp_spoof.stderr)["error"])

        # Anti-bypass C: 3-col table spoofs exit=0，实测：ok inside backticked command args without post-command output -> MUST reject!
        (wdir / "verification.md").write_text(
            wild_verif.replace(
                "执行 `python3 wild_app.py --delta`，exit=0，实测：ok",
                "`python3 wild_app.py --fake 'exit=0，实测：ok'`",
            ),
            encoding="utf-8",
        )
        rv_cmd_spoof = _run_cli("--feature-dir", str(wdir), "--phase", "verified", "--receipt")
        self.assertEqual(rv_cmd_spoof.returncode, 2)
        self.assertIn("invalid_ac_evidence:AC-05", json.loads(rv_cmd_spoof.stderr)["error"])

        # 4. Nested bold+backtick list declaration & ## 3. 验收标准 fallback when ## 1. has no AC
        fb_dir = self.base / "wild-fallback"
        fb_dir.mkdir()
        (fb_dir / "spec.md").write_text(
            "# 章节回退规格\n\n## 1. 背景与非目标\n仅说明背景。\n\n"
            "## 2. 单元切分\n\n| 单元 | 允许写集 | AC |\n| --- | --- | --- |\n| T1 | `wild_app.py` | AC-01 |\n\n"
            "## 3. 验收标准\n\n1. **`AC-01`（外粗内码声明）**：运行输出 18 元。\n",
            encoding="utf-8",
        )
        (fb_dir / "task.md").write_text(
            "# 章节回退\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 目标与 AC\n见 [spec.md](spec.md)。\n\n## 任务进度\n- [ ] T1：实现\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（夹具） | 夹具 |\n| AC-01 | 未执行 | 待跑 |\n\n- **当前阻塞**：待批\n",
            encoding="utf-8",
        )
        fb_sg = _run_cli("--feature-dir", str(fb_dir), "--phase", "spec-gate")
        self.assertEqual(fb_sg.returncode, 0, fb_sg.stderr)
        self.assertEqual(list(json.loads(fb_sg.stdout)["ac_sha256"]), ["AC-01"])

    def test_check_scope_hygiene_warnings_and_duplicate_verification_rejection(self):
        root = self.base.parent
        idx = "verification/features/README.md"
        ent = "verification/features/hygiene.md"
        (root / idx).parent.mkdir(parents=True, exist_ok=True)
        (root / idx).write_text("[Hygiene](hygiene.md)\n", encoding="utf-8")
        (root / ent).write_text("# Hygiene\n`python3 app.py`\n", encoding="utf-8")
        app = root / "app.py"
        app.write_text("print('ok')\n", encoding="utf-8")
        app_sha = hashlib.sha256(app.read_bytes()).hexdigest()

        hdir = self.base / "hygiene-check"
        hdir.mkdir(parents=True)
        (hdir / "spec.md").write_text(
            "# Hygiene Check\n\n"
            "## 1. 目标、边界与验收标准\n"
            "- AC-01 入口 A 返回 ok\n"
            "- AC-02 入口 B 返回 ok\n"
            "- AC-03 外部真实环境联调\n\n"
            "## 2. 架构取舍、接口契约与单元切分\n\n"
            "| 单元 | 允许写集 | AC |\n"
            "| --- | --- | --- |\n"
            "| T1 | `app.py` | AC-01 |\n"
            "| T2 | `app.py` | AC-02 |\n"
            "| T3 | `app.py` | AC-03 |\n"
            "| T4 | `app.py` | AC-02 |\n"
            "| T5 | `verification.md` | AC-01..03 |\n",
            encoding="utf-8",
        )
        (hdir / "task.md").write_text(
            "# Hygiene Check\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
            "## 任务进度\n"
            "- [ ] T1 [AC-01]：实现 A\n"
            "- [ ] T2 [AC-02]：实现 B\n"
            "- [ ] T3 [依赖 T1] [AC-03]：真实联调\n"
            "- [ ] T4 [依赖 T3] [AC-02]：封装\n"
            "- [ ] T5 [依赖 T1、T2] [AC-01..03]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 未执行 | `{idx}` `{ent}` |\n| AC-01..03 | 未执行 | 待测 |\n\n- **当前阻塞**：无\n",
            encoding="utf-8",
        )
        h_sha = json.loads(_run_cli("--feature-dir", str(hdir), "--phase", "spec-gate").stdout)["scope_sha256"]

        # 1. Negative control: normal orthogonal parallel progress (T1 [x], T2 [ ], T5 [依赖 T1、T2] [ ]) -> zero warnings
        (hdir / "task.md").write_text(
            f"# Hygiene Check\n\n> **阶段状态**：`ready_to_implement`\n"
            f"> **批准记录**：2026-12-16 已批 <!-- scope-v1={h_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
            "## 任务进度\n"
            "- [x] T1 [AC-01]：实现 A\n"
            "- [ ] T2 [AC-02]：实现 B\n"
            "- [ ] T3 [依赖 T1] [AC-03]：真实联调\n"
            "- [ ] T4 [依赖 T3] [AC-02]：封装\n"
            "- [ ] T5 [依赖 T1、T2] [AC-01..03]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 未执行 | `{idx}` `{ent}` |\n| AC-01..03 | 未执行 | 实施中 |\n\n- **当前阻塞**：无\n",
            encoding="utf-8",
        )
        cs_clean = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_clean.returncode, 0, cs_clean.stderr)
        self.assertNotIn("warnings", json.loads(cs_clean.stdout))

        # 2. Blocked state with dependency inversion (T4 [x] depends on T3 [ ]), dual verification tables,
        #    duplicate status header, and unformatted 通过 row (while 阻塞 row must NOT trigger format risk)
        blocked_task = (
            f"# Hygiene Check\n\n> **阶段状态**：`blocked`\n"
            f"> **批准记录**：2026-12-16 已批 <!-- scope-v1={h_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
            "## 任务进度\n"
            "- [x] T1 [AC-01]：实现 A\n"
            "- [x] T2 [AC-02]：实现 B\n"
            "- [ ] T3 [依赖 T1] [AC-03]：真实联调\n"
            "- [x] T4 [依赖 T3] [AC-02]：封装\n"
            "- [ ] T5 [依赖 T1、T2] [AC-01..03]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 通过 | `{idx}` `{ent}` |\n| AC-01..03 | 阻塞 | 缺外部凭据 |\n\n- **当前阻塞**：缺外部凭据\n"
        )
        (hdir / "task.md").write_text(blocked_task, encoding="utf-8")
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`阻塞`\n\n"
            "## AC 与反例检查\n\n"
            "| 验收项 / 反例 | 角色 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-01 | 独立验收 | 人工核对界面 | 通过 | exit=0，看起来没问题 |\n"
            "| AC-02 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| AC-03 | 独立验收 | 外部真实联调 | 阻塞 | 缺凭据未执行 |\n\n"
            "## 历史验收\n\n# 旧版验收\n\n> **验收结论状态**：`阻塞`\n\n"
            "| 验收项 / 反例 | 角色 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-01 | 独立验收 | `python3 app.py` | 阻塞 | 未执行 |\n"
            "| AC-02 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n",
            encoding="utf-8",
        )
        cs_warn = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_warn.returncode, 0, cs_warn.stderr)
        warns = json.loads(cs_warn.stdout)["warnings"]
        self.assertIn("task_dependency_inversion:T4:T3", warns)
        self.assertIn("verification_duplicate_status_header", warns)
        self.assertIn("verification_duplicate_ac_row:AC-01,AC-02", warns)
        self.assertIn("verification_evidence_format_risk:AC-01", warns)
        self.assertFalse(any("AC-03" in w for w in warns))

        # 2b. Internal feature (Feature Map: 不适用) suppresses verification_evidence_format_risk
        (hdir / "task.md").write_text(
            blocked_task.replace(
                f"| Feature Map | 通过 | `{idx}` `{ent}` |",
                "| Feature Map | 不适用（纯内部重构） | 无外部入口 |",
            ),
            encoding="utf-8",
        )
        cs_internal = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_internal.returncode, 0, cs_internal.stderr)
        self.assertFalse(
            any(w.startswith("verification_evidence_format_risk:") for w in json.loads(cs_internal.stdout).get("warnings", []))
        )

        # 2c. P1: Draft verification.md with malformed AC range (AC-03..01) must NOT abort --check-scope
        #     and must preserve warnings from valid rows, while --phase verified still hard-fails it!
        (hdir / "task.md").write_text(blocked_task, encoding="utf-8")
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`阻塞`\n\n"
            "## AC 与反例检查\n\n"
            "| 验收项 / 反例 | 角色 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-03..01 | 独立验收 | 草稿笔误 | 阻塞 | 未执行 |\n"
            "| AC-01 | 独立验收 | 人工核对界面 | 通过 | exit=0，看起来没问题 |\n"
            "| AC-02 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n\n"
            "## 旧基线\n\n"
            "| 验收项 / 反例 | 角色 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-02 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n",
            encoding="utf-8",
        )
        cs_draft = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_draft.returncode, 0, cs_draft.stderr)
        draft_warns = json.loads(cs_draft.stdout)["warnings"]
        self.assertIn("task_dependency_inversion:T4:T3", draft_warns)
        self.assertIn("verification_duplicate_ac_row:AC-02", draft_warns)
        self.assertIn("verification_evidence_format_risk:AC-01", draft_warns)

        # 2d. P2: Dependency regex handles no-space `[依赖T3]` and ignores negated `[不依赖 T3]`
        (hdir / "verification.md").unlink()
        (hdir / "task.md").write_text(
            blocked_task.replace("- [x] T4 [依赖 T3]", "- [x] T4 [依赖T3]"),
            encoding="utf-8",
        )
        cs_nospace = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_nospace.returncode, 0, cs_nospace.stderr)
        self.assertIn("task_dependency_inversion:T4:T3", json.loads(cs_nospace.stdout).get("warnings", []))

        (hdir / "task.md").write_text(
            blocked_task.replace("- [x] T4 [依赖 T3]", "- [x] T4 [不依赖 T3]"),
            encoding="utf-8",
        )
        cs_neg = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_neg.returncode, 0, cs_neg.stderr)
        self.assertNotIn("warnings", json.loads(cs_neg.stdout))

        (hdir / "task.md").write_text(
            blocked_task.replace("- [x] T4 [依赖 T3]", "- [x] T4 [依赖T1，不依赖T3]"),
            encoding="utf-8",
        )
        cs_mixed = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_mixed.returncode, 0, cs_mixed.stderr)
        self.assertNotIn("warnings", json.loads(cs_mixed.stdout))

        # 2e. Legacy pre-3.4 feature (no scope-v1) and verified state suppress verification_evidence_format_risk
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`通过`\n\n## AC 检查\n\n"
            "| 验收项 / 反例 | 角色 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-01 | 独立验收 | 人工核对界面 | 通过 | exit=0，看起来没问题 |\n",
            encoding="utf-8",
        )
        (hdir / "task.md").write_text(
            blocked_task.replace(f" <!-- scope-v1={h_sha} -->", "").replace("- [x] T4 [依赖 T3]", "- [ ] T4 [依赖 T3]"),
            encoding="utf-8",
        )
        cs_legacy = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_legacy.returncode, 0, cs_legacy.stderr)
        self.assertNotIn("warnings", json.loads(cs_legacy.stdout))

        (hdir / "task.md").write_text(
            blocked_task.replace("`blocked`", "`verified`").replace("- [ ] T", "- [x] T"),
            encoding="utf-8",
        )
        cs_ver_state = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_ver_state.returncode, 0, cs_ver_state.stderr)
        self.assertNotIn("warnings", json.loads(cs_ver_state.stdout))

        # 3. Verified phase rejects duplicate status header, missing status header (keeps original error),
        #    invalid AC range, and duplicate passing AC tables, while allowing clean single table
        checklist = (
            '\n## 交付清单\n\n```json\n'
            f'{{"files": {{"app.py": "{app_sha}"}}, "env": []}}\n'
            '```\n'
        )
        ver_task = (
            f"# Hygiene Check\n\n> **阶段状态**：`verified`\n"
            f"> **批准记录**：2026-12-16 已批 <!-- scope-v1={h_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
            "## 任务进度\n"
            "- [x] T1 [AC-01]：实现 A\n- [x] T2 [AC-02]：实现 B\n"
            "- [x] T3 [依赖 T1] [AC-03]：真实联调\n- [x] T4 [依赖 T3] [AC-02]：封装\n"
            "- [x] T5 [依赖 T1、T2] [AC-01..03]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            f"| Feature Map | 通过 | `{idx}` `{ent}` |\n| AC-01..03 | 通过 | 见 `verification.md` |\n\n"
            "- **当前阻塞**：无\n" + checklist
        )
        (hdir / "task.md").write_text(ver_task, encoding="utf-8")

        pass_table = (
            "| 验收项 / 反例 | 角色 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-01 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| AC-02 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| AC-03 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| 反例：失败探针 | 独立验收 | `python3 app.py --invalid` | 通过 | exit=2，实测：invalid |\n"
        )
        # 3a. P3: Missing status header keeps verification_not_passed:missing (not duplicate_verification_status_header)
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n## AC 检查\n\n" + pass_table,
            encoding="utf-8",
        )
        r_miss_hdr = _run_cli("--feature-dir", str(hdir), "--phase", "verified")
        self.assertEqual(r_miss_hdr.returncode, 2)
        self.assertEqual(json.loads(r_miss_hdr.stderr)["error"], "verification_not_passed:missing")

        # 3b. Invalid AC range in verified phase still fails strictly with invalid_ac_range
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`通过`\n\n## AC 检查\n\n"
            + pass_table.replace("| AC-03 |", "| AC-03..01 |"),
            encoding="utf-8",
        )
        r_bad_rng = _run_cli("--feature-dir", str(hdir), "--phase", "verified")
        self.assertEqual(r_bad_rng.returncode, 2)
        self.assertIn("invalid_ac_range:AC-03..01", json.loads(r_bad_rng.stderr)["error"])

        # 3c. Duplicate status header -> rejected
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`通过`\n\n## AC 检查\n\n"
            + pass_table
            + "\n## 历史验收\n\n> **验收结论状态**：`阻塞`\n",
            encoding="utf-8",
        )
        r_dup_hdr = _run_cli("--feature-dir", str(hdir), "--phase", "verified")
        self.assertEqual(r_dup_hdr.returncode, 2)
        self.assertEqual(json.loads(r_dup_hdr.stderr)["error"], "duplicate_verification_status_header")

        # 3d. Single status header, but duplicate passing AC rows (appended old baseline table) -> rejected
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`通过`\n\n## AC 检查\n\n"
            + pass_table
            + "\n## 历史验收\n\n"
            + pass_table,
            encoding="utf-8",
        )
        r_dup_ac = _run_cli("--feature-dir", str(hdir), "--phase", "verified")
        self.assertEqual(r_dup_ac.returncode, 2)
        self.assertEqual(json.loads(r_dup_ac.stderr)["error"], "duplicate_verification_ac_row:AC-01,AC-02,AC-03")

        # 3e0. Same-table multi-subrow breakdown for one AC (e.g. AC-03 macOS + AC-03 Linux) -> MUST pass both scope and verified!
        subrow_table = (
            "| 验收项 / 反例 | 角色 | 实际命令或操作 | 状态 | 真实输出与证据 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| AC-01 工程 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| AC-01 回归 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| AC-02 | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| AC-03 macOS | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| AC-03 Linux | 独立验收 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| 反例：失败探针 | 独立验收 | `python3 app.py --invalid` | 通过 | exit=2，实测：invalid |\n"
        )
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`通过`\n\n## AC 检查\n\n" + subrow_table,
            encoding="utf-8",
        )
        cs_subrow = _run_cli("--check-scope", "--feature-dir", str(hdir))
        self.assertEqual(cs_subrow.returncode, 0, cs_subrow.stderr)
        self.assertNotIn("warnings", json.loads(cs_subrow.stdout))
        r_subrow = _run_cli("--feature-dir", str(hdir), "--phase", "verified")
        self.assertEqual(r_subrow.returncode, 0, r_subrow.stderr)

        # 3e. Single status header with clean single table -> passes
        (hdir / "verification.md").write_text(
            "# Hygiene 验收\n\n> **验收结论状态**：`通过`\n\n## AC 检查\n\n" + pass_table,
            encoding="utf-8",
        )
        r_ok = _run_cli("--feature-dir", str(hdir), "--phase", "verified", "--receipt")
        self.assertEqual(r_ok.returncode, 0, r_ok.stderr)

    def test_scope_v1_compat_and_outside_section1_anchor_or_ac_blocking(self):
        root = self.base.parent
        fdir = self.base / "sec1-guard"
        fdir.mkdir(parents=True)
        (root / "mod.py").write_text("print('ok')\n", encoding="utf-8")
        base_spec = (
            "# 原始标题\n\n"
            "## 1. 目标、边界与验收标准\n\n"
            "- **原始痛点**：旧接口遗漏边界。\n"
            "- **本次必达**：统一入口并锁定红线。\n"
            "- **禁切红线**：绝不改写历史 SQL。\n\n"
            "| AC | 场景 | 可观察结果 |\n| --- | --- | --- |\n"
            "| AC-01 | 正常执行 | 输出 ok |\n"
            "| AC-02 | 非法输入 | 拒绝 expected_exit=2 |\n\n"
            "## 2. 架构取舍、接口契约与单元切分\n\n"
            "**方案、数据流与禁止项**：内部辅助函数可重构。\n\n"
            "| 单元与依赖 | 允许写集 | AC | 验证方式 |\n| --- | --- | --- |\n"
            "| T1 | `mod.py` | AC-01、AC-02 | `python3 mod.py` |\n"
            "| T2（依赖 T1） | `verification.md` | AC-01..02 | 独立实跑 |\n"
        )
        task_sg = (
            "# 原始标题\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
            "## 任务进度\n- [ ] T1 [AC-01、AC-02]：实现\n- [ ] T2 [依赖 T1] [AC-01..02]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（内部单测） | 单测 |\n| AC-01..02 | 未执行 | 待测 |\n\n- **当前阻塞**：无\n"
        )
        (fdir / "spec.md").write_text(base_spec, encoding="utf-8")
        (fdir / "task.md").write_text(task_sg, encoding="utf-8")
        sg = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(sg.returncode, 0, sg.stderr)
        sha = json.loads(sg.stdout)["scope_sha256"]

        task_impl = task_sg.replace("`pending_approval`", "`ready_to_implement`").replace("待确认", f"已批 <!-- scope-v1={sha} -->")
        (fdir / "task.md").write_text(task_impl, encoding="utf-8")

        # C1: internal optimization in §2 does NOT break scope-v1
        (fdir / "spec.md").write_text(base_spec.replace("内部辅助函数可重构", "抽取内部纯函数优化"), encoding="utf-8")
        c1 = _run_cli("--check-scope", "--feature-dir", str(fdir))
        self.assertEqual(c1.returncode, 0, c1.stderr)
        self.assertTrue(json.loads(c1.stdout)["scope_matches_approval"])

        # C5: editing H1 title before ## 1. does NOT break scope-v1
        (fdir / "spec.md").write_text(base_spec.replace("# 原始标题", "# 修订后标题"), encoding="utf-8")
        c5 = _run_cli("--check-scope", "--feature-dir", str(fdir))
        self.assertEqual(c5.returncode, 0, c5.stderr)
        self.assertTrue(json.loads(c5.stdout)["scope_matches_approval"])

        # C2 / C3 / C4 / pre: moving 禁切红线 outside ## 1. MUST fail spec-gate (exit=2) and warn non-blockingly in --check-scope (exit=0)
        no_redline_s1 = base_spec.replace("- **禁切红线**：绝不改写历史 SQL。\n", "")
        moved_cases = [
            ("pre", "- **禁切红线**：绝不改写历史 SQL。\n\n" + no_redline_s1),
            ("sec0", no_redline_s1.replace("## 1.", "## 0. 前置\n\n- **禁切红线**：绝不改写历史 SQL。\n\n## 1.")),
            ("sec2", no_redline_s1 + "\n- **禁切红线**：绝不改写历史 SQL。\n"),
            ("sec3", no_redline_s1 + "\n## 3. 附录\n\n- **禁切红线**：绝不改写历史 SQL。\n"),
            ("blockquote_pre", "> **禁切红线**：绝不改写历史 SQL。\n\n" + no_redline_s1),
            ("blockquote_sec3", no_redline_s1 + "\n## 3. 附录\n\n> > **禁切红线**：绝不改写历史 SQL。\n"),
        ]
        for label, bad_spec in moved_cases:
            with self.subTest(moved=label):
                (fdir / "spec.md").write_text(bad_spec, encoding="utf-8")
                (fdir / "task.md").write_text(task_sg, encoding="utf-8")
                r_sg = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
                self.assertEqual(r_sg.returncode, 2, r_sg.stdout)
                self.assertEqual(json.loads(r_sg.stderr)["error"], "goal_anchor_outside_section1")
                # In --check-scope (e.g. legacy archived item), non-blocking warning and exit=0!
                r_cs = _run_cli("--check-scope", "--feature-dir", str(fdir))
                self.assertEqual(r_cs.returncode, 0, r_cs.stderr)
                self.assertIn("goal_anchor_outside_section1", json.loads(r_cs.stdout).get("warnings", []))

        # Standalone AC declared in ## 3. (when ## 1. already has ACs) MUST fail spec-gate (exit=2) and warn in --check-scope
        ac_out_spec = base_spec + "\n## 3. 补充验收\n\n- AC-03：偷偷塞在第三节的验收标准\n"
        (fdir / "spec.md").write_text(ac_out_spec, encoding="utf-8")
        (fdir / "task.md").write_text(task_sg, encoding="utf-8")
        r_ac_sg = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(r_ac_sg.returncode, 2)
        self.assertEqual(json.loads(r_ac_sg.stderr)["error"], "ac_outside_section1")
        r_ac_cs = _run_cli("--check-scope", "--feature-dir", str(fdir))
        self.assertEqual(r_ac_cs.returncode, 0, r_ac_cs.stderr)
        self.assertIn("ac_outside_section1", json.loads(r_ac_cs.stdout).get("warnings", []))

    def test_verified_receipt_since_filters_untracked_delete_only_and_readonly_loop(self):
        root = self.base.parent
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.email", "dev@example.com"], cwd=root, check=True)
        subprocess.run(["git", "config", "user.name", "Dev"], cwd=root, check=True)
        (root / "base.py").write_text("x = 1\n", encoding="utf-8")
        (root / "obsolete.py").write_text("old = True\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=root, check=True)
        base_rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

        fdir = self.base / "auto-receipt"
        fdir.mkdir()
        snap = self.base / "before.snap.json"
        self.assertEqual(
            _run_cli("--write-snapshot", str(snap), "--repo-root", str(root), "--feature-dir", str(fdir)).returncode,
            0,
        )

        # Create 25 changed files and stage/commit them; also add OS junk & sibling feature noise
        created = []
        for i in range(25):
            fp = root / "pkg" / f"mod_{i:02d}.py"
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(f"VAL = {i}\n", encoding="utf-8")
            created.append(fp)
        subprocess.run(["git", "add", "pkg/"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "add pkg"], cwd=root, check=True)
        (root / ".DS_Store").write_bytes(b"junk")
        (root / "pkg/Thumbs.db").write_bytes(b"junk")
        sibling = self.base / "other-feature"
        sibling.mkdir()
        (sibling / "task.md").write_text("# sibling\n", encoding="utf-8")

        pending = _valid_regular_task(
            state="pending_approval",
            approval="待确认",
            tasks="- [ ] T1：批量实现与验收",
            ac_line="- AC-01 批量模块正常输出 ok",
        )
        (fdir / "task.md").write_text(pending, encoding="utf-8")
        sha = json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "spec-gate").stdout)["scope_sha256"]

        ver_base = _valid_regular_task(
            state="verified",
            approval=f"2026-12-21 已批 <!-- scope-v1={sha} -->",
            tasks="- [x] T1：批量实现与验收",
            include_confirm_section=False,
            ac_line="- AC-01 批量模块正常输出 ok",
            table_rows="| AC-01 | 通过 | `python3 pkg/mod_00.py`，exit=0，实测：ok |\n| 反例 | 通过 | `python3 -c 'exit(2)'`，exit=2，实测：err |",
        )
        empty_files_task = ver_base + '\n## 交付清单\n\n```json\n{"files": {}, "env": []}\n```\n'
        (fdir / "task.md").write_text(empty_files_task, encoding="utf-8")

        # Without receipt and without --since, empty files MUST still fail!
        r_no_rec = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_no_rec.returncode, 2)
        self.assertEqual(json.loads(r_no_rec.stderr)["error"], "empty_checklist_files")

        # P0-3: untracked file outside feature dir MUST be rejected (not silently absorbed!)
        rogue = root / "rogue_untracked.tmp"
        rogue.write_text("oops\n", encoding="utf-8")
        r_rogue = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since-rev", base_rev)
        self.assertEqual(r_rogue.returncode, 2, r_rogue.stdout)
        self.assertEqual(json.loads(r_rogue.stderr)["error"], "untracked_files_outside_feature:rogue_untracked.tmp")
        rogue.unlink()

        # Sign via --since-rev <base_rev> with files: {} -> exit=0, OS junk & sibling excluded, all 25 files hashed!
        r_rev = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since-rev", base_rev)
        self.assertEqual(r_rev.returncode, 0, r_rev.stderr)
        rec = json.loads((fdir / "delivery-receipt.json").read_text("utf-8"))
        for fp in created:
            rel = fp.relative_to(root).as_posix()
            self.assertEqual(rec["sha256"].get(rel), hashlib.sha256(fp.read_bytes()).hexdigest())
        self.assertNotIn(".DS_Store", rec["sha256"])
        self.assertNotIn("pkg/Thumbs.db", rec["sha256"])
        self.assertNotIn("agent-features/other-feature/task.md", rec["sha256"])

        # P0-2 full loop: --check-ownership exit=0 -> plain --phase verified exit=0 -> tamper file -> exit=2!
        self.assertEqual(_run_cli("--check-ownership", "--feature-dir", str(fdir)).returncode, 0)
        r_plain_ok = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_plain_ok.returncode, 0, r_plain_ok.stderr)

        (root / "pkg/mod_00.py").write_text("VAL = 999\n", encoding="utf-8")
        r_tamper = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_tamper.returncode, 2, r_tamper.stdout)
        self.assertEqual(json.loads(r_tamper.stderr)["error"], "checklist_digest_mismatch:pkg/mod_00.py")
        (root / "pkg/mod_00.py").write_text("VAL = 0\n", encoding="utf-8")

        # Also works via --since <snap.json> and rejects conflicting --since + --since-rev
        r_snap = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since", str(snap))
        self.assertEqual(r_snap.returncode, 0, r_snap.stderr)
        r_conf = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since", str(snap), "--since-rev", base_rev)
        self.assertEqual(r_conf.returncode, 2)
        self.assertEqual(json.loads(r_conf.stderr)["error"], "invalid_arguments:since_conflict")

        # Commit feature dir & verify --since-rev HEAD with 0 net changes returns no_changes_since_rev
        (root / ".DS_Store").unlink()
        (root / "pkg/Thumbs.db").unlink()
        shutil.rmtree(sibling)
        snap.unlink()
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "commit feature"], cwd=root, check=True)
        r_zero = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since-rev", "HEAD")
        self.assertEqual(r_zero.returncode, 2, r_zero.stdout)
        self.assertEqual(json.loads(r_zero.stderr)["error"], "no_changes_since_rev")

        # P1-2: Pure delete-only change records deleted: [...] and verifies cleanly!
        pre_del = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        subprocess.run(["git", "rm", "-q", "obsolete.py"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "delete obsolete"], cwd=root, check=True)
        r_del = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since-rev", pre_del)
        self.assertEqual(r_del.returncode, 0, r_del.stderr)
        rec_del = json.loads((fdir / "delivery-receipt.json").read_text("utf-8"))
        self.assertEqual(rec_del.get("deleted"), ["obsolete.py"])
        self.assertEqual(_run_cli("--feature-dir", str(fdir), "--phase", "verified").returncode, 0)
        # Recreating deleted file MUST be caught by plain --phase verified!
        (root / "obsolete.py").write_text("revived\n", encoding="utf-8")
        r_revived = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_revived.returncode, 2)
        self.assertEqual(json.loads(r_revived.stderr)["error"], "checklist_digest_mismatch:obsolete.py")

    def test_native_spec_template_three_line_goal_anchor_is_locked_by_scope_v1(self):
        root = self.base.parent
        fdir = self.base / "native-anchor"
        fdir.mkdir(parents=True)
        (root / "app.py").write_text("print('ok')\n", encoding="utf-8")
        tpl = (ROOT / "templates/spec.md").read_text(encoding="utf-8")
        for label in ("原始痛点", "本次必达", "禁切红线"):
            self.assertIn(f"- **{label}**", tpl)
        for label in ("全读写入口盘点", "正交状态象限"):
            self.assertIn(f"- **{label}**", tpl)
        filled = (
            tpl.replace("{{事项名称}}", "原生目标锚点锁定验证")
            .replace("{{原始诉求与真实卡点}}", "顶部目标锚点易被悄悄改写")
            .replace("{{合入后可实测结果与核心方案}}", "三行锚点落入 scope-v1 锁定")
            .replace("{{不可破架构/业务底线与必达边界}}", "严禁删除或弱化回滚边界")
            .replace("{{业务能力}}", "核心能力")
            .replace("{{正常输入}}", "正常请求")
            .replace("{{预期输出或状态变化}}", "输出 ok")
            .replace("{{关键边界或反例}}", "非法参数")
            .replace("{{拒绝或恢复结果，非零退出注 expected_exit=2}}", "拒绝 expected_exit=2")
            .replace("{{高风险必填：核心字段/不变量的 `文件:符号 -> 读/写` 闭环清单或非单元表（首列勿写“单元/任务”或以 `AC-xx` 开头；大包长表可落独立附录并在此写路径）；非高风险写“不适用”}}", "`app.py:run -> 读/写`（详见附录 `inventory.md`）")
            .replace("{{高风险必填：覆盖全部状态组合并核实“保持不变”象限不违背本次不变量；非高风险写“不适用”}}", "正常/非法两象限已核实，保持不变象限满足红线")
            .replace("{{先查现有可信数据；写清 SSOT、唯一写入者、禁止捷径（硬编码绕路/冗余缓存），跨模块流转或状态转换画 Mermaid；内部优化须由主会话在验收前同步本节}}", "保持单一真源")
            .replace("{{关键接口签名、数据结构与异常契约}}", "run() -> int")
            .replace("{{业务与测试路径}}", "app.py")
            .replace("{{失败用例与修复复验}}", "python3 app.py")
            .replace("{{独立会话主路径与自选反例}}", "独立复跑主路径与反例")
        )
        self.assertNotIn("{{", filled)
        # Verify leaving new §2 placeholders unfilled fails spec-gate
        unfilled_s2 = tpl.replace("{{事项名称}}", "x").replace("{{原始诉求与真实卡点}}", "a").replace("{{合入后可实测结果与核心方案}}", "b").replace("{{不可破架构/业务底线与必达边界}}", "c").replace("{{业务能力}}", "d").replace("{{正常输入}}", "e").replace("{{预期输出或状态变化}}", "f").replace("{{关键边界或反例}}", "g").replace("{{拒绝或恢复结果，非零退出注 expected_exit=2}}", "h").replace("{{先查现有可信数据；写清 SSOT、唯一写入者、禁止捷径（硬编码绕路/冗余缓存），跨模块流转或状态转换画 Mermaid；内部优化须由主会话在验收前同步本节}}", "i").replace("{{关键接口签名、数据结构与异常契约}}", "j").replace("{{业务与测试路径}}", "app.py").replace("{{失败用例与修复复验}}", "k").replace("{{独立会话主路径与自选反例}}", "l")
        (fdir / "spec.md").write_text(unfilled_s2, encoding="utf-8")
        task_sg = (
            "# 原生目标锚点锁定验证\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
            "## 任务进度\n- [ ] T1 [AC-01、AC-02]：实现\n- [ ] T2 [依赖 T1] [AC-01、AC-02]：独立验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（模板锁定测试） | 单测 |\n| AC-01、AC-02 | 未执行 | 待跑 |\n\n- **当前阻塞**：无\n"
        )
        (fdir / "task.md").write_text(task_sg, encoding="utf-8")
        r_unfilled = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(r_unfilled.returncode, 2)
        self.assertIn("unresolved_template_placeholder:spec.md", json.loads(r_unfilled.stderr)["error"])

        # Verify scope-v1 hash is 100% invariant vs legacy HTML-comment §2
        legacy_s2 = filled.replace(
            "- **全读写入口盘点**：`app.py:run -> 读/写`（详见附录 `inventory.md`）\n"
            "- **正交状态象限**：正常/非法两象限已核实，保持不变象限满足红线",
            "<!-- legacy comment -->",
        )
        (fdir / "spec.md").write_text(legacy_s2, encoding="utf-8")
        sha_legacy = json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "spec-gate").stdout)["scope_sha256"]

        (fdir / "spec.md").write_text(filled, encoding="utf-8")
        sg = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(sg.returncode, 0, sg.stderr)
        sha = json.loads(sg.stdout)["scope_sha256"]
        self.assertEqual(sha, sha_legacy, "§2 visible fields must NOT alter scope-v1 hash")
        (fdir / "task.md").write_text(
            task_sg.replace("`pending_approval`", "`ready_to_implement`").replace("待确认", f"已批 <!-- scope-v1={sha} -->"),
            encoding="utf-8",
        )
        cs_ok = _run_cli("--check-scope", "--feature-dir", str(fdir))
        self.assertEqual(cs_ok.returncode, 0, cs_ok.stderr)
        self.assertTrue(json.loads(cs_ok.stdout)["scope_matches_approval"])

        # Mutating 1 character in ANY of the 3 native Goal Anchor lines MUST trigger approval_scope_mismatch
        for old_s, new_s in (
            ("顶部目标锚点易被悄悄改写", "顶部目标锚点易被悄悄改了"),
            ("三行锚点落入 scope-v1 锁定", "三行锚点落入 scope-v1 保护"),
            ("严禁删除或弱化回滚边界", "严禁删除或弱化回滚限制"),
        ):
            with self.subTest(mutated=old_s):
                (fdir / "spec.md").write_text(filled.replace(old_s, new_s, 1), encoding="utf-8")
                bad = _run_cli("--check-scope", "--feature-dir", str(fdir))
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(json.loads(bad.stderr)["error"], "approval_scope_mismatch")

class VerifyFeatureWriteBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.email", "dev@example.com"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.name", "Dev"], cwd=self.repo, check=True)

        (self.repo / ".gitignore").write_text("agent-features/\n", encoding="utf-8")
        (self.repo / "src").mkdir()
        (self.repo / "src/keep_dirty.py").write_text("x = 1\n", encoding="utf-8")
        (self.repo / "src/rename_src.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        (self.repo / "src/to_delete.py").write_text("del_me = True\n", encoding="utf-8")
        (self.repo / "目录").mkdir()
        (self.repo / "目录/中文模块.py").write_text("val = 'init'\n", encoding="utf-8")
        (self.repo / "tests").mkdir()
        (self.repo / "tests/test_alpha.py").write_text("pass\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=self.repo, check=True)

    def test_snapshot_and_check_writes_differential_unicode_gitignore_rename_symlink_and_delete(self):
        (self.repo / "src/keep_dirty.py").write_text("x = 2  # pre-dirty\n", encoding="utf-8")
        fdir = self.repo / "agent-features/测试事项"
        fdir.mkdir(parents=True)
        (fdir / "task.md").write_text("# task baseline\n", encoding="utf-8")
        (fdir / "spec.md").write_text("# spec baseline\n", encoding="utf-8")

        snap = fdir / ".write-snap.json"
        s_res = _run_cli(
            "--write-snapshot",
            str(snap),
            "--repo-root",
            str(self.repo),
            "--feature-dir",
            str(fdir),
        )
        self.assertEqual(s_res.returncode, 0, msg=s_res.stderr)
        self.assertTrue(snap.is_file())

        c0 = _run_cli(
            "--check-writes",
            "--repo-root",
            str(self.repo),
            "--since",
            str(snap),
            "--feature-dir",
            str(fdir),
        )
        self.assertEqual(c0.returncode, 0, msg=c0.stderr)
        self.assertEqual(json.loads(c0.stdout.strip())["violations"], [])

        (self.repo / "目录/中文模块.py").write_text("val = 'updated'\n", encoding="utf-8")
        (self.repo / "tests/test_beta.py").write_text("assert True\n", encoding="utf-8")

        c_deny = _run_cli(
            "--check-writes",
            "--repo-root",
            str(self.repo),
            "--since",
            str(snap),
            "--feature-dir",
            str(fdir),
            "--allow",
            "tests/test_*.py",
        )
        self.assertEqual(c_deny.returncode, 2)
        deny_json = json.loads(c_deny.stderr.strip())
        self.assertEqual(deny_json["error"], "unauthorized_write_detected")
        self.assertEqual(
            deny_json["violations"],
            [unicodedata.normalize("NFC", "目录/中文模块.py")],
        )

        nfd_dir_allow = unicodedata.normalize("NFD", "目录/")
        c_allow = _run_cli(
            "--check-writes",
            "--repo-root",
            str(self.repo),
            "--since",
            str(snap),
            "--feature-dir",
            str(fdir),
            "--allow",
            "tests/test_*.py",
            nfd_dir_allow,
        )
        self.assertEqual(c_allow.returncode, 0, msg=c_allow.stderr)

        (fdir / "task.md").write_text("# tampered by subagent!\n", encoding="utf-8")
        c_feat = _run_cli(
            "--check-writes",
            "--repo-root",
            str(self.repo),
            "--since",
            str(snap),
            "--feature-dir",
            str(fdir),
            "--allow",
            "tests/test_*.py",
            "目录",
        )
        self.assertEqual(c_feat.returncode, 2)
        feat_json = json.loads(c_feat.stderr.strip())
        self.assertEqual(feat_json["error"], "unauthorized_write_detected")
        self.assertEqual(feat_json["violations"], ["agent-features/测试事项/task.md"])

        (fdir / "task.md").write_text("# task baseline\n", encoding="utf-8")
        subprocess.run(
            ["git", "mv", "src/rename_src.py", "src/renamed_dst.py"],
            cwd=self.repo,
            check=True,
        )
        c_ren_half = _run_cli(
            "--check-writes",
            "--repo-root",
            str(self.repo),
            "--since",
            str(snap),
            "--feature-dir",
            str(fdir),
            "--allow",
            "tests/test_*.py",
            "目录",
            "src/renamed_dst.py",
        )
        self.assertEqual(c_ren_half.returncode, 2)
        self.assertEqual(
            json.loads(c_ren_half.stderr.strip())["violations"],
            ["src/rename_src.py"],
        )

        c_ren_both = _run_cli(
            "--check-writes",
            "--repo-root",
            str(self.repo),
            "--since",
            str(snap),
            "--feature-dir",
            str(fdir),
            "--allow",
            "tests/test_*.py",
            "目录",
            "--allow",
            "src/rename_src.py",
            "src/renamed_dst.py",
        )
        self.assertEqual(c_ren_both.returncode, 0, msg=c_ren_both.stderr)

        (self.repo / "src/to_delete.py").unlink()
        (self.repo / "src/link.py").symlink_to("keep_dirty.py")
        snap2 = self.base / "snap2.json"
        self.assertEqual(
            _run_cli("--write-snapshot", str(snap2), "--repo-root", str(self.repo)).returncode,
            0,
        )
        snap2_data = json.loads(snap2.read_text(encoding="utf-8"))
        git_map = snap2_data["git_entries"]
        self.assertEqual(git_map["src/to_delete.py"]["sha256"], "DELETED")
        self.assertEqual(git_map["src/link.py"]["sha256"], "SYMLINK")

        c_nosince = _run_cli(
            "--check-writes",
            "--repo-root",
            str(self.repo),
            "--allow",
            "src/",
            "tests/test_*.py",
        )
        self.assertEqual(c_nosince.returncode, 2)
        self.assertEqual(
            json.loads(c_nosince.stderr.strip())["violations"],
            ["目录/中文模块.py"],
        )

    def _snapshot(self):
        snap = self.base / "writes.json"
        result = _run_cli("--write-snapshot", str(snap), "--repo-root", str(self.repo))
        self.assertEqual(result.returncode, 0, result.stderr)
        return snap

    def _check_writes(self, snap, *allowed):
        return _run_cli("--check-writes", "--repo-root", str(self.repo), "--since", str(snap),
                        *(("--allow", *allowed) if allowed else ()))

    def test_snapshot_detects_committed_writes_and_remaining_dirty_paths(self):
        (self.repo / "src/keep_dirty.py").write_text("preexisting\n")
        snap = self._snapshot()
        subprocess.run(["git", "mv", "src/rename_src.py", "src/dst.py"], cwd=self.repo, check=True)
        (self.repo / "src/to_delete.py").unlink()
        (self.repo / "目录/中文模块.py").write_text("changed\n")
        (self.repo / "tests/new.py").write_text("added\n")
        subprocess.run(["git", "add", "-A", "src/to_delete.py", "目录", "tests"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-qm", "work"], cwd=self.repo, check=True)

        denied = self._check_writes(snap, "src/dst.py", "tests/")
        self.assertEqual(denied.returncode, 2, denied.stdout)
        self.assertEqual(json.loads(denied.stderr)["error"], "unauthorized_write_detected")
        self.assertEqual(json.loads(denied.stderr)["violations"],
                         ["src/rename_src.py", "src/to_delete.py", "目录/中文模块.py"])

        (self.repo / "tests/test_alpha.py").write_text("staged\n")
        subprocess.run(["git", "add", "tests/test_alpha.py"], cwd=self.repo, check=True)
        (self.repo / "src/unstaged.py").write_text("untracked\n")
        allowed = self._check_writes(snap, "src/", "tests/", "目录/")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertEqual(json.loads(allowed.stdout)["changed"], [
            "src/dst.py", "src/rename_src.py", "src/to_delete.py", "src/unstaged.py",
            "tests/new.py", "tests/test_alpha.py", "目录/中文模块.py",
        ])

    def test_snapshot_detects_first_commit_from_unborn_head(self):
        subprocess.run(["git", "switch", "--orphan", "fresh", "-q"], cwd=self.repo, check=True)
        snap = self._snapshot()
        self.assertIsNone(json.loads(snap.read_text())["head"])
        self.assertEqual(self._check_writes(snap).returncode, 0)
        (self.repo / "first.py").write_text("pass\n")
        subprocess.run(["git", "add", "first.py"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-qm", "first"], cwd=self.repo, check=True)
        denied = self._check_writes(snap)
        self.assertEqual(denied.returncode, 2, denied.stdout)
        self.assertEqual(json.loads(denied.stderr)["violations"], ["first.py"])
        self.assertEqual(self._check_writes(snap, "first.py").returncode, 0)

    def test_snapshot_detects_index_only_change_with_unchanged_worktree_and_status(self):
        path = self.repo / "src/keep_dirty.py"
        def stage(content):
            path.write_text(content)
            subprocess.run(["git", "add", "src/keep_dirty.py"], cwd=self.repo, check=True)
            path.write_text("worktree\n")
            self.assertEqual(subprocess.check_output(["git", "status", "--porcelain"], cwd=self.repo),
                             b"MM src/keep_dirty.py\n")
        stage("old staged\n")
        snap = self._snapshot()
        self.assertEqual(self._check_writes(snap).returncode, 0)
        stage("new staged\n")
        rejected = self._check_writes(snap)
        self.assertEqual(rejected.returncode, 2, rejected.stdout)
        self.assertEqual(json.loads(rejected.stderr)["violations"], ["src/keep_dirty.py"])
        self.assertEqual(self._check_writes(snap, "src/keep_dirty.py").returncode, 0)

    def test_snapshot_rejects_mismatched_repo_or_unusable_baseline(self):
        snap = self._snapshot()
        data = json.loads(snap.read_text())
        other = self.base / "other"
        subprocess.run(["git", "clone", "-q", str(self.repo), str(other)], check=True)
        mismatch = _run_cli("--check-writes", "--repo-root", str(other), "--since", str(snap))
        self.assertEqual(mismatch.returncode, 2, mismatch.stdout)
        self.assertEqual(json.loads(mismatch.stderr)["error"], "snapshot_repo_mismatch")
        unknown = "f" * len(data["head"])
        payload = json.dumps({"head": unknown, "git_entries": {}}, sort_keys=True)
        for updated, error in [
            ({k: v for k, v in data.items() if k != "head"}, "invalid_snapshot_schema"),
            (dict(data, head="HEAD"), "invalid_snapshot_head"),
            (dict(data, head=None), "snapshot_fingerprint_mismatch"),
            (dict(data, head=unknown, workspace_fingerprint=hashlib.sha256(payload.encode()).hexdigest()),
             "snapshot_baseline_unavailable"),
        ]:
            with self.subTest(error=error):
                snap.write_text(json.dumps(updated))
                denied = self._check_writes(snap)
                self.assertEqual(denied.returncode, 2, denied.stdout)
                self.assertEqual(json.loads(denied.stderr)["error"], error)

    def test_write_snapshot_emits_deterministic_workspace_fingerprint(self):
        snap_a = self.base / "fp_a.json"
        snap_b = self.base / "fp_b.json"
        ra = _run_cli("--write-snapshot", str(snap_a), "--repo-root", str(self.repo))
        rb = _run_cli("--write-snapshot", str(snap_b), "--repo-root", str(self.repo))
        self.assertEqual(ra.returncode, 0, ra.stderr)
        self.assertEqual(rb.returncode, 0, rb.stderr)
        da, db = json.loads(ra.stdout), json.loads(rb.stdout)
        self.assertRegex(da["head"], r"^[0-9a-f]{40}$")
        self.assertRegex(da["workspace_fingerprint"], r"^[0-9a-f]{64}$")
        self.assertEqual(da["workspace_fingerprint"], db["workspace_fingerprint"])
        self.assertEqual(json.loads(snap_a.read_text("utf-8"))["workspace_fingerprint"], da["workspace_fingerprint"])

        # Editing a working-tree file changes workspace_fingerprint deterministically
        (self.repo / "src/keep_dirty.py").write_text("x = 99\n", encoding="utf-8")
        snap_c = self.base / "fp_c.json"
        rc = _run_cli("--write-snapshot", str(snap_c), "--repo-root", str(self.repo))
        self.assertEqual(rc.returncode, 0, rc.stderr)
        dc = json.loads(rc.stdout)
        self.assertEqual(dc["head"], da["head"])
        self.assertNotEqual(dc["workspace_fingerprint"], da["workspace_fingerprint"])

    def test_repo_root_uniform_cross_cwd_anti_fake_green(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        work = Path(tmp.name).resolve()
        repo_a = work / "repoA"
        repo_b = work / "repoB"

        def _init_repo(r: Path, label: str):
            r.mkdir(parents=True)
            shutil.copyfile(ROOT / "workflow.lock.yaml", r / "workflow.lock.yaml")
            (r / "workflow.yaml").write_text("workspace:\n  features_dir: agent-features\n", encoding="utf-8")
            (r / "app.py").write_text(f"print('{label}')\n", encoding="utf-8")
            fd = r / "agent-features/feat"
            fd.mkdir(parents=True)
            (fd / "spec.md").write_text(
                f"# {label}\n\n## 1. 目标、边界与验收标准\n\n"
                f"- **原始痛点**：{label} 痛点\n- **本次必达**：{label} 必达\n- **禁切红线**：{label} 红线\n\n"
                "### F-01 核心\n\n| AC | 场景与入口 | 可观察结果 |\n| --- | --- | --- |\n"
                "| AC-01 | 正常输入 | 输出 ok |\n\n"
                "## 2. 架构取舍、接口契约与单元切分\n\n"
                "- **全读写入口盘点**：`app.py:main -> 读/写`\n"
                "- **正交状态象限**：正常/非法象限已核实\n"
                "**方案、数据流与禁止项**：单一真源\n\n"
                "| 单元与依赖 | 允许写集 | AC | 验证方式 |\n| --- | --- | --- | --- |\n"
                "| T1 | `app.py` | AC-01 | `python3 app.py` |\n"
                "| T2（依赖 T1） | `verification.md` | AC-01 | 独立验收 |\n",
                encoding="utf-8",
            )
            (fd / "task.md").write_text(
                f"# {label}\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
                "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
                "## 任务进度\n- [ ] T1 [AC-01]：实现\n- [ ] T2 [依赖 T1] [AC-01]：验收\n\n"
                "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
                "| Feature Map | 不适用（跨仓测试） | 单测 |\n| AC-01 | 未执行 | 待跑 |\n\n- **当前阻塞**：无\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "init", "-q"], cwd=r, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=r, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=r, check=True)
            subprocess.run(["git", "add", "."], cwd=r, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=r, check=True)

        _init_repo(repo_a, "RepoA")
        _init_repo(repo_b, "RepoB")

        # 1. Run spec-gate & check-scope from CWD=repoA targeting repoB via --repo-root
        r_sg_a = _run_cli("--phase", "spec-gate", "--feature-dir", "agent-features/feat", cwd=repo_a)
        r_sg_b = _run_cli("--phase", "spec-gate", "--repo-root", str(repo_b), "--feature-dir", "agent-features/feat", cwd=repo_a)
        self.assertEqual(r_sg_a.returncode, 0, r_sg_a.stderr)
        self.assertEqual(r_sg_b.returncode, 0, r_sg_b.stderr)
        sha_a = json.loads(r_sg_a.stdout)["scope_sha256"]
        sha_b = json.loads(r_sg_b.stdout)["scope_sha256"]
        self.assertNotEqual(sha_a, sha_b)

        # 2. Break repoA completely; repoB commands from CWD=repoA must remain 100% unaffected
        (repo_a / "agent-features/feat/spec.md").write_text("CORRUPTED REPO A\n", encoding="utf-8")
        r_cs_b = _run_cli("--check-scope", "--repo-root", str(repo_b), "--feature-dir", "agent-features/feat", cwd=repo_a)
        self.assertEqual(r_cs_b.returncode, 0, r_cs_b.stderr)
        self.assertEqual(json.loads(r_cs_b.stdout)["scope_sha256"], sha_b)

        # 3. Approve & verify repoB from CWD=repoA (with --receipt, --check-ownership, --check-archive)
        app_b_sha = hashlib.sha256((repo_b / "app.py").read_bytes()).hexdigest()
        (repo_b / "agent-features/feat/verification.md").write_text(
            "# 验收报告\n\n> **验收结论状态**：`通过`\n\n"
            "| 编号 | 动作 | 结果 | 观测 |\n| --- | --- | --- | --- |\n"
            "| AC-01 | `python3 app.py` | 通过 | exit=0，实测 输出 ok |\n"
            "| 反例 | `python3 -c 'import sys; sys.exit(2)'` | 通过 | exit=2，实测 拒绝 |\n",
            encoding="utf-8",
        )
        (repo_b / "agent-features/feat/task.md").write_text(
            f"# RepoB\n\n> **阶段状态**：`verified`\n> **批准记录**：已批 <!-- scope-v1={sha_b} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)。\n\n"
            "## 任务进度\n- [x] T1 [AC-01]：实现\n- [x] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（跨仓测试） | 单测 |\n| AC-01 | 通过 | 见 verification.md |\n\n"
            "- **当前阻塞**：无\n\n## 交付清单\n\n```json\n"
            + json.dumps({"files": {"app.py": app_b_sha}, "env": []})
            + "\n```\n",
            encoding="utf-8",
        )
        r_ver_b = _run_cli("--phase", "verified", "--receipt", "--repo-root", str(repo_b), "--feature-dir", "agent-features/feat", cwd=repo_a)
        self.assertEqual(r_ver_b.returncode, 0, r_ver_b.stderr)
        self.assertTrue((repo_b / "agent-features/feat/delivery-receipt.json").is_file())
        self.assertFalse((repo_a / "agent-features/feat/delivery-receipt.json").exists())

        r_own_b = _run_cli("--check-ownership", "--repo-root", str(repo_b), "--feature-dir", "agent-features/feat", cwd=repo_a)
        self.assertEqual(r_own_b.returncode, 0, r_own_b.stderr)

        r_arch_b = _run_cli("--check-archive", "--repo-root", str(repo_b), "--feature-dir", "agent-features/feat", cwd=repo_a)
        self.assertEqual(r_arch_b.returncode, 0, r_arch_b.stderr)

        # 4. Mutate repoB §1 -> immediately caught from CWD=repoA!
        spec_b = repo_b / "agent-features/feat/spec.md"
        spec_b.write_text(spec_b.read_text("utf-8").replace("RepoB 必达", "RepoB 被篡改"), encoding="utf-8")
        r_mut = _run_cli("--check-scope", "--repo-root", str(repo_b), "--feature-dir", "agent-features/feat", cwd=repo_a)
        self.assertEqual(r_mut.returncode, 2)
        self.assertEqual(json.loads(r_mut.stderr)["error"], "approval_scope_mismatch")

        # 5. Cross-repo absolute or traversal feature path MUST be rejected (no silent ignore!)
        for bad_feat in (str(repo_a / "agent-features/feat"), "../repoA/agent-features/feat"):
            r_out = _run_cli("--check-scope", "--repo-root", str(repo_b), "--feature-dir", bad_feat, cwd=repo_a)
            self.assertEqual(r_out.returncode, 2)
            self.assertIn("feature_outside_repo_root", json.loads(r_out.stderr)["error"])

        # 6. Nonexistent or non-directory --repo-root MUST be rejected
        for bad_rr in (str(work / "does-not-exist"), str(repo_b / "app.py")):
            r_bad_rr = _run_cli("--check-scope", "--repo-root", bad_rr, "--feature-dir", "agent-features/feat", cwd=repo_a)
            self.assertEqual(r_bad_rr.returncode, 2)
            self.assertIn("repo_root_not_found", json.loads(r_bad_rr.stderr)["error"])


class AuditFeatureMapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name).resolve() / "repo"
        (self.repo / "src").mkdir(parents=True)
        (self.repo / "src/app.py").write_text("print('ok')\n", encoding="utf-8")
        (self.repo / "verification/features").mkdir(parents=True)
        (self.repo / "verification/features/README.md").write_text(
            "# Feature Map\n\n- [Receipt](receipt.md#doctor)\n",
            encoding="utf-8",
        )
        (self.repo / "verification/features/receipt.md").write_text(
            "# Receipt\n\n## Doctor\n\nRun `python3 src/app.py` (see [app](../../src/app.py)).\n",
            encoding="utf-8",
        )

    def test_healthy_feature_map_passes_with_zero_errors_and_warnings(self):
        res = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["mode"], "audit-feature-map")
        self.assertEqual(out["scanned_maps"], 2)
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["warnings"], [])

    def test_warnings_are_non_blocking_and_ignore_abbreviated_paths(self):
        (self.repo / "verification/features/README.md").write_text(
            "# Feature Map\n\n- [Receipt](receipt.md)\n- [Second](second.md)\n",
            encoding="utf-8",
        )
        (self.repo / "verification/features/receipt.md").write_text(
            "# Receipt\n\nCheck `src/deleted.py` and abbreviated `sub/helper.py`.\n",
            encoding="utf-8",
        )
        (self.repo / "verification/features/second.md").write_text(
            "# Second\n\nNo doctor section here either.\n",
            encoding="utf-8",
        )
        res = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["errors"], [])
        # Missing Doctor across all maps reports exactly ONE index-level warning (no per-map spam).
        doc_warns = [w for w in out["warnings"] if w["code"] == "missing_doctor_section"]
        self.assertEqual(doc_warns, [{"code": "missing_doctor_section", "file": "verification/features/README.md"}])
        codes = {(w["code"], w.get("path")) for w in out["warnings"]}
        self.assertIn(("stale_backtick_path", "src/deleted.py"), codes)
        self.assertNotIn(("stale_backtick_path", "sub/helper.py"), codes)

        # Adding ## Doctor to the index eliminates missing_doctor_section warnings for all sub-maps.
        (self.repo / "verification/features/README.md").write_text(
            "# Feature Map\n\n## Doctor\n\nRun health check.\n\n- [Receipt](receipt.md)\n- [Second](second.md)\n",
            encoding="utf-8",
        )
        res_idx_doc = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(res_idx_doc.returncode, 0, res_idx_doc.stderr)
        out_idx_doc = json.loads(res_idx_doc.stdout)
        self.assertEqual([w for w in out_idx_doc["warnings"] if w["code"] == "missing_doctor_section"], [])

    def test_verified_phase_blocks_goal_anchor_and_ac_outside_sec1_while_preserving_archive(self):
        # Build minimal Protocol 5 repo with a complex verified feature whose spec.md smuggles §3 Goal Anchor / bare AC.
        repo = Path(self.tmp.name).resolve() / "ver_sec1_repo"
        (repo / "agent-features/feat").mkdir(parents=True)
        (repo / "app.py").write_text("print('ok')\n", encoding="utf-8")
        app_sha = hashlib.sha256((repo / "app.py").read_bytes()).hexdigest()
        (repo / "workflow.yaml").write_text("schema_version: 1\nworkspace:\n  features_dir: agent-features\n", encoding="utf-8")
        (repo / "workflow.lock.yaml").write_text(
            "schema_version: 1\npackage:\n  name: multi-agent-requirement-workflow\n  version: 3.5.1\n"
            f"  protocol_version: 5\n  sha256: {'a' * 64}\nsource:\n  kind: manual\n  location: local\n  revision: null\n",
            encoding="utf-8",
        )
        base_spec = (
            "# Feature\n\n## 1. 目标、边界与验收标准\n\n"
            "- **原始痛点**：痛点\n- **本次必达**：必达\n- **禁切红线**：红线\n\n"
            "| AC | 场景 | 结果 |\n| --- | --- | --- |\n| AC-01 | 正常 | ok |\n\n"
            "## 2. 架构取舍、接口契约与单元切分\n\n"
            "| 单元 | 允许写集 | AC | 验证 |\n| --- | --- | --- | --- |\n"
            "| T1 | `app.py` | AC-01 | 单测 |\n| T2 | `verification.md` | AC-01 | 验收 |\n"
        )
        (repo / "agent-features/feat/spec.md").write_text(base_spec, encoding="utf-8")
        (repo / "agent-features/feat/verification.md").write_text(
            "# 验收\n\n> **验收结论状态**：通过\n\n"
            "| 检查范围 | 动作 | 状态 | 证据 |\n| --- | --- | --- | --- |\n"
            "| AC-01 | `python3 app.py` | 通过 | exit=0，实测：ok |\n"
            "| 反例：空输入 | `python3 app.py ''` | 通过 | exit=0，实测：ok |\n",
            encoding="utf-8",
        )
        # First compute scope_sha256 cleanly.
        (repo / "agent-features/feat/task.md").write_text(
            "# Feature\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 推荐\n\n## 目标、AC 与文档\n见 [spec.md](spec.md)\n\n"
            "## 任务进度\n- [ ] T1 [AC-01]：实现\n- [ ] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 无 |\n| AC-01 | 未执行 | 待测 |\n\n- **当前阻塞**：无\n",
            encoding="utf-8",
        )
        r_sg = _run_cli("--phase", "spec-gate", "--repo-root", str(repo), "--feature-dir", "agent-features/feat")
        self.assertEqual(r_sg.returncode, 0, r_sg.stderr)
        scope_sha = json.loads(r_sg.stdout)["scope_sha256"]

        (repo / "agent-features/feat/task.md").write_text(
            f"# Feature\n\n> **阶段状态**：`verified`\n> **批准记录**：已批 <!-- scope-v1={scope_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)\n\n"
            "## 任务进度\n- [x] T1 [AC-01]：实现\n- [x] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 无 |\n| AC-01 | 通过 | 见 verification.md |\n\n"
            "- **当前阻塞**：无\n\n## 交付清单\n\n```json\n"
            + json.dumps({"files": {"app.py": app_sha}, "env": []})
            + "\n```\n",
            encoding="utf-8",
        )
        # Clean spec passes verified.
        self.assertEqual(
            _run_cli("--phase", "verified", "--repo-root", str(repo), "--feature-dir", "agent-features/feat").returncode,
            0,
        )

        # Post-approval smuggling of Goal Anchor or bare AC in §3 MUST be blocked by --phase verified!
        for extra_sec, exp_err in (
            ("\n## 3. 附录\n- **原始痛点**：私自篡改\n", "goal_anchor_outside_section1"),
            ("\n## 3. 附录\n- AC-99 私自偷加验收项\n", "ac_outside_section1"),
        ):
            with self.subTest(err=exp_err):
                (repo / "agent-features/feat/spec.md").write_text(base_spec + extra_sec, encoding="utf-8")
                r_bad = _run_cli("--phase", "verified", "--repo-root", str(repo), "--feature-dir", "agent-features/feat")
                self.assertEqual(r_bad.returncode, 2)
                self.assertEqual(json.loads(r_bad.stderr)["error"], exp_err)
                # --check-archive remains 100% compatible for historical archives.
                r_arch = _run_cli("--check-archive", "--repo-root", str(repo), "--feature-dir", "agent-features/feat")
                self.assertEqual(r_arch.returncode, 0, r_arch.stderr)

    def test_hard_errors_block_broken_link_anchor_volatile_link_and_orphan_map(self):
        # 1. Broken local link
        (self.repo / "verification/features/receipt.md").write_text(
            "# Receipt\n\n## Doctor\n\nSee [missing](../../src/nope.py).\n",
            encoding="utf-8",
        )
        r1 = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(r1.returncode, 2)
        self.assertEqual(json.loads(r1.stderr)["errors"][0]["code"], "broken_map_link")

        # 2. Broken anchor
        (self.repo / "verification/features/receipt.md").write_text(
            "# Receipt\n\n## Doctor\n\nSee [bad anchor](README.md#no-such-heading).\n",
            encoding="utf-8",
        )
        r2 = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(r2.returncode, 2)
        self.assertEqual(json.loads(r2.stderr)["errors"][0]["code"], "broken_map_anchor")

        # 3. Volatile .cache/ link
        (self.repo / "verification/features/receipt.md").write_text(
            "# Receipt\n\n## Doctor\n\nSee [driver](../../.cache/run/test.mts).\n",
            encoding="utf-8",
        )
        r3 = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(r3.returncode, 2)
        self.assertEqual(json.loads(r3.stderr)["errors"][0]["code"], "volatile_map_link")

        # 4. Orphan map in verification/features/ not linked from README.md
        (self.repo / "verification/features/receipt.md").write_text(
            "# Receipt\n\n## Doctor\n\nHealthy.\n", encoding="utf-8"
        )
        (self.repo / "verification/features/orphan.md").write_text(
            "# Orphan\n\n## Doctor\n\nUnlinked.\n", encoding="utf-8"
        )
        r4 = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(r4.returncode, 2)
        self.assertEqual(json.loads(r4.stderr)["errors"][0]["code"], "orphan_feature_map")

    def test_spec_sec2_missing_matrix_or_na_warning_is_non_blocking_and_precise(self):
        repo = Path(self.tmp.name).resolve() / "sec2_matrix_warn_repo"
        (repo / "agent-features/cpx").mkdir(parents=True)
        (repo / "agent-features/reg").mkdir(parents=True)
        (repo / "workflow.yaml").write_text(
            "schema_version: 1\nworkspace:\n  features_dir: agent-features\n", encoding="utf-8"
        )
        (repo / "workflow.lock.yaml").write_text(
            "schema_version: 1\npackage:\n  name: multi-agent-requirement-workflow\n  version: 3.5.1\n"
            f"  protocol_version: 5\n  sha256: {'b' * 64}\nsource:\n  kind: manual\n  location: local\n  revision: null\n",
            encoding="utf-8",
        )
        cpx_task = (
            "# 复杂事项\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 推荐方案\n\n## 目标、AC 与文档\n见 [spec.md](spec.md)\n\n"
            "## 任务进度\n- [ ] T1 [AC-01]：实现\n- [ ] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 单测 |\n| AC-01 | 未执行 | 待测 |\n\n- **当前阻塞**：无\n"
        )
        (repo / "agent-features/cpx/task.md").write_text(cpx_task, encoding="utf-8")

        def make_spec(sec2_note: str, sec1_extra: str = "", sec3_extra: str = "") -> str:
            return (
                "# Feature\n\n## 1. 目标、边界与验收标准\n\n"
                "- **原始痛点**：痛点\n- **本次必达**：必达\n- **禁切红线**：红线\n"
                f"{sec1_extra}\n"
                "| AC | 场景 | 结果 |\n| --- | --- | --- |\n| AC-01 | 正常 | ok |\n\n"
                "## 2. 架构取舍、接口契约与单元切分\n\n"
                f"{sec2_note}\n\n"
                "| 单元 | 允许写集 | AC | 验证 |\n| --- | --- | --- |\n"
                "| T1 | `app.py` | AC-01 | 单测 |\n| T2 | `verification.md` | AC-01 | 验收 |\n"
                f"{sec3_extra}"
            )

        # 1. Present Chinese / English matrix, read/write, state machine, or N/A markers -> zero warning
        for note in (
            "- **全读写入口盘点**：`app.py:run -> 读/写`",
            "- **正交状态象限**：全部组合已核对",
            "- 读写入口清单见附录",
            "- 内部状态机转换表如下",
            "### 核心设计约束与状态矩阵",
            "- **凭据选择矩阵**：双入口回退规则如下",
            "- Orthogonal Matrix covers all branches.",
            "- Uses an explicit State Machine for retries.",
            "- Complete Read/Write entry inventory.",
            "- 非高风险：不适用",
            "- Matrix: N/A (non-stateful pure helper)",
            "- State coverage: Not Applicable",
        ):
            with self.subTest(sec2_note=note):
                (repo / "agent-features/cpx/spec.md").write_text(make_spec(note), encoding="utf-8")
                res = _run_cli("--phase", "spec-gate", "--repo-root", str(repo), "--feature-dir", "agent-features/cpx")
                self.assertEqual(res.returncode, 0, res.stderr)
                payload = json.loads(res.stdout)
                self.assertTrue(payload["ok"])
                self.assertNotIn("spec_sec2_missing_matrix_or_na", payload.get("warnings", []))

        # 2. Missing marker in §2 (even when present in §1/§3, HTML comment, or path like bin/app) -> non-blocking warning
        for case_name, spec_txt in (
            ("plain_missing", make_spec("仅描述模块拆分与接口签名。")),
            ("only_in_sec1", make_spec("接口签名如下。", sec1_extra="- 注：本段提及正交与全读写与 matrix。\n")),
            ("only_in_sec3", make_spec("接口签名如下。", sec3_extra="\n## 3. 附录\n\n正交状态象限、全读写、state machine、不适用、N/A。\n")),
            ("html_comment_only", make_spec("<!-- 全读写 正交 matrix N/A -->\n仅描述接口。")),
            ("path_substring_bin_app", make_spec("入口路径为 `bin/app` 与 `json/api`，无状态表格说明。")),
        ):
            with self.subTest(case=case_name):
                (repo / "agent-features/cpx/spec.md").write_text(spec_txt, encoding="utf-8")
                res = _run_cli("--phase", "spec-gate", "--repo-root", str(repo), "--feature-dir", "agent-features/cpx")
                self.assertEqual(res.returncode, 0, res.stderr)
                payload = json.loads(res.stdout)
                self.assertTrue(payload["ok"])
                self.assertIn("spec_sec2_missing_matrix_or_na", payload.get("warnings", []))

        # 3. complex_mode=False (regular task without spec.md) must NOT trigger warning
        (repo / "agent-features/reg/task.md").write_text(_valid_regular_task(), encoding="utf-8")
        r_reg = _run_cli("--phase", "spec-gate", "--repo-root", str(repo), "--feature-dir", "agent-features/reg")
        self.assertEqual(r_reg.returncode, 0, r_reg.stderr)
        p_reg = json.loads(r_reg.stdout)
        self.assertTrue(p_reg["ok"])
        self.assertFalse(p_reg["complex"])
        self.assertNotIn("spec_sec2_missing_matrix_or_na", p_reg.get("warnings", []))


class V400ConvergenceGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name).resolve() / "repo"
        self.repo.mkdir()
        (self.repo / "workflow.yaml").write_text(
            "schema_version: 1\nworkspace:\n  features_dir: agent-features\ndocuments:\n  provider: local\n",
            encoding="utf-8",
        )
        shutil.copyfile(ROOT / "workflow.lock.yaml", self.repo / "workflow.lock.yaml")
        (self.repo / "src").mkdir()
        (self.repo / "src/a.ts").write_text("export const a = 1;\n", encoding="utf-8")
        (self.repo / "src/b.ts").write_text("export const b = 2;\n", encoding="utf-8")

    def _init_git(self):
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo, check=True)
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=self.repo, check=True)
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True).strip()

    def test_top25_gate_violations_emit_actionable_hints_preserving_exit_codes(self):
        mod = _load_verify_module()
        self.assertGreaterEqual(len(mod.ERROR_HINTS), 25)
        expected_codes = [
            "missing_task_md",
            "missing_spec_md",
            "missing_verification_md",
            "unresolved_template_placeholder",
            "task_lines_exceeded",
            "invalid_stage_state",
            "invalid_approval_record:missing_pending",
            "invalid_approval_record:contains_pending",
            "confirmation_section_remaining",
            "missing_approval_scope_digest",
            "approval_scope_mismatch",
            "missing_delta_approval_record",
            "unauthorized_delta_ac_change",
            "no_task_checkboxes",
            "unchecked_tasks_remaining",
            "task_spec_unit_mismatch",
            "unassigned_implementation_ac",
            "missing_feature_map_declaration",
            "unverified_ac",
            "missing_counterexample",
            "invalid_ac_evidence",
            "ac_result_mismatch",
            "verification_not_passed",
            "invalid_table_status",
            "empty_checklist_files",
            "unauthorized_write_detected",
            "invalid_allow_pattern",
        ]
        for code in expected_codes:
            hint = mod._error_hint(code)
            self.assertTrue(isinstance(hint, str) and len(hint) >= 8, f"missing hint for {code}")

        # End-to-end CLI verification: exit=2, exact error code preserved, actionable hint attached.
        empty_fdir = self.repo / "agent-features/no-task"
        empty_fdir.mkdir(parents=True)
        r = _run_cli("--feature-dir", str(empty_fdir), "--phase", "spec-gate")
        self.assertEqual(r.returncode, 2)
        err_json = json.loads(r.stderr)
        self.assertEqual(err_json["error"], "missing_task_md")
        self.assertIn("task.md", err_json["hint"])

        (empty_fdir / "task.md").write_text(_valid_regular_task(approval="已批准"), encoding="utf-8")
        r2 = _run_cli("--feature-dir", str(empty_fdir), "--phase", "spec-gate")
        self.assertEqual(r2.returncode, 2)
        j2 = json.loads(r2.stderr)
        self.assertEqual(j2["error"], "invalid_approval_record:missing_pending")
        self.assertIn("待确认", j2["hint"])

    def test_single_track_external_verdict_block_and_historical_compat(self):
        fdir = self.repo / "agent-features/ext-verdict"
        fdir.mkdir(parents=True)
        spec_txt = (
            "# 单轨外部终审测试\n\n## 1. 目标、边界与验收标准\n\n"
            "- **原始痛点**：双写低效\n- **本次必达**：原生识别外部裁定\n- **禁切红线**：零破坏历史档案\n\n"
            "| AC | 场景 | 可观察结果 |\n| --- | --- | --- |\n"
            "| AC-01 | 正常执行 | 输出 ok |\n\n"
            "## 2. 架构取舍、接口契约与单元切分\n\n"
            "- **全读写入口盘点**：不适用\n- **正交状态象限**：不适用\n\n"
            "| 单元 | 允许写集 | AC | 验证 |\n| --- | --- | --- |\n"
            "| T1 | `src/a.ts` | AC-01 | 单测 |\n"
            "| T2 | `verification.md` | AC-01 | 独立终审 |\n"
        )
        (fdir / "spec.md").write_text(spec_txt, encoding="utf-8")
        (fdir / "task.md").write_text(
            "# 单轨外部终审测试\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 推荐\n\n## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)\n\n"
            "## 任务进度\n- [ ] T1 [AC-01]：实现\n- [ ] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 无 |\n| AC-01 | 未执行 | 待测 |\n\n- **当前阻塞**：无\n",
            encoding="utf-8",
        )
        sg = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(sg.returncode, 0, sg.stderr)
        scope_sha = json.loads(sg.stdout)["scope_sha256"]

        a_sha = hashlib.sha256((self.repo / "src/a.ts").read_bytes()).hexdigest()
        (fdir / "task.md").write_text(
            f"# 单轨外部终审测试\n\n> **阶段状态**：`verified`\n> **批准记录**：已批 <!-- scope-v1={scope_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)\n\n"
            "## 任务进度\n- [x] T1 [AC-01]：实现\n- [x] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 无 |\n| AC-01 | 通过 | 见 verification.md |\n\n"
            "- **当前阻塞**：无\n\n## 交付清单\n\n```json\n"
            + json.dumps({"files": {"src/a.ts": a_sha}, "env": []})
            + "\n```\n",
            encoding="utf-8",
        )

        # Single-track external verdict WITHOUT `> **验收结论状态**：` AND WITHOUT code fences!
        single_track_verif = (
            "# 独立外部终审裁定\n\n"
            "裁定编号：EXT-20261229-R1-001\n"
            "本地合入裁定（GO/NO-GO）：GO\n"
            "真实环境上线裁定（GO/NO-GO）：NO-GO\n"
            "未闭环缺陷（P0/P1/P2/文档提示）：无\n"
            "上线前置限制清单：待生产环境真实配置验收\n\n"
            "## 本轮实测明细\n\n"
            "| 本轮实测 / AC | 实际命令与观测 | 状态 |\n"
            "| --- | --- | --- |\n"
            "| AC-01 | `python3 -c 'print(\"ok\")'`，exit=0，实测：ok | 通过 |\n"
            "| 反例：非法输入 | `python3 -c 'import sys; print(\"bad\"); sys.exit(2)'`，exit=2，实测：bad | 通过 |\n\n"
            "## 补充说明表（非状态自由散文不应误判）\n\n"
            "| 场景 | 说明 | 结论 |\n"
            "| --- | --- | --- |\n"
            "| 降级路径 | 保留旧逻辑 | 允许降级 |\n"
        )
        (fdir / "verification.md").write_text(single_track_verif, encoding="utf-8")
        r_ok = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt")
        self.assertEqual(r_ok.returncode, 0, r_ok.stderr)
        out = json.loads(r_ok.stdout)
        self.assertEqual(out["external_verdict_id"], "EXT-20261229-R1-001")
        self.assertEqual(out["external_verdict_local"], "GO")

        # Inline prose with both local GO and prod NO-GO separated by Chinese comma must parse local=GO!
        inline_prose_verif = (
            "# 独立终审\n\n"
            "> 经独立终审（裁定编号 `INLINE-20261229-R1`：本地合入裁定 **GO**、真实环境上线裁定 **NO-GO**，未闭环缺陷 `无`）。\n\n"
            "| 实测项 / AC | 命令与观测 | 状态 |\n| --- | --- | --- |\n"
            "| AC-01 | `python3 -c 'print(\"ok\")'`，exit=0，实测：ok | 通过 |\n"
            "| 反例：非法输入 | `python3 -c 'import sys; sys.exit(2)'`，exit=2，实测：bad | 通过 |\n"
        )
        (fdir / "verification.md").write_text(inline_prose_verif, encoding="utf-8")
        r_inline = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_inline.returncode, 0, r_inline.stderr)
        out_inline = json.loads(r_inline.stdout)
        self.assertEqual(out_inline["external_verdict_id"], "INLINE-20261229-R1")
        self.assertEqual(out_inline["external_verdict_local"], "GO")

        # Negative: NO-GO local verdict MUST be blocked even if table rows say 通过
        (fdir / "verification.md").write_text(
            single_track_verif.replace("本地合入裁定（GO/NO-GO）：GO", "本地合入裁定（GO/NO-GO）：NO-GO"),
            encoding="utf-8",
        )
        r_nogo = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_nogo.returncode, 2)
        self.assertEqual(json.loads(r_nogo.stderr)["error"], "verification_not_passed:NO-GO")

        # Negative: open P0/P1 defects (RT-P1-1: numbered P1-01, P0: text, prose P1) MUST be blocked!
        for bad_open in (
            "1 P1",
            "P1-01 越权漏洞",
            "P0: 权限绕过",
            "存在 P1 缺陷",
            "0 P0 / 1 P1 / 0 P2",
            "无（仅残留 P1-01）",
        ):
            with self.subTest(bad_open=bad_open):
                (fdir / "verification.md").write_text(
                    single_track_verif.replace("未闭环缺陷（P0/P1/P2/文档提示）：无", f"未闭环缺陷（P0/P1/P2/文档提示）：{bad_open}"),
                    encoding="utf-8",
                )
                r_open = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
                self.assertEqual(r_open.returncode, 2, r_open.stdout)
                self.assertEqual(json.loads(r_open.stderr)["error"], "verification_not_passed:open_defects")

        # Positive: explicit zero-count open_defects phrases MUST pass (0 false positives)!
        for zero_open in (
            "无（0 P0 / 0 P1 / 0 P2 / 0 文档提示）",
            "0 P0 / 0 P1",
            "P0: 0, P1: 0",
            "无 P0 / 零 P1",
            "P0/P1 均为 0",
        ):
            with self.subTest(zero_open=zero_open):
                (fdir / "verification.md").write_text(
                    single_track_verif.replace("未闭环缺陷（P0/P1/P2/文档提示）：无", f"未闭环缺陷（P0/P1/P2/文档提示）：{zero_open}"),
                    encoding="utf-8",
                )
                r_zero = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
                self.assertEqual(r_zero.returncode, 0, r_zero.stderr)

        # RT-P1-1 multi-verdict contradiction: top stale GO + later NO-GO or later 1 P0 MUST be blocked!
        (fdir / "verification.md").write_text(
            single_track_verif + "\n## R2 复审追加裁定\n本地合入裁定（GO/NO-GO）：NO-GO\n",
            encoding="utf-8",
        )
        r_contra_nogo = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_contra_nogo.returncode, 2, r_contra_nogo.stdout)
        self.assertEqual(json.loads(r_contra_nogo.stderr)["error"], "verification_not_passed:NO-GO")

        (fdir / "verification.md").write_text(
            single_track_verif + "\n## R2 复审追加裁定\n未闭环缺陷：1 P0\n",
            encoding="utf-8",
        )
        r_contra_open = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_contra_open.returncode, 2, r_contra_open.stdout)
        self.assertEqual(json.loads(r_contra_open.stderr)["error"], "verification_not_passed:open_defects")

        # RT-P2-2: invalid_table_status MUST return rc=2 AND non-empty actionable hint!
        (fdir / "verification.md").write_text(
            single_track_verif.replace("| 通过 |", "| 勉强通过 |", 1),
            encoding="utf-8",
        )
        r_bad_st = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
        self.assertEqual(r_bad_st.returncode, 2, r_bad_st.stdout)
        j_bad_st = json.loads(r_bad_st.stderr)
        self.assertEqual(j_bad_st["error"], "invalid_table_status:勉强通过")
        self.assertIn("五态枚举", j_bad_st["hint"])

    def test_task_template_env_empty_array_and_receipt_schema_v3_with_head_tilde_1_warning(self):
        tpl_text = (ROOT / "templates/task.md").read_text(encoding="utf-8")
        self.assertIn('"env": []', tpl_text)

        base_sha = self._init_git()
        subprocess.run(["git", "checkout", "-q", "-b", "feat/multi-commit"], cwd=self.repo, check=True)
        fdir = self.repo / "agent-features/schema-v3"
        fdir.mkdir(parents=True)
        task = fdir / "task.md"
        task.write_text(_valid_regular_task(tasks="- [ ] T1：实现"), encoding="utf-8")
        scope_sha = json.loads(_run_cli("--feature-dir", str(fdir), "--phase", "spec-gate").stdout)["scope_sha256"]

        # Commit 1: feature doc + src/a.ts
        (self.repo / "src/a.ts").write_text("export const a = 10;\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "commit 1"], cwd=self.repo, check=True)

        # Commit 2: src/b.ts + verified task.md with env: []
        (self.repo / "src/b.ts").write_text("export const b = 20;\n", encoding="utf-8")
        verified_task = (
            _valid_regular_task(
                state="verified",
                approval=f"已批 <!-- scope-v1={scope_sha} -->",
                include_confirm_section=False,
                tasks="- [x] T1：实现",
                table_rows="| AC-01 | 通过 | `python3 -c 'print(0)'`，exit=0，实测：0 |\n| 反例 | 通过 | `python3 -c 'import sys; sys.exit(2)'`，exit=2，实测：err |",
            )
            + '\n## 交付清单\n\n```json\n{"files": {}, "env": []}\n```\n'
        )
        task.write_text(verified_task, encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "commit 2"], cwd=self.repo, check=True)
        head_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True).strip()

        # Passing --since-rev HEAD~1 on multi-commit branch MUST succeed AND emit since_rev_may_be_truncated!
        r_trunc = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since-rev", "HEAD~1")
        self.assertEqual(r_trunc.returncode, 0, r_trunc.stderr)
        out_trunc = json.loads(r_trunc.stdout)
        self.assertIn("since_rev_may_be_truncated", out_trunc.get("warnings", []))

        # Passing full pre-start base_sha emits NO truncation warning and writes Schema v3 receipt
        r_full = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since-rev", base_sha)
        self.assertEqual(r_full.returncode, 0, r_full.stderr)
        out_full = json.loads(r_full.stdout)
        self.assertNotIn("since_rev_may_be_truncated", out_full.get("warnings", []))

        rec = json.loads((fdir / "delivery-receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["schema_version"], 3)
        self.assertEqual(rec["head_commit"], head_sha)
        self.assertEqual(rec["since_rev"], base_sha)
        self.assertEqual(rec["dirty_tracked_files"], [])

        # Dirty tracked file is accurately recorded in dirty_tracked_files
        (self.repo / "src/a.ts").write_text("export const a = 11;\n", encoding="utf-8")
        r_dirty = _run_cli("--feature-dir", str(fdir), "--phase", "verified", "--receipt", "--since-rev", base_sha)
        self.assertEqual(r_dirty.returncode, 0, r_dirty.stderr)
        rec_dirty = json.loads((fdir / "delivery-receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(rec_dirty["dirty_tracked_files"], ["src/a.ts"])

    def test_spec_gate_oversized_writeset_warning_non_blocking(self):
        fdir = self.repo / "agent-features/big-ws"
        fdir.mkdir(parents=True)
        (fdir / "task.md").write_text(
            "# 写集预警测试\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 推荐\n\n## 目标、AC 与文档\n见 [spec.md](spec.md)\n\n"
            "## 任务进度\n- [ ] T1 [AC-01]：实现\n- [ ] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 无 |\n| AC-01 | 未执行 | 待测 |\n\n- **当前阻塞**：无\n",
            encoding="utf-8",
        )

        def _make_ws_spec(count: int) -> str:
            paths = "、".join(f"`src/m{i:02d}.ts`" for i in range(count))
            return (
                "# 写集预警测试\n\n## 1. 目标、边界与验收标准\n\n"
                "- **原始痛点**：a\n- **本次必达**：b\n- **禁切红线**：c\n\n"
                "| AC | 场景 | 结果 |\n| --- | --- | --- |\n| AC-01 | 正常 | ok |\n\n"
                "## 2. 架构取舍、接口契约与单元切分\n\n"
                "- **全读写入口盘点**：不适用\n- **正交状态象限**：不适用\n\n"
                "| 单元 | 允许写集 | AC | 验证 |\n| --- | --- | --- | --- |\n"
                f"| T1 | {paths} | AC-01 | 单测 |\n"
                "| T2 | `verification.md` | AC-01 | 验收 |\n"
            )

        (fdir / "spec.md").write_text(_make_ws_spec(25), encoding="utf-8")
        r25 = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(r25.returncode, 0, r25.stderr)
        self.assertNotIn("oversized_writeset_split_recommended", json.loads(r25.stdout).get("warnings", []))

        (fdir / "spec.md").write_text(_make_ws_spec(26), encoding="utf-8")
        r26 = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(r26.returncode, 0, r26.stderr)
        out26 = json.loads(r26.stdout)
        self.assertTrue(out26["ok"])
        self.assertIn("oversized_writeset_split_recommended", out26.get("warnings", []))

    def test_check_writes_allow_brace_expansion_and_invalid_alias_rejection(self):
        self._init_git()
        (self.repo / "src/core").mkdir(parents=True)
        (self.repo / "src/util").mkdir(parents=True)
        (self.repo / "src/a.ts").write_text("export const a = 2;\n", encoding="utf-8")
        (self.repo / "src/b.ts").write_text("export const b = 3;\n", encoding="utf-8")
        (self.repo / "src/core/x.py").write_text("x = 1\n", encoding="utf-8")
        (self.repo / "src/util/z.py").write_text("z = 1\n", encoding="utf-8")

        # Brace expansion + nested braces pass!
        r_ok = _run_cli(
            "--check-writes",
            "--repo-root", str(self.repo),
            "--allow", "src/{a,b}.ts", "src/{core/{x,y},util/z}.py",
        )
        self.assertEqual(r_ok.returncode, 0, r_ok.stderr)

        # Missing file outside brace expansion fails unauthorized_write_detected
        r_deny = _run_cli(
            "--check-writes",
            "--repo-root", str(self.repo),
            "--allow", "src/{a,c}.ts", "src/{core/x,util/z}.py",
        )
        self.assertEqual(r_deny.returncode, 2)
        self.assertEqual(json.loads(r_deny.stderr)["violations"], ["src/b.ts"])

        # Malformed braces, pure-wildcard whole-repo aliases & post-expansion drive letters MUST hard-fail!
        for bad in (
            "src/{a,b", "src/a,b}", "src/{}", "src/{a,}", "src/{only}",
            "*", "**", "**/**", "*/*", "?/?", "**/*/*", "{**/**,src/a.py}", "{*/*,src/a.ts}",
            ".", "/", "~", "~/a", "../x.py", "/etc/passwd", "$HOME/a.py", "C:/etc/hosts", "{C:/etc,a}",
        ):
            with self.subTest(bad_allow=bad):
                r_bad = _run_cli("--check-writes", "--repo-root", str(self.repo), "--allow", bad)
                self.assertEqual(r_bad.returncode, 2, r_bad.stdout)
                j_bad = json.loads(r_bad.stderr)
                self.assertTrue(j_bad["error"].startswith("invalid_allow_pattern"), j_bad)
                self.assertIn("hint", j_bad)

        # RT-P1-2 positive: legitimate directory/extension globs MUST still be allowed!
        (self.repo / "docs").mkdir()
        (self.repo / "docs/guide.md").write_text("# Guide\n", encoding="utf-8")
        (self.repo / "src/sub").mkdir()
        (self.repo / "src/sub/index.ts").write_text("export {};\n", encoding="utf-8")
        (self.repo / "NOTE.md").write_text("# Note\n", encoding="utf-8")
        r_legit_globs = _run_cli(
            "--check-writes",
            "--repo-root", str(self.repo),
            "--allow", "src/**", "*.md", "docs/**/*.md", "src/*/index.ts",
        )
        self.assertEqual(r_legit_globs.returncode, 0, r_legit_globs.stderr)

    def test_audit_feature_map_detects_stale_rule_pointers_with_zero_false_positives(self):
        (self.repo / "verification/features").mkdir(parents=True)
        (self.repo / "verification/features/README.md").write_text(
            "# Feature Map\n\n## Doctor\n\n- [App](app.md)\n", encoding="utf-8"
        )
        (self.repo / "verification/features/app.md").write_text("# App\n\nRun `src/a.ts`.\n", encoding="utf-8")
        # Valid AGENTS.md with managed block placeholders + valid link + abbreviated non-top-level path -> 0 warnings!
        (self.repo / "AGENTS.md").write_text(
            "<!-- requirement-workflow:begin -->\n"
            "模板 `.agents/requirement-workflow-cache/<lock.sha256>/skills/project-verification/SKILL.md`\n"
            "<!-- requirement-workflow:end -->\n\n"
            "参见 [Feature Map](verification/features/README.md) 与缩略路径 `sub/helper.ts`。\n",
            encoding="utf-8",
        )
        r_clean = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(r_clean.returncode, 0, r_clean.stderr)
        self.assertEqual(json.loads(r_clean.stdout)["warnings"], [])

        # Broken local pointer & stale top-level backtick path outside managed block -> non-blocking stale_rule_pointer!
        (self.repo / "AGENTS.md").write_text(
            "<!-- requirement-workflow:begin -->\n"
            "受管区\n"
            "<!-- requirement-workflow:end -->\n\n"
            "失效链接 [旧文档](docs/deleted.md) 与失效路径 `src/gone.ts`。\n",
            encoding="utf-8",
        )
        r_stale = _run_cli("--audit-feature-map", "--repo-root", str(self.repo))
        self.assertEqual(r_stale.returncode, 0, r_stale.stderr)
        warns = json.loads(r_stale.stdout)["warnings"]
        stale_targets = {(w["code"], w.get("target") or w.get("path")) for w in warns}
        self.assertIn(("stale_rule_pointer", "docs/deleted.md"), stale_targets)
        self.assertIn(("stale_rule_pointer", "src/gone.ts"), stale_targets)

    def test_cross_doc_goal_anchor_copy_blocked_and_premature_empty_verification_warned(self):
        fdir = self.repo / "agent-features/anchor-and-skeleton"
        fdir.mkdir(parents=True)
        spec_txt = (
            "# 跨档锚点与空骨架测试\n\n## 1. 目标、边界与验收标准\n\n"
            "- **原始痛点**：锚点被复制漂移\n- **本次必达**：仅留 §1 唯一真源\n- **禁切红线**：不破坏历史档案\n\n"
            "| AC | 场景 | 结果 |\n| --- | --- | --- |\n| AC-01 | 正常 | ok |\n\n"
            "## 2. 架构取舍、接口契约与单元切分\n\n"
            "- **全读写入口盘点**：不适用\n- **正交状态象限**：不适用\n\n"
            "| 单元 | 允许写集 | AC | 验证 |\n| --- | --- | --- |\n"
            "| T1 | `src/a.ts` | AC-01 | 单测 |\n| T2 | `verification.md` | AC-01 | 验收 |\n"
        )
        base_task_sg = (
            "# 跨档锚点与空骨架测试\n\n> **阶段状态**：`pending_approval`\n> **批准记录**：待确认\n\n"
            "## 本次请确认\n- 推荐\n\n## 目标、AC 与文档\n见 [spec.md](spec.md)\n\n"
            "## 任务进度\n- [ ] T1 [AC-01]：实现\n- [ ] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 无 |\n| AC-01 | 未执行 | 待测 |\n\n- **当前阻塞**：无\n"
        )
        (fdir / "spec.md").write_text(spec_txt, encoding="utf-8")
        (fdir / "task.md").write_text(base_task_sg, encoding="utf-8")

        # 1. Clean spec-gate (no verification.md) -> exit=0, no premature skeleton warning
        r_clean = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(r_clean.returncode, 0, r_clean.stderr)
        clean_out = json.loads(r_clean.stdout)
        self.assertNotIn("premature_empty_verification_skeleton", clean_out.get("warnings", []))
        scope_sha = clean_out["scope_sha256"]

        # 2. Copying Goal Anchor into task.md MUST fail goal_anchor_outside_section1 (rc=2 + hint)
        for bad_anchor_line in (
            "\n- **原始痛点**：私自复制到 task.md\n",
            "\n## 1. 目标锚点\n仅复制标题不带关键字\n",
        ):
            (fdir / "task.md").write_text(base_task_sg + bad_anchor_line, encoding="utf-8")
            r_task_copy = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
            self.assertEqual(r_task_copy.returncode, 2, f"line={bad_anchor_line!r} out={r_task_copy.stdout}")
            j_tc = json.loads(r_task_copy.stderr)
            self.assertEqual(j_tc["error"], "goal_anchor_outside_section1")
            self.assertIn("task.md", j_tc["hint"])
        (fdir / "task.md").write_text(base_task_sg, encoding="utf-8")

        # 3. Premature empty verification.md skeleton on first spec-gate -> non-blocking warning (rc=0)
        empty_verif = (
            "# 验收报告\n\n> **验收结论状态**：`未完成`\n\n"
            "| 验收项 | 命令 | 状态 | 证据 |\n| --- | --- | --- | --- |\n"
            "| AC-01 | 待跑 | 未执行 | 待测 |\n"
        )
        (fdir / "verification.md").write_text(empty_verif, encoding="utf-8")
        r_skel = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(r_skel.returncode, 0, r_skel.stderr)
        self.assertIn("premature_empty_verification_skeleton", json.loads(r_skel.stdout).get("warnings", []))

        # 4. Delta spec-gate WITH existing delivery-receipt.json MUST NOT emit premature skeleton warning!
        (fdir / "delivery-receipt.json").write_text(json.dumps({"schema_version": 3}), encoding="utf-8")
        r_delta = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
        self.assertEqual(r_delta.returncode, 0, r_delta.stderr)
        self.assertNotIn("premature_empty_verification_skeleton", json.loads(r_delta.stdout).get("warnings", []))
        (fdir / "delivery-receipt.json").unlink()

        # 5. Copying Goal Anchor (including numbered heading `## 1. 目标锚点`) into verification.md MUST fail at spec-gate & verified!
        for bad_v_line in (
            "\n- **禁切红线**：私自复制到 verification.md\n",
            "\n## 1. 目标锚点\n仅复制标题不带关键字\n",
        ):
            (fdir / "verification.md").write_text(empty_verif + bad_v_line, encoding="utf-8")
            r_v_sg = _run_cli("--feature-dir", str(fdir), "--phase", "spec-gate")
            self.assertEqual(r_v_sg.returncode, 2, f"line={bad_v_line!r} out={r_v_sg.stdout}")
            self.assertEqual(json.loads(r_v_sg.stderr)["error"], "goal_anchor_outside_section1")

        a_sha = hashlib.sha256((self.repo / "src/a.ts").read_bytes()).hexdigest()
        (fdir / "task.md").write_text(
            f"# 跨档锚点与空骨架测试\n\n> **阶段状态**：`verified`\n> **批准记录**：已批 <!-- scope-v1={scope_sha} -->\n\n"
            "## 目标、AC 与文档\n见 [spec.md](spec.md) 与 [verification.md](verification.md)\n\n"
            "## 任务进度\n- [x] T1 [AC-01]：实现\n- [x] T2 [依赖 T1] [AC-01]：验收\n\n"
            "## 验证摘要与阻塞\n\n| 检查范围 | 状态 | 证据 |\n| --- | --- | --- |\n"
            "| Feature Map | 不适用（测试） | 无 |\n| AC-01 | 通过 | 见 verification.md |\n\n"
            "- **当前阻塞**：无\n\n## 交付清单\n\n```json\n"
            + json.dumps({"files": {"src/a.ts": a_sha}, "env": []})
            + "\n```\n",
            encoding="utf-8",
        )
        for bad_ver_block in (
            "- **本次必达**：私自复制到 verification.md\n\n",
            "## 1. 目标锚点\n仅复制标题不带关键字\n\n",
        ):
            (fdir / "verification.md").write_text(
                "# 验收报告\n\n> **验收结论状态**：`通过`\n\n"
                + bad_ver_block
                + "| 验收项 | 命令 | 状态 | 证据 |\n| --- | --- | --- | --- |\n"
                "| AC-01 | `python3 -c 'print(\"ok\")'` | 通过 | exit=0，实测：ok |\n"
                "| 反例 | `python3 -c 'import sys; sys.exit(2)'` | 通过 | exit=2，实测：err |\n",
                encoding="utf-8",
            )
            r_v_ver = _run_cli("--feature-dir", str(fdir), "--phase", "verified")
            self.assertEqual(r_v_ver.returncode, 2, f"block={bad_ver_block!r} out={r_v_ver.stdout}")
            self.assertEqual(json.loads(r_v_ver.stderr)["error"], "goal_anchor_outside_section1")


if __name__ == "__main__":
    unittest.main()
