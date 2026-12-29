#!/usr/bin/env python3
"""Check Protocol 5 structure, links, tree purity, skill reachability, and context-path budgets (v4.0.0, stdlib only)."""

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import unicodedata  # noqa: E402
import urllib.parse  # noqa: E402
from collections import deque  # noqa: E402
from pathlib import Path  # noqa: E402

ENTRY_FILES = [
    "agents/product-agent.md",
    "agents/development-agent.md",
    "agents/testing-agent.md",
    "agents/bug-agent.md",
    "workflow/routing.md",
    "workflow/execution-contract.md",
    "workflow/documents.md",
    "workflow/handoff.md",
    "workflow/host-adapters.md",
    "workflow/config.md",
    "skills/requirement-analysis/SKILL.md",
    "skills/feature-development/SKILL.md",
    "skills/bug-fixing/SKILL.md",
    "skills/acceptance-testing/SKILL.md",
    "skills/setup-requirement-workflow/SKILL.md",
    "skills/project-verification/SKILL.md",
    "skills/setup-requirement-workflow/assets/templates/role-body.md",
    "skills/setup-requirement-workflow/assets/templates/project-entry-light.md",
]

# Context-path guardrails: strictly bound Always-On cold-start & precompiled subagent
# prompt bytes while keeping disk file count, on-demand skills/references, and CLI scripts uncapped.
MAX_ALWAYS_ON_ENTRY_LINES = 20
MAX_ALWAYS_ON_ENTRY_BYTES = 2400
MAX_CLAUDE_BRIDGE_BYTES = 800
MAX_PRECOMPILED_ROLE_BYTES = 2800

FORBIDDEN_RUNTIME_HASH_TERMS = (
    "package_digest",
    ".local.json",
    "codex-bootstrap",
    "bootstrap.md",
    "package.md",
    "sha256sum",
    "shasum",
    "hashlib.sha256",
    "安装回执",
    "native_role_probes",
    "zed-adapter.md",
)

RETIRED_PATHS = (
    "agents/coordinator-agent.md",
    "skills/requirement-analysis/references/domain-modeling.md",
    "skills/feature-development/assets/templates/implementation-plan.md",
    "skills/feature-development/assets/templates/technical-plan.md",
    "skills/feature-development/assets/templates/verification.md",
    "skills/acceptance-testing/assets/templates/test-report.md",
    "skills/requirement-analysis/assets/templates/requirements.md",
    "skills/feature-development/assets/templates/technical-design.md",
    "skills/issue-tracking/SKILL.md",
    "skills/setup-requirement-workflow/references/zed-adapter.md",
)

REQUIRED_FILES = (
    "templates/task.md",
    "templates/spec.md",
    "skills/acceptance-testing/assets/templates/verification.md",
    "skills/bug-fixing/assets/templates/bug-report.md",
    "skills/acceptance-testing/scripts/verify_feature.py",
    "skills/setup-requirement-workflow/references/agents-md-adapter.md",
)

OBSOLETE_WORKFLOW_TERMS = (
    "不增加统一人工阶段审批",
    "审查不新增统一人工批准",
    "小需求目标清楚即可执行，不强制再写需求稿和统一批准",
    "Lite / Standard / Complex",
    "Lite、Standard、Complex",
    "pending_design_approval",
    "req_approved",
    "STOP 1",
    "STOP 2",
    "requirements.md",
    "technical-design.md",
    "issue-tracking/SKILL.md",
)

STAGE_STATES_FULL = (
    "pending_approval",
    "ready_to_implement",
    "verified",
    "blocked",
    "pending_req_approval",
)
STAGE_STATES_CORE = (
    "pending_approval",
    "ready_to_implement",
    "verified",
)

HARD_CAP = re.compile(
    r"(?:[≤≦<]=?|不(?:得)?超过|最多|至多|上限|no more than|at most|max(?:imum)?(?:\s+of)?)\s*[5五]\s*"
    r"(?:条|个|项|items?|questions?|Qs?\b)|[5五]\s*(?:条|个|项)\s*以内",
    re.I,
)
SELF_CHECK_FILLER = re.compile(r"起草者自查|自查清单|自检清单|作者自检")
TABLE_CHECKBOX = re.compile(r"(?:\||<br\s*/?>)[ \t]*(?:[-+*][ \t]+)?\[[ xX]\](?=[ \t|]|$)", re.M)
NON_TASK_CHECKBOX = re.compile(
    r"^[ \t]*(?:>[ \t]*)*(?:[-+*]|\d+[.)])[ \t]+\[[ xX]\](?:[ \t]+|$)", re.M
)


def _load_install_helper(root: Path):
    hp = root / "skills/setup-requirement-workflow/scripts/install_helper.py"
    assert hp.is_file(), f"required_package_file_missing: {hp}"
    spec = importlib.util.spec_from_file_location("install_helper_gate", hp)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _iter_package_files(root: Path):
    for name in ("framework.yaml", "LICENSE"):
        p = root / name
        if p.is_file():
            yield p
    for directory in ("agents", "skills", "workflow", "templates"):
        base = root / directory
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if rel == "skills/system" or rel.startswith("skills/system/"):
                continue
            if p.name in {"__pycache__", ".DS_Store"} or p.suffix in {".pyc", ".pyo"}:
                raise AssertionError(f"dirty_package_artifact_present: {rel}")
            if p.is_dir():
                visible_children = [
                    child
                    for child in p.iterdir()
                    if child.relative_to(root).as_posix() != "skills/system"
                ]
                assert visible_children, f"empty_package_directory_present: {rel}"
                continue
            if p.is_file():
                yield p


