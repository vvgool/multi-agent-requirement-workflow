"""Structural, topological, tree-purity, and dual-root regression tests for Protocol 5 v4.0.0 rules."""

import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("rule_loading", ROOT / "scripts/verify-rule-loading.py")
RULES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RULES)

IH_SPEC = importlib.util.spec_from_file_location(
    "install_helper", ROOT / "skills/setup-requirement-workflow/scripts/install_helper.py"
)
IH = importlib.util.module_from_spec(IH_SPEC)
IH_SPEC.loader.exec_module(IH)


class RuleLoadingTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name).resolve() / "source"
        self.root.mkdir()
        for name in ["framework.yaml", "AGENTS.md", "README.md", "workflow.yaml", "LICENSE"]:
            shutil.copyfile(ROOT / name, self.root / name)
        ignore = shutil.ignore_patterns("system", "__pycache__", "*.pyc", ".DS_Store")
        for name in ["agents", "skills", "workflow", "templates"]:
            shutil.copytree(ROOT / name, self.root / name, ignore=ignore)

    def _sync_agents_managed_block(self):
        entry = (
            self.root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
        ).read_text(encoding="utf-8")
        agents_path = self.root / "AGENTS.md"
        agents_text = agents_path.read_text(encoding="utf-8")
        begin = "<!-- requirement-workflow:begin -->"
        end = "<!-- requirement-workflow:end -->"
        b_idx = agents_text.index(begin)
        e_idx = agents_text.index(end) + len(end)
        agents_path.write_text(
            agents_text[:b_idx] + entry.rstrip("\n") + agents_text[e_idx:],
            encoding="utf-8",
        )

    def test_v300_protocol5_source_cache_dual_root_and_stdlib_purity(self):
        for scan_dir in ("scripts", "skills", "tests"):
            for py_path in sorted((ROOT / scan_dir).rglob("*.py")):
                if py_path.resolve() == Path(__file__).resolve():
                    continue
                src = py_path.read_text(encoding="utf-8")
                self.assertNotRegex(
                    src,
                    r"(?m)^\s*(?:import\s+yaml\b|from\s+yaml\s+import\b)",
                    f"third_party_pyyaml_import_forbidden: {py_path}",
                )

        result = RULES.check(self.root)
        self.assertEqual(result["framework"]["protocol_version"], 5)
        self.assertEqual(result["framework"]["version"], "4.0.0")
        self.assertEqual(
            result["package_doc_bytes"] + result["package_script_bytes"],
            result["package_total_bytes"],
        )

        cache_like = Path(self.scratch.name).resolve() / "cache_only"
        IH.stage_clean_package(self.root, cache_like, include_working_tree=True)
        self.assertFalse((cache_like / "AGENTS.md").exists())
        self.assertFalse((cache_like / "README.md").exists())
        self.assertFalse((cache_like / "workflow.yaml").exists())
        cache_result = RULES.check(cache_like)
        self.assertEqual(cache_result["package_file_count"], result["package_file_count"])
        self.assertEqual(cache_result["package_total_bytes"], result["package_total_bytes"])

    def test_consumer_entry_points_to_locked_project_verification_skill(self):
        path = self.root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
        pointer = ".agents/requirement-workflow-cache/<lock.sha256>/skills/project-verification/SKILL.md"
        self.assertIn(pointer, path.read_text(encoding="utf-8"))
        path.write_text(path.read_text(encoding="utf-8").replace(pointer, "missing"), encoding="utf-8")
        self._sync_agents_managed_block()
        with self.assertRaisesRegex(AssertionError, "project_verification_pointer_missing"):
            RULES.check(self.root)

    def test_missing_cache_routes_cannot_be_removed_or_reversed(self):
        entry_path = self.root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
        entry = entry_path.read_text(encoding="utf-8")
        for label, action, wrong_action in (
            ("用户可见行为验证", "阻塞，禁止执行", "执行相关测试"),
            ("普通小修的例行回归", "执行相关测试", "阻塞，禁止执行"),
        ):
            row = f"| {label} | {action} |"
            self.assertIn(row, entry)
            for replacement in ("", f"| {label} | {wrong_action} |"):
                with self.subTest(label=label, replacement=replacement):
                    entry_path.write_text(entry.replace(row, replacement), encoding="utf-8")
                    self._sync_agents_managed_block()
                    with self.assertRaisesRegex(AssertionError, "missing_cache_command_policy"):
                        RULES.check(self.root)

    def test_version_sync_and_required_license(self):
        for rel in ("README.md", "AGENTS.md"):
            with self.subTest(stale_version_in=rel):
                path = self.root / rel
                original = path.read_text(encoding="utf-8")
                try:
                    path.write_text(original.replace("4.0.0", "2.0.0"), encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "version_mismatch"):
                        RULES.check(self.root)
                finally:
                    path.write_text(original, encoding="utf-8")

        lic = self.root / "LICENSE"
        orig_lic = lic.read_bytes()
        lic.unlink()
        try:
            with self.assertRaisesRegex(AssertionError, "required_package_file_missing"):
                RULES.check(self.root)
        finally:
            lic.write_bytes(orig_lic)

    def test_on_demand_growth_is_uncapped_while_always_on_and_role_budgets_are_enforced(self):
        before = RULES.check(self.root)
        self.assertTrue(before["context_budget"]["package_file_count_uncapped"])
        self.assertIn("blast-radius", before["context_budget"]["on_demand_skills"])
        self.assertIn("defect-hardening", before["context_budget"]["on_demand_skills"])
        self.assertIn("verification-maintenance", before["context_budget"]["on_demand_skills"])

        # 1. Adding new on-demand docs and a reachable on-demand skill beyond 48 files must pass.
        extra = self.root / "workflow/extra.md"
        extra.write_text("补充说明。\n" * 5000, encoding="utf-8")
        extra_skill = self.root / "skills/extra-probe/SKILL.md"
        extra_skill.parent.mkdir(parents=True, exist_ok=True)
        extra_skill.write_text(
            "---\nname: extra-probe\ndescription: Extra on-demand verification probe.\n---\n\n# Extra Probe\n",
            encoding="utf-8",
        )
        routing = self.root / "workflow/routing.md"
        orig_routing = routing.read_text(encoding="utf-8")
        routing.write_text(
            orig_routing + "\n- [额外说明](extra.md)\n- [额外探针](../skills/extra-probe/SKILL.md)\n",
            encoding="utf-8",
        )

        after = RULES.check(self.root)
        self.assertEqual(after["package_file_count"], before["package_file_count"] + 2)
        self.assertGreater(after["package_doc_bytes"], before["package_doc_bytes"] + extra.stat().st_size)
        self.assertEqual(after["package_script_bytes"], before["package_script_bytes"])
        self.assertEqual(after["package_total_bytes"], after["package_doc_bytes"] + after["package_script_bytes"])
        self.assertEqual(after["entry_bytes"], before["entry_bytes"])
        self.assertEqual(after["max_role_bytes"], before["max_role_bytes"])
        self.assertIn("extra-probe", after["context_budget"]["on_demand_skills"])

        # Broken local link in extra doc still fails.
        extra.write_text("[broken](missing.md)\n", encoding="utf-8")
        with self.assertRaisesRegex(AssertionError, "linked_rule_missing"):
            RULES.check(self.root)
        extra.unlink()

        # Unlinking extra-probe turns it into an orphan on-demand skill and must fail.
        routing.write_text(orig_routing, encoding="utf-8")
        with self.assertRaisesRegex(AssertionError, "orphan_on_demand_skill"):
            RULES.check(self.root)

        # Invalid skill frontmatter must fail.
        routing.write_text(orig_routing + "\n- [额外探针](../skills/extra-probe/SKILL.md)\n", encoding="utf-8")
        extra_skill.write_text("---\nname: wrong-name\ndescription: mismatch\n---\n\n# Bad\n", encoding="utf-8")
        with self.assertRaisesRegex(AssertionError, "skill_frontmatter_name_mismatch"):
            RULES.check(self.root)
        extra_skill.write_text("# Missing Frontmatter\n", encoding="utf-8")
        with self.assertRaisesRegex(AssertionError, "skill_frontmatter_missing"):
            RULES.check(self.root)
        shutil.rmtree(extra_skill.parent)
        routing.write_text(orig_routing, encoding="utf-8")

        # 2. Exceeding Always-On entry lines/bytes, Claude bridge bytes, or precompiled role bytes must fail.
        entry = self.root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
        orig_entry = entry.read_text(encoding="utf-8")
        marker = "<!-- requirement-workflow:end -->"
        entry.write_text(orig_entry.replace(marker, "入口说明。\n" * 10 + marker), encoding="utf-8")
        self._sync_agents_managed_block()
        with self.assertRaisesRegex(AssertionError, "always_on_entry_lines_exceeded"):
            RULES.check(self.root)
        entry.write_text(orig_entry.replace("纯文档走轻轨", "纯文档走轻轨" + "文" * 300), encoding="utf-8")
        self._sync_agents_managed_block()
        with self.assertRaisesRegex(AssertionError, "always_on_entry_bytes_exceeded"):
            RULES.check(self.root)
        entry.write_text(orig_entry, encoding="utf-8")
        self._sync_agents_managed_block()

        claude_entry = self.root / "skills/setup-requirement-workflow/assets/templates/claude-entry.md"
        orig_claude = claude_entry.read_text(encoding="utf-8")
        claude_entry.write_text(orig_claude + "桥" * 150 + "\n", encoding="utf-8")
        with self.assertRaisesRegex(AssertionError, "claude_bridge_bytes_exceeded"):
            RULES.check(self.root)
        claude_entry.write_text(orig_claude, encoding="utf-8")

        agent = self.root / "agents/testing-agent.md"
        orig_agent = agent.read_text(encoding="utf-8")
        agent.write_text(orig_agent + "\n" + ("验" * 800) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(AssertionError, "precompiled_role_bytes_exceeded"):
            RULES.check(self.root)
        agent.write_text(orig_agent, encoding="utf-8")

    def test_bfs_reachability_blocks_redteam_attacks_and_accepts_yaml_block_scalars(self):
        base = RULES.check(self.root)
        hops = base["context_budget"]["bfs_hops"]
        for key in (
            "skills/blast-radius/SKILL.md",
            "skills/defect-hardening/SKILL.md",
            "skills/project-verification/SKILL.md",
            "skills/verification-maintenance/SKILL.md",
        ):
            self.assertEqual(hops[key]["L1_entry"], 1, f"expected 1-hop L1 access: {key}")
        self.assertEqual(
            hops["skills/acceptance-testing/references/benchmark-checklist.md"]["L2_testing"], 1
        )

        # Attack 7: valid YAML folded/literal block scalars (>, |) in SKILL.md frontmatter must pass.
        br = self.root / "skills/blast-radius/SKILL.md"
        orig_br = br.read_text(encoding="utf-8")
        try:
            br.write_text(
                "---\nname: blast-radius\ndescription: >\n  Multi-line folded\n  description text.\n---\n\n# Blast\n",
                encoding="utf-8",
            )
            RULES.check(self.root)
            br.write_text(
                "---\nname: blast-radius\ndescription: |\n  Literal block\n  description.\n---\n\n# Blast\n",
                encoding="utf-8",
            )
            RULES.check(self.root)
        finally:
            br.write_text(orig_br, encoding="utf-8")

        # Attack 2: two mutually-linked orphan skills disconnected from L1/L2 cold roots must fail.
        ga = self.root / "skills/ghost-a/SKILL.md"
        gb = self.root / "skills/ghost-b/SKILL.md"
        ga.parent.mkdir(parents=True, exist_ok=True)
        gb.parent.mkdir(parents=True, exist_ok=True)
        ga.write_text(
            "---\nname: ghost-a\ndescription: Ghost A\n---\n\n# A\n\n见 [B](../ghost-b/SKILL.md)\n",
            encoding="utf-8",
        )
        gb.write_text(
            "---\nname: ghost-b\ndescription: Ghost B\n---\n\n# B\n\n见 [A](../ghost-a/SKILL.md)\n",
            encoding="utf-8",
        )
        try:
            with self.assertRaisesRegex(AssertionError, "orphan_on_demand_skill"):
                RULES.check(self.root)

            # Attack 3: unreachable dead workflow doc linking ghost-a must still fail.
            shutil.rmtree(gb.parent)
            ga.write_text("---\nname: ghost-a\ndescription: Ghost A\n---\n\n# A\n", encoding="utf-8")
            dead = self.root / "workflow/dead-doc.md"
            dead.write_text("# Dead\n\n见 [A](../skills/ghost-a/SKILL.md)\n", encoding="utf-8")
            try:
                with self.assertRaisesRegex(AssertionError, "orphan_on_demand_skill"):
                    RULES.check(self.root)
            finally:
                dead.unlink()

            # Attack 4: HTML comment smuggling in project-entry-light.md must fail.
            entry = self.root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
            orig_entry = entry.read_text(encoding="utf-8")
            marker = "<!-- requirement-workflow:end -->"
            try:
                entry.write_text(
                    orig_entry.replace(marker, "<!-- skills/ghost-a/SKILL.md -->\n" + marker),
                    encoding="utf-8",
                )
                self._sync_agents_managed_block()
                with self.assertRaisesRegex(AssertionError, "orphan_on_demand_skill"):
                    RULES.check(self.root)
            finally:
                entry.write_text(orig_entry, encoding="utf-8")
                self._sync_agents_managed_block()
        finally:
            if ga.parent.exists():
                shutil.rmtree(ga.parent)
            if gb.parent.exists():
                shutil.rmtree(gb.parent)

        # Attack 5: broken backtick path or broken anchor in workflow/routing.md must fail.
        routing = self.root / "workflow/routing.md"
        orig_routing = routing.read_text(encoding="utf-8")
        try:
            routing.write_text(
                orig_routing + "\n参见 `../skills/nonexistent/SKILL.md`\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(AssertionError, "inline_rule_missing"):
                RULES.check(self.root)
            routing.write_text(
                orig_routing + "\n参见 `../skills/blast-radius/SKILL.md#missing-anchor`\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(AssertionError, "inline_anchor_missing"):
                RULES.check(self.root)
        finally:
            routing.write_text(orig_routing, encoding="utf-8")

        # P2-1: --require-smaller measures L1+L2 attention tax independently of L3 on-demand growth.
        baseline = Path(self.scratch.name).resolve() / "baseline_layered"
        shutil.copytree(self.root, baseline)
        # Grow L3 on-demand doc while trimming 1 line of L2 skill -> attention tax shrank, so --require-smaller passes!
        (self.root / "workflow/routing.md").write_text(
            orig_routing + "\n补充按需说明。\n" * 20, encoding="utf-8"
        )
        dev_skill = self.root / "skills/feature-development/SKILL.md"
        orig_dev = dev_skill.read_text(encoding="utf-8")
        try:
            dev_skill.write_text(orig_dev.replace("，用 `--check-writes` 锁写集", ""), encoding="utf-8")
            layered = RULES.check(self.root, baseline, require_smaller=True)
            self.assertLess(layered["selected_rule_utf8_bytes"]["delta"], 0)
            self.assertGreater(layered["on_demand_doc_utf8_bytes"]["delta"], 0)
        finally:
            dev_skill.write_text(orig_dev, encoding="utf-8")
            routing.write_text(orig_routing, encoding="utf-8")

    def test_python_growth_only_changes_script_and_package_totals(self):
        before = RULES.check(self.root)
        target = self.root / "skills/acceptance-testing/scripts/verify_feature.py"
        growth = b"\n# " + b"x" * 210000 + b"\n"
        target.write_bytes(target.read_bytes() + growth)
        after = RULES.check(self.root)
        for key in ("package_script_bytes", "package_total_bytes"):
            self.assertEqual(after[key], before[key] + len(growth))
        for key in ("package_doc_bytes", "max_role_bytes"):
            self.assertEqual(after[key], before[key])

    def test_managed_block_drift_and_tree_purity_enforced(self):
        agents_path = self.root / "AGENTS.md"
        orig_agents = agents_path.read_text(encoding="utf-8")
        try:
            agents_path.write_text(
                orig_agents.replace("## 需求协作入口", "## 需求协作入口（手工漂移）"),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(AssertionError, "project_entry_managed_block_drift"):
                RULES.check(self.root)
        finally:
            agents_path.write_text(orig_agents, encoding="utf-8")

        for dirty_rel in ("workflow/.DS_Store", "skills/bug-fixing/junk.pyc"):
            dirty = self.root / dirty_rel
            dirty.write_bytes(b"dirty")
            try:
                with self.assertRaisesRegex(AssertionError, "dirty_package_artifact_present"):
                    RULES.check(self.root)
            finally:
                dirty.unlink()

        empty_dir = self.root / "skills/requirement-analysis/empty_leftover"
        empty_dir.mkdir()
        try:
            with self.assertRaisesRegex(AssertionError, "empty_package_directory_present"):
                RULES.check(self.root)
        finally:
            empty_dir.rmdir()

    def test_gfm_heading_anchors_and_full_package_link_reachability(self):
        anchors = RULES._heading_anchors(
            "# Title\n"
            "## GitHub/Git URL 获取\n"
            "### 1. 先定模块边界与契约，再拆实施单元 ###\n"
            "## `Spec Gate`（单次确认）\n"
            "## 重复标题\n"
            "## 重复标题\n"
            "```markdown\n## 代码块内假标题\n```\n"
            "<!-- ## 注释内假标题 -->\n"
        )
        self.assertIn("title", anchors)
        self.assertIn("githubgit-url-获取", anchors)
        self.assertIn("1-先定模块边界与契约再拆实施单元", anchors)
        self.assertIn("spec-gate单次确认", anchors)
        self.assertIn("重复标题", anchors)
        self.assertIn("重复标题-1", anchors)
        self.assertNotIn("代码块内假标题", anchors)
        self.assertNotIn("注释内假标题", anchors)

        routing = self.root / "workflow/routing.md"
        orig_routing = routing.read_text(encoding="utf-8")
        try:
            routing.write_text(orig_routing + "\n参见 [不存在文件](absent-design-method.md)\n", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "linked_rule_missing"):
                RULES.check(self.root)

            routing.write_text(orig_routing + "\n参见 [断锚点](execution-contract.md#不存在的锚点)\n", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "linked_anchor_missing"):
                RULES.check(self.root)

            routing.write_text(orig_routing + "\n参见 [页内断锚点](#本页不存在锚点)\n", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "linked_anchor_missing"):
                RULES.check(self.root)

            example = "示例：`[假链接](missing.md#bad)`\n```md\n[代码块假链接](missing2.md#bad)\n```"
            routing.write_text(orig_routing + "\n" + example, encoding="utf-8")
            RULES.check(self.root)
        finally:
            routing.write_text(orig_routing, encoding="utf-8")

    def test_spec_template_forbids_mutable_status_header_and_requires_sections(self):
        spec_tpl = self.root / "templates/spec.md"
        original = spec_tpl.read_text(encoding="utf-8")
        for forbidden in ("阶段状态", "批准记录", "结论状态"):
            with self.subTest(forbidden=forbidden):
                try:
                    spec_tpl.write_text(f"> **{forbidden}**：`pending_approval`\n" + original, encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "spec_template_mutable_status_forbidden"):
                        RULES.check(self.root)
                finally:
                    spec_tpl.write_text(original, encoding="utf-8")

        for heading in ("## 1. 目标、边界与验收标准", "## 2. 架构取舍、接口契约与单元切分"):
            with self.subTest(missing_heading=heading):
                try:
                    spec_tpl.write_text(original.replace(heading, "## 已篡改章节"), encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "spec_template_section_missing|linked_anchor_missing"):
                        RULES.check(self.root)
                finally:
                    spec_tpl.write_text(original, encoding="utf-8")

    def test_orthogonal_templates_and_retired_assets_enforced(self):
        for rel in RULES.RETIRED_PATHS:
            with self.subTest(retired=rel):
                path = self.root / rel
                existed_dirs = []
                cur = path.parent
                while not cur.exists():
                    existed_dirs.append(cur)
                    cur = cur.parent
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# stale\n", encoding="utf-8")
                try:
                    with self.assertRaisesRegex(AssertionError, "retired_path_present"):
                        RULES.check(self.root)
                finally:
                    path.unlink()
                    for d in existed_dirs:
                        if d.exists() and not any(d.iterdir()):
                            d.rmdir()

        spec_tpl = self.root / "templates/spec.md"
        original = spec_tpl.read_text(encoding="utf-8")
        try:
            for checkbox in ["- [ ] 待办", "* [ ] 待办", "1. [ ] 有序待办", "> - [x] 引用中的任务"]:
                with self.subTest(checkbox=checkbox):
                    spec_tpl.write_text(original + "\n" + checkbox + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "non_task_template_checkbox_forbidden"):
                        RULES.check(self.root)
        finally:
            spec_tpl.write_text(original, encoding="utf-8")

    def test_obsolete_dual_gate_and_dead_terms_rejected_globally(self):
        target = self.root / "skills/requirement-analysis/SKILL.md"
        original = target.read_text(encoding="utf-8")
        try:
            for term in RULES.OBSOLETE_WORKFLOW_TERMS:
                with self.subTest(term=term):
                    target.write_text(original + f"\n遗留词：{term}\n", encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "obsolete_workflow_term"):
                        RULES.check(self.root)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_key_mechanism_identifiers_and_topological_pointers_enforced(self):
        exec_path = self.root / "workflow/execution-contract.md"
        orig_exec = exec_path.read_text(encoding="utf-8")
        try:
            for state in RULES.STAGE_STATES_FULL:
                with self.subTest(state=state):
                    exec_path.write_text(orig_exec.replace(state, "removed_state"), encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "stage_state_missing"):
                        RULES.check(self.root)
        finally:
            exec_path.write_text(orig_exec, encoding="utf-8")

        identifier_cases = [
            ("workflow/routing.md", "Spec Gate", "spec_gate_identifier_missing"),
            ("skills/setup-requirement-workflow/assets/templates/claude-entry.md", "Spec Gate", "spec_gate_identifier_missing"),
            ("skills/feature-development/SKILL.md", "Spike", "spike_identifier_missing"),
            ("skills/feature-development/references/development-principles.md", "Contract-First", "contract_first_sdd_identifier_missing"),
            ("skills/setup-requirement-workflow/references/codex-adapter.md", "accepted:true", "async_receipt_identifier_missing"),
            ("workflow/handoff.md", "sessionID", "session_isolation_identifier_missing"),
            ("skills/setup-requirement-workflow/assets/templates/project-entry-light.md", "verify_feature.py", "verify_feature_gate_missing"),
        ]
        for rel, token, err in identifier_cases:
            with self.subTest(rel=rel, token=token):
                p = self.root / rel
                orig = p.read_text(encoding="utf-8")
                try:
                    p.write_text(orig.replace(token, "removed_token"), encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, err):
                        RULES.check(self.root)
                finally:
                    p.write_text(orig, encoding="utf-8")

        pointer_cases = [
            ("skills/requirement-analysis/SKILL.md", "../../templates/spec.md", "../../workflow/documents.md", "spec_or_task_template_pointer_missing"),
            ("skills/feature-development/SKILL.md", "../../templates/spec.md", "../../workflow/documents.md", "spec_or_task_template_pointer_missing"),
            ("agents/product-agent.md", "execution-contract.md#人工确认", "execution-contract.md", "confirmation_pointer_missing"),
            ("skills/feature-development/SKILL.md", "execution-contract.md#契约先行与分层验证", "execution-contract.md", "contract_verification_pointer_missing"),
            ("workflow/routing.md", "host-adapters.md#业务派发与降级路径", "execution-contract.md", "professional_delegation_pointer_missing"),
            ("skills/feature-development/SKILL.md", "execution-contract.md#项目验证入口", "execution-contract.md", "project_verification_pointer_missing"),
            ("skills/bug-fixing/SKILL.md", "execution-contract.md#项目验证入口", "execution-contract.md", "project_verification_pointer_missing"),
            ("skills/acceptance-testing/SKILL.md", "execution-contract.md#项目验证入口", "execution-contract.md", "project_verification_pointer_missing"),
            ("workflow/execution-contract.md", "../skills/project-verification/SKILL.md", "../templates/spec.md", "project_verification_pointer_missing"),
            ("skills/project-verification/SKILL.md", "../../templates/verification-skill.md", "../../templates/spec.md", "project_verification_pointer_missing"),
            ("workflow/host-adapters.md", "../skills/setup-requirement-workflow/references/agents-md-adapter.md#非具名独立协作", "../workflow/routing.md", "professional_delegation_pointer_missing"),
        ]
        for rel, ptr, replacement, err in pointer_cases:
            with self.subTest(rel=rel, pointer=ptr):
                p = self.root / rel
                orig = p.read_text(encoding="utf-8")
                try:
                    p.write_text(orig.replace(ptr, replacement), encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, err):
                        RULES.check(self.root)
                finally:
                    p.write_text(orig, encoding="utf-8")

    def test_runtime_hash_dead_words_self_reread_and_entry_structure(self):
        for rel, bad_text in (
            ("agents/testing-agent.md", "\n每次启动运行 scripts/package_digest.py 计算哈希\n"),
            ("skills/setup-requirement-workflow/assets/templates/role-body.md", "\n读取 codex-bootstrap.local.json 回执\n"),
            ("skills/setup-requirement-workflow/references/agents-md-adapter.md", "\n记录 native_role_probes 状态\n"),
        ):
            path = self.root / rel
            orig = path.read_text(encoding="utf-8")
            try:
                path.write_text(orig + bad_text, encoding="utf-8")
                with self.assertRaisesRegex(AssertionError, "runtime_hash_or_receipt_dead_word"):
                    RULES.check(self.root)
            finally:
                path.write_text(orig, encoding="utf-8")

        agent_path = self.root / "agents/testing-agent.md"
        orig_agent = agent_path.read_text(encoding="utf-8")
        try:
            agent_path.write_text(orig_agent + "\n先读 SKILL.md 再执行\n", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "subagent_self_reread_forbidden"):
                RULES.check(self.root)
        finally:
            agent_path.write_text(orig_agent, encoding="utf-8")

        entry_path = self.root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
        orig_entry = entry_path.read_text(encoding="utf-8")
        orig_agents = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        try:
            entry_path.write_text(
                orig_entry.replace("禁混用外部通用规格工作流 Skill，保留领域/工具 Skill。", "[路由](workflow/routing.md)"),
                encoding="utf-8",
            )
            self._sync_agents_managed_block()
            with self.assertRaisesRegex(AssertionError, "entry_forbids_consumer_relative_links"):
                RULES.check(self.root)

            entry_path.write_text(
                orig_entry.replace("## 需求协作入口", "## 需求协作入口（协议 5）"),
                encoding="utf-8",
            )
            self._sync_agents_managed_block()
            with self.assertRaisesRegex(AssertionError, "ceremonial_entry_label_forbidden"):
                RULES.check(self.root)
        finally:
            entry_path.write_text(orig_entry, encoding="utf-8")
            (self.root / "AGENTS.md").write_text(orig_agents, encoding="utf-8")

    def test_confirmation_hard_cap_table_checkbox_and_self_check_filler_banned(self):
        for cap in ("≤ 5 条", "<= 5 items", "最多 5 项", "五条以内"):
            for rel in ("templates/task.md", "templates/spec.md", "workflow/documents.md"):
                with self.subTest(cap=cap, path=rel):
                    path = self.root / rel
                    original = path.read_text(encoding="utf-8")
                    try:
                        path.write_text(original + f"\n本次请确认（{cap}）\n", encoding="utf-8")
                        with self.assertRaisesRegex(AssertionError, "confirmation_hard_cap_forbidden"):
                            RULES.check(self.root)
                    finally:
                        path.write_text(original, encoding="utf-8")

        for rel, bad, pattern in (
            ("templates/spec.md", "\n- **起草者自查**：已核对\n", "template_self_check_filler_forbidden"),
            ("templates/task.md", "\n## 自查清单\n", "template_self_check_filler_forbidden"),
            ("templates/spec.md", "\n| [ ] T1 | foo |\n", "table_checkbox_forbidden"),
        ):
            with self.subTest(path=rel, bad=bad):
                path = self.root / rel
                original = path.read_text(encoding="utf-8")
                try:
                    path.write_text(original + bad, encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, pattern):
                        RULES.check(self.root)
                finally:
                    path.write_text(original, encoding="utf-8")

    def test_crlf_entry_uses_disk_bytes_on_both_sides_of_comparison(self):
        entry = self.root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
        entry.write_bytes(entry.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
        result = RULES.check(self.root, self.root)
        self.assertEqual(result["entry_bytes"], entry.stat().st_size)
        self.assertEqual(result["selected_rule_utf8_bytes"]["delta"], 0)
        with self.assertRaisesRegex(AssertionError, "rule_size_not_reduced"):
            RULES.check(self.root, self.root, require_smaller=True)

    def test_equal_or_larger_rules_only_fail_when_reduction_is_requested(self):
        baseline = Path(self.scratch.name).resolve() / "baseline"
        shutil.copytree(self.root, baseline)
        rules = self.root / "skills/feature-development/SKILL.md"
        rules.write_text(rules.read_text(encoding="utf-8") + "\n补充说明。\n", encoding="utf-8")
        result = RULES.check(self.root, baseline)
        self.assertEqual(result["selected_rule_utf8_bytes"]["delta"], len("\n补充说明。\n".encode()))
        with self.assertRaisesRegex(AssertionError, "rule_size_not_reduced"):
            RULES.check(self.root, baseline, require_smaller=True)

    def test_protocol_and_optimizations_enforced(self):
        fw = self.root / "framework.yaml"
        orig_fw = fw.read_text(encoding="utf-8")
        try:
            fw.write_text(orig_fw.replace("protocol_version: 5", "protocol_version: 4"), encoding="utf-8")
            with self.assertRaises(AssertionError):
                RULES.check(self.root)
        finally:
            fw.write_text(orig_fw, encoding="utf-8")

        lock = self.root / "skills/setup-requirement-workflow/assets/templates/workflow.lock.yaml"
        orig_lock = lock.read_text(encoding="utf-8")
        try:
            lock.write_text(orig_lock.replace("protocol_version: 5", "protocol_version: 4"), encoding="utf-8")
            with self.assertRaises(AssertionError):
                RULES.check(self.root)
        finally:
            lock.write_text(orig_lock, encoding="utf-8")

        result = subprocess.run(
            [sys.executable, "-O", str(ROOT / "scripts/verify-rule-loading.py"), "--source-root", str(self.root)],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("assertions required", result.stderr)

    def test_role_host_semantic_reachability_excludes_defect_hardening_and_enforces_zero_orphans(self):
        res = RULES.check(self.root)
        rhr = res["role_host_reachability"]
        self.assertLessEqual(res["max_role_bytes"], 2800)
        self.assertGreater(res["context_budget"]["precompiled_role_links"], 0)
        for actor, targets in RULES.ROLE_HOST_SEMANTIC_TARGETS.items():
            max_hops = RULES.MAX_SEMANTIC_HOPS[actor]
            for tgt in targets:
                hops = rhr[actor][tgt]
                self.assertIsNotNone(hops, f"missing reachability: {actor} -> {tgt}")
                self.assertLessEqual(hops, max_hops, f"too many hops: {actor} -> {tgt} ({hops} > {max_hops})")

        # RT-P2-1: stripping 1-hop direct link from L2_bug/L2_development MUST fail immediately
        # even while workflow/routing.md still provides a 2-hop fallback!
        l2_only_strip = [
            "agents/bug-agent.md",
            "skills/bug-fixing/SKILL.md",
        ]
        l2_backups = {rel: (self.root / rel).read_text(encoding="utf-8") for rel in l2_only_strip}
        try:
            for rel, txt in l2_backups.items():
                (self.root / rel).write_text(
                    txt.replace("development-principles.md", "design-and-decomposition.md"),
                    encoding="utf-8",
                )
            with self.assertRaisesRegex(AssertionError, r"role_host_unreachable: L2_bug -> .*development-principles\.md \(hops=2, max=1\)"):
                RULES.check(self.root)
        finally:
            for rel, txt in l2_backups.items():
                (self.root / rel).write_text(txt, encoding="utf-8")

        # Positive check: defect-hardening link still exists, yet removing direct semantic links
        # from routing/execution-contract/bug-agent/bug-fixing MUST fail role_host_unreachable!
        dh = (self.root / "skills/defect-hardening/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("development-principles.md", dh)
        targets_to_strip = [
            "workflow/routing.md",
            "workflow/execution-contract.md",
            "agents/bug-agent.md",
            "skills/bug-fixing/SKILL.md",
        ]
        backups = {rel: (self.root / rel).read_text(encoding="utf-8") for rel in targets_to_strip}
        try:
            for rel, txt in backups.items():
                (self.root / rel).write_text(
                    txt.replace("development-principles.md", "design-and-decomposition.md"),
                    encoding="utf-8",
                )
            with self.assertRaisesRegex(AssertionError, "role_host_unreachable"):
                RULES.check(self.root)
        finally:
            for rel, txt in backups.items():
                (self.root / rel).write_text(txt, encoding="utf-8")

        # Zero-orphan check: an unlinked markdown doc in package must fail!
        orphan = self.root / "workflow/unlinked-orphan.md"
        orphan.write_text("# Unlinked Orphan\n", encoding="utf-8")
        try:
            with self.assertRaisesRegex(AssertionError, "orphan_package_markdown: workflow/unlinked-orphan.md"):
                RULES.check(self.root)
        finally:
            orphan.unlink()

        # Retired coordinator-agent.md and domain-modeling.md must be rejected if recreated.
        for retired_rel in (
            "agents/coordinator-agent.md",
            "skills/requirement-analysis/references/domain-modeling.md",
        ):
            retired_p = self.root / retired_rel
            retired_p.write_text("# retired\n", encoding="utf-8")
            try:
                with self.assertRaisesRegex(AssertionError, f"retired_path_present: {retired_rel}"):
                    RULES.check(self.root)
            finally:
                retired_p.unlink()

        # Precompiled role duplicate link between agents/*.md and SKILL.md must be caught.
        prod_agent = self.root / "agents/product-agent.md"
        orig_prod_agent = prod_agent.read_text(encoding="utf-8")
        try:
            prod_agent.write_text(
                orig_prod_agent + "\n重复引用 [澄清](../skills/requirement-analysis/references/clarification.md)\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(AssertionError, "precompiled_role_duplicate_link"):
                RULES.check(self.root)
        finally:
            prod_agent.write_text(orig_prod_agent, encoding="utf-8")

        # Precompiled role broken relative link must be caught.
        dev_agent = self.root / "agents/development-agent.md"
        orig_dev_agent = dev_agent.read_text(encoding="utf-8")
        try:
            dev_agent.write_text(orig_dev_agent + "\n见 [断链](../workflow/no-such-file.md)\n", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "linked_rule_missing|precompiled_role_broken_link"):
                RULES.check(self.root)
        finally:
            dev_agent.write_text(orig_dev_agent, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