def _strip_blocks_and_comments(markdown_text: str, *, strip_inline_code: bool = False) -> str:
    stripped = re.sub(r"```.*?```|~~~.*?~~~", "", markdown_text, flags=re.S)
    stripped = re.sub(r"<!--.*?-->", "", stripped, flags=re.S)
    if strip_inline_code:
        stripped = re.sub(r"`[^`\n]*`", "", stripped)
    return stripped


def _heading_anchors(markdown_text: str) -> set[str]:
    """Extract GitHub-Flavored Markdown heading anchors outside code fences and HTML comments."""
    stripped = _strip_blocks_and_comments(markdown_text, strip_inline_code=False)
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for match in re.finditer(r"(?m)^ {0,3}#{1,6}[ \t]+(.+?)[ \t]*#*$", stripped):
        raw = match.group(1)
        raw = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
        raw = raw.replace("`", "").strip().lower()
        raw = re.sub(r"[ \t]+", "-", raw)
        chars = [
            ch
            for ch in raw
            if ch in {"-", "_"} or unicodedata.category(ch)[0] in {"L", "N", "M"}
        ]
        slug = "".join(chars)
        if not slug:
            continue
        seen = counts.get(slug, 0)
        anchors.add(slug if seen == 0 else f"{slug}-{seen}")
        counts[slug] = seen + 1
    return anchors


def check_local_rule_links(root: Path) -> int:
    """Validate local Markdown file & GFM #anchor links across all package .md files."""
    resolved_root = root.resolve()
    anchor_cache: dict[Path, set[str]] = {}

    def get_anchors(md_path: Path) -> set[str]:
        rp = md_path.resolve()
        if rp not in anchor_cache:
            anchor_cache[rp] = _heading_anchors(rp.read_text(encoding="utf-8"))
        return anchor_cache[rp]

    checked = 0
    for path in _iter_package_files(root):
        if path.suffix != ".md":
            continue
        rel = path.relative_to(root).as_posix()
        raw_text = path.read_text(encoding="utf-8")
        stripped = _strip_blocks_and_comments(raw_text, strip_inline_code=True)
        for target in re.findall(r"\]\(([^)\s]+)\)", stripped):
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target):
                continue
            if "{" in target or target.startswith("<"):
                continue
            checked += 1
            if target.startswith("#"):
                anchor = urllib.parse.unquote(target[1:])
                if anchor:
                    assert anchor in get_anchors(path), f"linked_anchor_missing: {rel} -> {target}"
                continue
            file_part, sep, frag = target.partition("#")
            destination = (path.parent / urllib.parse.unquote(file_part)).resolve()
            try:
                destination.relative_to(resolved_root)
            except ValueError as exc:
                raise AssertionError(f"linked_rule_outside_package: {rel} -> {target}") from exc
            assert destination.is_file(), f"linked_rule_missing: {rel} -> {target}"
            if sep and frag and destination.suffix == ".md":
                anchor = urllib.parse.unquote(frag)
                assert anchor in get_anchors(destination), f"linked_anchor_missing: {rel} -> {target}"
    return checked


def _parse_skill_frontmatter(skill_text: str, rel: str) -> dict:
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", skill_text, flags=re.S)
    assert match is not None, f"skill_frontmatter_missing: {rel}"
    parsed: dict[str, str] = {}
    lines = match.group(1).splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        assert not raw[0].isspace() and ":" in raw, f"skill_frontmatter_invalid: {rel}"
        key, val = raw.split(":", 1)
        k = key.strip()
        v = val.strip()
        assert k and k not in parsed, f"skill_frontmatter_invalid: {rel}"
        if v in {">", "|", ">-", "|-", ">+", "|+"}:
            i += 1
            block: list[str] = []
            while i < len(lines) and (not lines[i].strip() or lines[i][0].isspace()):
                if lines[i].strip():
                    block.append(lines[i].strip())
                i += 1
            sep = "\n" if v.startswith("|") else " "
            parsed[k] = sep.join(block).strip()
            continue
        if len(v) >= 2 and v[0] == v[-1] and v[0] in {"'", '"'}:
            v = v[1:-1]
        parsed[k] = v
        i += 1
    return parsed


def _expand_braces(token: str) -> list[str]:
    match = re.search(r"\{([^{}]+)\}", token)
    if not match:
        return [token]
    prefix, body, suffix = token[: match.start()], match.group(1), token[match.end() :]
    if "," not in body:
        return [token]
    out: list[str] = []
    for item in body.split(","):
        out.extend(_expand_braces(f"{prefix}{item.strip()}{suffix}"))
    return out


_CACHE_PREFIX = ".agents/requirement-workflow-cache/<lock.sha256>/"
_INLINE_PKG_RE = re.compile(
    r"^(?:\.agents/requirement-workflow-cache/<lock\.sha256>/|(?:\.\./)*)(?:workflow|skills|agents|templates)/[^\s`*?<>\"]+?(?:#[^\s`\"']+)?$"
)


def _extract_and_validate_inline_refs(
    path: Path, raw_text: str, resolved_root: Path, get_anchors
) -> set[Path]:
    """Validate backtick/brace package paths in L1/workflow docs (ignoring fences & HTML comments)."""
    rel = path.relative_to(resolved_root).as_posix()
    stripped = _strip_blocks_and_comments(raw_text, strip_inline_code=False)
    targets: set[Path] = set()
    for span in re.findall(r"`([^`\n]+)`", stripped):
        tok = span.strip()
        if not _INLINE_PKG_RE.match(tok):
            continue
        for expanded in _expand_braces(tok):
            if "{" in expanded or "}" in expanded:
                continue
            file_part, sep, frag = expanded.partition("#")
            if file_part.startswith(_CACHE_PREFIX):
                clean = file_part[len(_CACHE_PREFIX) :]
                dest = (resolved_root / urllib.parse.unquote(clean)).resolve()
            elif file_part.startswith(("workflow/", "skills/", "agents/", "templates/")):
                dest = (resolved_root / urllib.parse.unquote(file_part)).resolve()
            else:
                dest = (path.parent / urllib.parse.unquote(file_part)).resolve()
            try:
                dest.relative_to(resolved_root)
            except ValueError as exc:
                raise AssertionError(f"inline_rule_outside_package: {rel} -> {expanded}") from exc
            assert dest.is_file(), f"inline_rule_missing: {rel} -> {expanded}"
            if sep and frag and dest.suffix == ".md":
                anchor = urllib.parse.unquote(frag)
                assert anchor in get_anchors(dest), f"inline_anchor_missing: {rel} -> {expanded}"
            targets.add(dest)
    return targets


def _bfs_distances(adj: dict[Path, set[Path]], seeds: list[Path]) -> dict[Path, int]:
    dist: dict[Path, int] = {}
    q: deque[Path] = deque()
    for s in seeds:
        rs = s.resolve()
        if rs not in dist:
            dist[rs] = 0
            q.append(rs)
    while q:
        cur = q.popleft()
        for nxt in adj.get(cur, ()):
            if nxt not in dist:
                dist[nxt] = dist[cur] + 1
                q.append(nxt)
    return dist


ROLE_HOST_SEMANTIC_TARGETS = {
    "L1_agents_md": (
        "templates/task.md",
        "templates/spec.md",
        "skills/acceptance-testing/assets/templates/verification.md",
        "skills/feature-development/references/development-principles.md",
        "skills/requirement-analysis/references/clarification.md",
        "skills/acceptance-testing/references/completion-gate.md",
        "skills/bug-fixing/references/systematic-debugging.md",
    ),
    "L2_product": (
        "templates/task.md",
        "templates/spec.md",
        "skills/requirement-analysis/references/clarification.md",
    ),
    "L2_development": (
        "templates/task.md",
        "templates/spec.md",
        "skills/feature-development/references/development-principles.md",
        "skills/feature-development/references/design-and-decomposition.md",
        "skills/feature-development/references/architecture-review.md",
    ),
    "L2_bug": (
        "skills/bug-fixing/references/systematic-debugging.md",
        "skills/bug-fixing/assets/templates/bug-report.md",
        "skills/feature-development/references/development-principles.md",
    ),
    "L2_testing": (
        "skills/acceptance-testing/references/completion-gate.md",
        "skills/acceptance-testing/references/benchmark-checklist.md",
        "skills/acceptance-testing/assets/templates/verification.md",
        "skills/feature-development/references/architecture-review.md",
    ),
}
MAX_SEMANTIC_HOPS = {
    "L1_agents_md": 2,
    "L2_product": 1,
    "L2_development": 1,
    "L2_bug": 1,
    "L2_testing": 1,
}


def _check_precompiled_role_links(
    root: Path, compiled_roles: dict[str, bytes], dummy_sha: str, get_anchors
) -> int:
    resolved_root = root.resolve()
    cache_decl = f"CACHE_ROOT=.agents/requirement-workflow-cache/{dummy_sha}/"
    checked = 0
    for rel, raw_bytes in sorted(compiled_roles.items()):
        native = raw_bytes.decode("utf-8")
        if rel.endswith(".toml"):
            m = re.search(r'developer_instructions = """\n([\s\S]*?)\n"""', native)
            assert m is not None, f"precompiled_role_body_missing: {rel}"
            body = m.group(1).replace(r'\"\"\"', '"""').replace(r"\\", "\\")
        else:
            assert "---\n\n" in native, f"precompiled_role_frontmatter_missing: {rel}"
            body = native.split("---\n\n", 1)[1]
        assert cache_decl in body, f"precompiled_role_cache_root_missing: {rel}"
        assert body.count(dummy_sha) == 1, f"precompiled_role_repeated_cache_sha: {rel}"
        stripped = _strip_blocks_and_comments(body, strip_inline_code=True)
        seen_targets: set[str] = set()
        for target in re.findall(r"\]\(([^)\s]+)\)", stripped):
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target):
                continue
            if target.startswith(("#", "<")) or "{" in target:
                continue
            assert not target.startswith(("../", "/")), f"precompiled_role_non_root_relative_link: {rel} -> {target}"
            assert dummy_sha not in target, f"precompiled_role_repeated_cache_sha_link: {rel} -> {target}"
            assert target not in seen_targets, f"precompiled_role_duplicate_link: {rel} -> {target}"
            seen_targets.add(target)
            file_part, sep, frag = target.partition("#")
            dest = (resolved_root / urllib.parse.unquote(file_part)).resolve()
            try:
                dest.relative_to(resolved_root)
            except ValueError as exc:
                raise AssertionError(f"precompiled_role_link_outside_package: {rel} -> {target}") from exc
            assert dest.is_file(), f"precompiled_role_broken_link: {rel} -> {target}"
            if sep and frag and dest.suffix == ".md":
                anchor = urllib.parse.unquote(frag)
                assert anchor in get_anchors(dest), f"precompiled_role_broken_anchor: {rel} -> {target}"
            checked += 1
    return checked


def _check_skills_and_reachability(
    root: Path, ih, pkg_files: list[Path], compiled_roles: dict[str, bytes], dummy_sha: str
) -> tuple[list[str], dict, dict, int]:
    resolved_root = root.resolve()
    precompiled_skills = {spec[1] for spec in ih.ROLES.values()}
    discovered_skills: dict[str, Path] = {}
    anchor_cache: dict[Path, set[str]] = {}

    def get_anchors(md_path: Path) -> set[str]:
        rp = md_path.resolve()
        if rp not in anchor_cache:
            anchor_cache[rp] = _heading_anchors(rp.read_text(encoding="utf-8"))
        return anchor_cache[rp]

    for path in pkg_files:
        rel = path.relative_to(root).as_posix()
        parts = rel.split("/")
        if len(parts) == 3 and parts[0] == "skills" and parts[2] == "SKILL.md":
            skill_name = parts[1]
            fm = _parse_skill_frontmatter(path.read_text(encoding="utf-8"), rel)
            assert fm.get("name") == skill_name, f"skill_frontmatter_name_mismatch: {rel}"
            desc = fm.get("description")
            assert isinstance(desc, str) and desc.strip(), (
                f"skill_frontmatter_description_missing: {rel}"
            )
            discovered_skills[skill_name] = path.resolve()

    inline_checked_rels = {
        "skills/setup-requirement-workflow/assets/templates/project-entry-light.md",
        "skills/setup-requirement-workflow/assets/templates/claude-entry.md",
    }
    adj: dict[Path, set[Path]] = {}
    for path in pkg_files:
        if path.suffix != ".md":
            continue
        rp = path.resolve()
        rel = path.relative_to(root).as_posix()
        raw_text = path.read_text(encoding="utf-8")
        edges = adj.setdefault(rp, set())
        stripped = _strip_blocks_and_comments(raw_text, strip_inline_code=True)
        for target in re.findall(r"\]\(([^)\s]+)\)", stripped):
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith(("#", "<")) or "{" in target:
                continue
            file_part = target.partition("#")[0]
            dest = (path.parent / urllib.parse.unquote(file_part)).resolve()
            if dest.is_relative_to(resolved_root):
                edges.add(dest)
        if rel in inline_checked_rels or rel.startswith("workflow/"):
            edges.update(_extract_and_validate_inline_refs(rp, raw_text, resolved_root, get_anchors))

    l1_entry = (resolved_root / "skills/setup-requirement-workflow/assets/templates/project-entry-light.md").resolve()
    l1_claude = (resolved_root / "skills/setup-requirement-workflow/assets/templates/claude-entry.md").resolve()
    role_seeds: dict[str, list[Path]] = {
        logical: [
            (resolved_root / f"agents/{spec[0]}.md").resolve(),
            (resolved_root / f"skills/{spec[1]}/SKILL.md").resolve(),
        ]
        for logical, spec in ih.ROLES.items()
    }
    all_cold_roots = [l1_entry, l1_claude, *(p for seeds in role_seeds.values() for p in seeds)]
    global_dist = _bfs_distances(adj, all_cold_roots)

    on_demand_skills = sorted(name for name in discovered_skills if name not in precompiled_skills)
    for skill_name in on_demand_skills:
        skill_path = discovered_skills[skill_name]
        assert skill_path in global_dist, f"orphan_on_demand_skill: skills/{skill_name}/SKILL.md"

    # Zero-orphan check for ALL package Markdown files (installer templates are consumed by install_helper.py).
    installer_tpl_prefix = "skills/setup-requirement-workflow/assets/templates/"
    for path in pkg_files:
        if path.suffix != ".md":
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith(installer_tpl_prefix):
            continue
        assert path.resolve() in global_dist, f"orphan_package_markdown: {rel}"

    # Semantic reachability matrix: explicitly strip outgoing edges of defect-hardening/SKILL.md
    # so non-hardening tasks can never rely on defect-hardening as a pseudo-reachability detour.
    dh_path = (resolved_root / "skills/defect-hardening/SKILL.md").resolve()
    semantic_adj = {k: (set() if k == dh_path else set(v)) for k, v in adj.items()}
    sem_dists = {
        "L1_agents_md": _bfs_distances(semantic_adj, [l1_entry]),
        **{f"L2_{lg}": _bfs_distances(semantic_adj, seeds) for lg, seeds in role_seeds.items()},
    }
    role_host_reachability: dict[str, dict[str, int]] = {}
    for actor, targets in ROLE_HOST_SEMANTIC_TARGETS.items():
        actor_map: dict[str, int] = {}
        max_hops = MAX_SEMANTIC_HOPS[actor]
        for rel_target in targets:
            tpath = (resolved_root / rel_target).resolve()
            hops = sem_dists[actor].get(tpath)
            assert hops is not None and hops <= max_hops, (
                f"role_host_unreachable: {actor} -> {rel_target} (hops={hops}, max={max_hops})"
            )
            actor_map[rel_target] = hops
        role_host_reachability[actor] = actor_map

    precompiled_links_checked = _check_precompiled_role_links(
        root, compiled_roles, dummy_sha, get_anchors
    )

    l1_dist = _bfs_distances(adj, [l1_entry])
    role_dists = {lg: _bfs_distances(adj, seeds) for lg, seeds in role_seeds.items()}
    tracked_targets = {
        **{f"skills/{n}/SKILL.md": discovered_skills[n] for n in on_demand_skills},
        "skills/acceptance-testing/references/benchmark-checklist.md": (
            resolved_root / "skills/acceptance-testing/references/benchmark-checklist.md"
        ).resolve(),
    }
    bfs_hops = {
        rel_key: {
            "L1_entry": l1_dist.get(tpath),
            **{f"L2_{lg}": role_dists[lg].get(tpath) for lg in sorted(role_dists)},
        }
        for rel_key, tpath in tracked_targets.items()
    }
    return on_demand_skills, bfs_hops, role_host_reachability, precompiled_links_checked


def check(root: Path, baseline: Path = None, *, require_smaller: bool = False) -> dict:
    assert (root / "LICENSE").is_file(), "required_package_file_missing: LICENSE"
    assert (root / "framework.yaml").is_file(), "required_package_file_missing: framework.yaml"
    for rel in RETIRED_PATHS:
        assert not (root / rel).exists(), f"retired_path_present: {rel}"
    assert not (root / "skills/issue-tracking").exists(), "retired_path_present: skills/issue-tracking"
    for rel in ENTRY_FILES:
        assert (root / rel).is_file(), f"linked_rule_missing: {rel}"
    for rel in REQUIRED_FILES:
        assert (root / rel).is_file(), f"required_file_missing: {rel}"
    texts = {p: (root / p).read_text(encoding="utf-8") for p in ENTRY_FILES}

    ih = _load_install_helper(root)

    # 1. Version & Protocol Schema (100% stdlib parse_simple_yaml)
    framework = ih.parse_simple_yaml((root / "framework.yaml").read_text(encoding="utf-8"))
    lock = ih.parse_simple_yaml(
        (root / "skills/setup-requirement-workflow/assets/templates/workflow.lock.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert framework["schema_version"] == 1
    assert framework["name"] == "multi-agent-requirement-workflow"
    assert isinstance(framework["version"], str) and framework["version"].strip()
    assert framework["version"] == "4.0.0", f"version_mismatch: framework.yaml -> {framework['version']}"
    assert type(framework["protocol_version"]) is int and framework["protocol_version"] == 5
    assert lock["package"]["protocol_version"] == framework["protocol_version"]

    for meta_name in ("README.md", "AGENTS.md"):
        meta_path = root / meta_name
        if meta_path.is_file():
            meta_text = meta_path.read_text(encoding="utf-8")
            assert (
                framework["version"] in meta_text
                and all(old not in meta_text for old in ("1.0.", "v1.", "2.0.", "v2."))
            ), f"version_mismatch: {meta_name}"

    # 2. Check tree purity, stratify context paths, and enforce Always-On / precompiled budgets.
    pkg_files = list(_iter_package_files(root))
    pkg_file_count = len(pkg_files)
    pkg_total_bytes = sum(p.stat().st_size for p in pkg_files)
    pkg_doc_bytes = sum(p.stat().st_size for p in pkg_files if p.suffix != ".py")
    pkg_script_bytes = pkg_total_bytes - pkg_doc_bytes
    dummy_sha = "0" * 64
    compiled_roles = ih._build_roles(root, ["codex", "claude-code", "opencode"], dummy_sha)
    max_role_bytes = max(len(v) for v in compiled_roles.values())
    agents = {rel: body for rel, body in texts.items() if rel.startswith("agents/")}
    for rel, body in agents.items():
        assert "SKILL.md" not in body, f"subagent_self_reread_forbidden: {rel}"

    entry_path = "skills/setup-requirement-workflow/assets/templates/project-entry-light.md"
    entry = texts[entry_path]
    entry_lines = entry.splitlines()
    entry_bytes = (root / entry_path).stat().st_size
    assert "```" not in entry, "entry_forbids_inline_code_blocks"
    assert not re.search(r"\]\((?:workflow|skills|agents|templates)/", entry), (
        "entry_forbids_consumer_relative_links"
    )
    assert "## 需求协作入口" in entry, "entry_heading_missing"
    assert "verify_feature.py" in entry, "verify_feature_gate_missing: project-entry-light.md"

    claude_entry_path = "skills/setup-requirement-workflow/assets/templates/claude-entry.md"
    claude_entry = (root / claude_entry_path).read_text(encoding="utf-8")
    claude_entry_bytes = (root / claude_entry_path).stat().st_size
    for ceremonial in ("你是需求协作框架", "协议 4", "协议 5"):
        assert ceremonial not in entry, f"ceremonial_entry_label_forbidden: {ceremonial}"
        assert ceremonial not in claude_entry, f"ceremonial_claude_label_forbidden: {ceremonial}"

    project_entry_path = root / "AGENTS.md"
    if project_entry_path.is_file():
        project_entry = project_entry_path.read_text(encoding="utf-8")
        begin_marker = "<!-- requirement-workflow:begin -->"
        end_marker = "<!-- requirement-workflow:end -->"
        assert begin_marker in project_entry and end_marker in project_entry, (
            "project_entry_managed_markers_missing"
        )
        b_idx = project_entry.index(begin_marker)
        e_idx = project_entry.index(end_marker) + len(end_marker)
        managed_block = project_entry[b_idx:e_idx] + "\n"
        assert managed_block == entry, "project_entry_managed_block_drift"

    # The two command decisions must belong to the missing-cache table.
    policy_header = ["锁定缓存未恢复时", "项目命令"]
    for block in _strip_blocks_and_comments(entry).split("\n\n"):
        cells = [line.strip().strip("|").split("|") for line in block.splitlines()]
        rows = [[cell.strip() for cell in row] for row in cells]
        if rows and rows[0] == policy_header:
            break
    else:
        raise AssertionError("missing_cache_command_policy: header")
    assert len(rows) == 4 and len(rows[1]) == 2, "missing_cache_command_policy: table"
    assert all(re.fullmatch(r":?-{3,}:?", cell) for cell in rows[1]), "missing_cache_command_policy: separator"
    assert sorted(rows[2:]) == sorted([
        ["用户可见行为验证", "阻塞，禁止执行"],
        ["普通小修的例行回归", "执行相关测试"],
    ]), "missing_cache_command_policy: routes"


    role = texts["skills/setup-requirement-workflow/assets/templates/role-body.md"]
    assert "framework_cache_missing" in role
    for ceremonial in ("你是需求协作框架", "当前宿主原生名称为", "协议 4", "协议 5"):
        assert ceremonial not in role, f"ceremonial_role_label_forbidden: {ceremonial}"
    for inline_slot in ("{{cache_dir}}", "{{role_content}}", "{{skill_content}}"):
        assert inline_slot in role, f"precompiled_role_slot_missing: {inline_slot}"

    # 3. Template Orthogonality & Format Redlines
    task_tpl = (root / "templates/task.md").read_text(encoding="utf-8")
    for req in ("阶段状态", "批准记录", "本次请确认", "- [ ]"):
        assert req in task_tpl, f"task_template_missing: {req}"

    spec_tpl = (root / "templates/spec.md").read_text(encoding="utf-8")
    for forbidden_status in ("阶段状态", "批准记录", "结论状态"):
        assert forbidden_status not in spec_tpl, (
            f"spec_template_mutable_status_forbidden: {forbidden_status}"
        )
    for required_heading in ("## 1. 目标、边界与验收标准", "## 2. 架构取舍、接口契约与单元切分"):
        assert required_heading in spec_tpl, f"spec_template_section_missing: {required_heading}"

    for report_rel in (
        "skills/acceptance-testing/assets/templates/verification.md",
        "skills/bug-fixing/assets/templates/bug-report.md",
    ):
        report_text = (root / report_rel).read_text(encoding="utf-8")
        assert "结论状态" in report_text, f"template_first_screen_status_missing: {report_rel}"

    for non_task_rel in (
        "templates/spec.md",
        "skills/acceptance-testing/assets/templates/verification.md",
        "skills/bug-fixing/assets/templates/bug-report.md",
    ):
        non_task_text = (root / non_task_rel).read_text(encoding="utf-8")
        assert not NON_TASK_CHECKBOX.search(non_task_text), (
            f"non_task_template_checkbox_forbidden: {non_task_rel}"
        )

    for path in pkg_files:
        if path.suffix != ".md":
            continue
        rel = path.relative_to(root).as_posix()
        body = path.read_text(encoding="utf-8")
        assert not HARD_CAP.search(unicodedata.normalize("NFKC", body)), (
            f"confirmation_hard_cap_forbidden: {rel}"
        )
        assert not TABLE_CHECKBOX.search(body), f"table_checkbox_forbidden: {rel}"
        for dead in FORBIDDEN_RUNTIME_HASH_TERMS:
            assert dead not in body, f"runtime_hash_or_receipt_dead_word: {rel} -> {dead}"
        for term in OBSOLETE_WORKFLOW_TERMS:
            assert term not in body, f"obsolete_workflow_term: {rel} -> {term}"
        if ("/assets/templates/" in rel or rel.startswith("templates/")) and (
            "setup-requirement-workflow" not in rel
        ):
            assert not SELF_CHECK_FILLER.search(body), (
                f"template_self_check_filler_forbidden: {rel}"
            )

    # 4. Key Mechanism Identifiers Bound to Authoritative Files
    execution = texts["workflow/execution-contract.md"]
    routing = texts["workflow/routing.md"]
    documents = texts["workflow/documents.md"]
    handoff = texts["workflow/handoff.md"]
    host_adapter = texts["workflow/host-adapters.md"]

    for rel, body in (
        ("workflow/execution-contract.md", execution),
        ("workflow/documents.md", documents),
        ("templates/task.md", task_tpl),
    ):
        for state in STAGE_STATES_FULL:
            assert state in body, f"stage_state_missing: {rel} -> {state}"
    for state in STAGE_STATES_CORE:
        assert state in entry, f"stage_state_missing: project-entry-light.md -> {state}"

    for rel, body in (
        ("workflow/routing.md", routing),
        ("workflow/execution-contract.md", execution),
        ("skills/setup-requirement-workflow/assets/templates/project-entry-light.md", entry),
        ("skills/setup-requirement-workflow/assets/templates/claude-entry.md", claude_entry),
    ):
        assert "Spec Gate" in body, f"spec_gate_identifier_missing: {rel}"

    for rel, body in (
        ("workflow/routing.md", routing),
        ("workflow/execution-contract.md", execution),
        ("skills/feature-development/SKILL.md", texts["skills/feature-development/SKILL.md"]),
    ):
        assert "Spike" in body, f"spike_identifier_missing: {rel}"

    dev_principles = (
        root / "skills/feature-development/references/development-principles.md"
    ).read_text(encoding="utf-8")
    for rel, body in (
        ("workflow/execution-contract.md", execution),
        ("skills/feature-development/SKILL.md", texts["skills/feature-development/SKILL.md"]),
        ("skills/feature-development/references/development-principles.md", dev_principles),
    ):
        assert "Contract-First" in body and "SDD" in body, (
            f"contract_first_sdd_identifier_missing: {rel}"
        )

    codex_adapter = (
        root / "skills/setup-requirement-workflow/references/codex-adapter.md"
    ).read_text(encoding="utf-8")
    for rel, body in (
        ("skills/setup-requirement-workflow/assets/templates/project-entry-light.md", entry),
        ("workflow/execution-contract.md", execution),
        ("skills/setup-requirement-workflow/references/codex-adapter.md", codex_adapter),
    ):
        assert "accepted:true" in body, f"async_receipt_identifier_missing: {rel}"

    opencode_adapter = (
        root / "skills/setup-requirement-workflow/references/opencode-adapter.md"
    ).read_text(encoding="utf-8")
    for rel, body in (
        ("workflow/handoff.md", handoff),
        ("agents/testing-agent.md", texts["agents/testing-agent.md"]),
        ("skills/setup-requirement-workflow/references/opencode-adapter.md", opencode_adapter),
    ):
        assert "sessionID" in body, f"session_isolation_identifier_missing: {rel}"

    for rel, body in (
        ("workflow/execution-contract.md", execution),
        ("workflow/documents.md", documents),
        ("workflow/handoff.md", handoff),
        ("skills/acceptance-testing/SKILL.md", texts["skills/acceptance-testing/SKILL.md"]),
    ):
        assert "verify_feature.py" in body, f"verify_feature_gate_missing: {rel}"

    # 5. Topological Link, Skill Frontmatter, Role×Host Semantic Reachability & 0-Orphan Check
    local_rule_links = check_local_rule_links(root)

    for stage in ("requirement-analysis", "feature-development"):
        rel = f"skills/{stage}/SKILL.md"
        body = texts[rel]
        assert "../../templates/spec.md" in body and "../../templates/task.md" in body, (
            f"spec_or_task_template_pointer_missing: {rel}"
        )

    assert "assets/templates/verification.md" in texts["skills/acceptance-testing/SKILL.md"], (
        "report_template_pointer_missing: skills/acceptance-testing/SKILL.md"
    )
    assert "assets/templates/bug-report.md" in texts["skills/bug-fixing/SKILL.md"], (
        "report_template_pointer_missing: skills/bug-fixing/SKILL.md"
    )

    on_demand_skills, bfs_hops, role_host_reachability, precompiled_role_links = (
        _check_skills_and_reachability(root, ih, pkg_files, compiled_roles, dummy_sha)
    )

    for stage in ("requirement-analysis", "feature-development", "acceptance-testing", "bug-fixing"):
        rel = f"skills/{stage}/SKILL.md"
        assert "../../workflow/documents.md#人读文档格式" in texts[rel], (
            f"document_format_pointer_missing: {rel}"
        )

    confirmation_consumers = [p for p in ENTRY_FILES if p.startswith("agents/")]
    for path in confirmation_consumers:
        assert "execution-contract.md#人工确认" in texts[path], f"confirmation_pointer_missing: {path}"

    design_decomp = (
        root / "skills/feature-development/references/design-and-decomposition.md"
    ).read_text(encoding="utf-8")
    for rel, body in (
        ("skills/acceptance-testing/SKILL.md", texts["skills/acceptance-testing/SKILL.md"]),
        ("skills/bug-fixing/SKILL.md", texts["skills/bug-fixing/SKILL.md"]),
        ("skills/feature-development/SKILL.md", texts["skills/feature-development/SKILL.md"]),
        ("skills/feature-development/references/design-and-decomposition.md", design_decomp),
    ):
        assert "execution-contract.md#契约先行与分层验证" in body, (
            f"contract_verification_pointer_missing: {rel}"
        )
    for rel in ("skills/feature-development/SKILL.md", "skills/bug-fixing/SKILL.md", "skills/acceptance-testing/SKILL.md"):
        assert "execution-contract.md#项目验证入口" in texts[rel], f"project_verification_pointer_missing: {rel}"
    skill_path = "skills/project-verification/SKILL.md"
    for source, body, pointer in (
        ("project-entry-light.md", entry, f".agents/requirement-workflow-cache/<lock.sha256>/{skill_path}"),
        ("workflow/execution-contract.md", execution, f"](../{skill_path})"),
        (skill_path, texts[skill_path], "](../../templates/verification-skill.md)"),
    ):
        assert pointer in body, f"project_verification_pointer_missing: {source}"

    for path, body, pointer in [
        ("workflow/routing.md", routing, "host-adapters.md#业务派发与降级路径"),
        (
            "workflow/host-adapters.md",
            host_adapter,
            "../skills/setup-requirement-workflow/references/codex-adapter.md#无具名选择参数时的业务独立协作",
        ),
        (
            "workflow/host-adapters.md",
            host_adapter,
            "../skills/setup-requirement-workflow/references/agents-md-adapter.md#非具名独立协作",
        ),
    ]:
        assert f"]({pointer})" in body, f"professional_delegation_pointer_missing: {path}"

    for source, body, pointer in (
        ("project-entry-light.md", entry, ".agents/requirement-workflow-cache/<lock.sha256>/skills/blast-radius/SKILL.md"),
        ("project-entry-light.md", entry, "skills/{defect-hardening,verification-maintenance}/SKILL.md"),
        ("workflow/routing.md", routing, "../skills/blast-radius/SKILL.md"),
        ("workflow/routing.md", routing, "../skills/feature-development/references/design-and-decomposition.md"),
        ("workflow/routing.md", routing, "../skills/feature-development/references/architecture-review.md"),
        ("skills/feature-development/SKILL.md", texts["skills/feature-development/SKILL.md"], "../blast-radius/SKILL.md"),
        ("skills/bug-fixing/SKILL.md", texts["skills/bug-fixing/SKILL.md"], "../blast-radius/SKILL.md"),
        ("agents/testing-agent.md", texts["agents/testing-agent.md"], "../skills/acceptance-testing/references/benchmark-checklist.md"),
        ("workflow/routing.md", routing, "../skills/defect-hardening/SKILL.md"),
        ("workflow/execution-contract.md", execution, "../skills/defect-hardening/SKILL.md"),
        ("workflow/handoff.md", handoff, "../skills/defect-hardening/SKILL.md"),
        ("workflow/routing.md", routing, "../skills/verification-maintenance/SKILL.md"),
        ("workflow/execution-contract.md", execution, "../skills/verification-maintenance/SKILL.md"),
        ("skills/project-verification/SKILL.md", texts[skill_path], "../verification-maintenance/SKILL.md"),
        ("workflow/execution-contract.md", execution, "../skills/acceptance-testing/references/benchmark-checklist.md"),
    ):
        assert pointer in body, f"lifecycle_skill_pointer_missing: {source} -> {pointer}"

    # 6. Always-On & Precompiled-Role Context-Path Guardrails (disk file count & on-demand docs stay uncapped)
    assert len(entry_lines) <= MAX_ALWAYS_ON_ENTRY_LINES, (
        f"always_on_entry_lines_exceeded: {len(entry_lines)} > {MAX_ALWAYS_ON_ENTRY_LINES}"
    )
    assert entry_bytes <= MAX_ALWAYS_ON_ENTRY_BYTES, (
        f"always_on_entry_bytes_exceeded: {entry_bytes} > {MAX_ALWAYS_ON_ENTRY_BYTES}"
    )
    assert claude_entry_bytes <= MAX_CLAUDE_BRIDGE_BYTES, (
        f"claude_bridge_bytes_exceeded: {claude_entry_bytes} > {MAX_CLAUDE_BRIDGE_BYTES}"
    )
    assert max_role_bytes <= MAX_PRECOMPILED_ROLE_BYTES, (
        f"precompiled_role_bytes_exceeded: {max_role_bytes} > {MAX_PRECOMPILED_ROLE_BYTES}"
    )

    always_on_paths = {entry_path, claude_entry_path}
    precompiled_source_paths = {
        "skills/setup-requirement-workflow/assets/templates/role-body.md",
        "skills/setup-requirement-workflow/assets/templates/native-codex.toml",
        "skills/setup-requirement-workflow/assets/templates/native-claude-code.md",
        "skills/setup-requirement-workflow/assets/templates/native-opencode.md",
        "skills/setup-requirement-workflow/assets/templates/codex-registry.toml",
        *(f"agents/{spec[0]}.md" for spec in ih.ROLES.values()),
        *(f"skills/{spec[1]}/SKILL.md" for spec in ih.ROLES.values()),
    }
    attention_tax_paths = sorted(always_on_paths | precompiled_source_paths)

    def _on_demand_bytes(base: Path) -> int:
        return sum(
            p.stat().st_size
            for p in _iter_package_files(base)
            if p.suffix != ".py"
            and p.relative_to(base).as_posix() not in (always_on_paths | precompiled_source_paths)
        )

    on_demand_doc_bytes = _on_demand_bytes(root)
    on_demand_before = _on_demand_bytes(baseline) if baseline is not None else None

    before = (
        sum((baseline / p).stat().st_size for p in attention_tax_paths)
        if baseline is not None
        else None
    )
    after = sum((root / p).stat().st_size for p in attention_tax_paths)
    if require_smaller:
        assert before is not None, "size_baseline_required"
        assert after < before, f"rule_size_not_reduced: {before} -> {after}"

    return dict(
        framework=framework,
        protocol=framework["protocol_version"],
        entry_files=len(texts),
        entry_lines=len(entry_lines),
        entry_bytes=entry_bytes,
        max_agent_lines=max(len(body.splitlines()) for body in agents.values()),
        max_role_bytes=max_role_bytes,
        package_file_count=pkg_file_count,
        package_total_bytes=pkg_total_bytes,
        package_doc_bytes=pkg_doc_bytes,
        package_script_bytes=pkg_script_bytes,
        local_rule_links=local_rule_links,
        context_budget=dict(
            always_on_entry_lines=len(entry_lines),
            always_on_entry_lines_budget=MAX_ALWAYS_ON_ENTRY_LINES,
            always_on_entry_bytes=entry_bytes,
            always_on_entry_bytes_budget=MAX_ALWAYS_ON_ENTRY_BYTES,
            claude_bridge_bytes=claude_entry_bytes,
            claude_bridge_bytes_budget=MAX_CLAUDE_BRIDGE_BYTES,
            max_precompiled_role_bytes=max_role_bytes,
            precompiled_role_bytes_budget=MAX_PRECOMPILED_ROLE_BYTES,
            precompiled_role_bytes={k: len(v) for k, v in sorted(compiled_roles.items())},
            on_demand_doc_bytes=on_demand_doc_bytes,
            on_demand_skill_count=len(on_demand_skills),
            on_demand_skills=on_demand_skills,
            bfs_hops=bfs_hops,
            role_host_reachability=role_host_reachability,
            precompiled_role_links=precompiled_role_links,
            executable_script_bytes=pkg_script_bytes,
            package_file_count_uncapped=True,
        ),
        role_host_reachability=role_host_reachability,
        scenarios=[
            "protocol5-pure-runtime-package-dual-root-parity",
            "precompiled-inline-roles-zero-self-reread",
            "deterministic-verify-feature-gate-integration",
            "universal-agents-md-host-and-dead-word-elimination",
            "zero-third-party-stdlib-yaml-and-gfm-anchor-reachability",
            "context-path-budget-and-uncapped-on-demand-skills",
            "true-bfs-reachability-and-inline-pointer-validation",
        ],
        selected_rule_utf8_bytes=dict(
            layer="always_on_and_precompiled_role_sources",
            before=before,
            after=after,
            delta=after - before if before is not None else None,
            reduction_required=require_smaller,
        ),
        on_demand_doc_utf8_bytes=dict(
            before=on_demand_before,
            after=on_demand_doc_bytes,
            delta=on_demand_doc_bytes - on_demand_before if on_demand_before is not None else None,
        ),
        scope="structural, topological, tree-purity, true-BFS skill-reachability, and always-on context-path budget invariants",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--baseline-root", type=Path, help="optional complete baseline for size reporting")
    parser.add_argument("--require-smaller", action="store_true", help="require size reduction vs baseline")
    args = parser.parse_args()
    if not __debug__:
        parser.error("assertions required; do not use -O")
    if args.require_smaller and args.baseline_root is None:
        parser.error("--require-smaller requires --baseline-root")
    baseline = args.baseline_root.resolve() if args.baseline_root is not None else None
    print(
        json.dumps(
            check(args.source_root.resolve(), baseline, require_smaller=args.require_smaller),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
