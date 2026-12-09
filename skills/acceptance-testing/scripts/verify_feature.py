#!/usr/bin/env python3
"""Deterministic stdlib gate for feature artifacts and differential write boundaries."""
from __future__ import annotations
import sys

sys.dont_write_bytecode = True

import argparse, fnmatch, hashlib, json, os, re, subprocess, tempfile, unicodedata  # noqa: E402
from pathlib import Path  # noqa: E402
from urllib.parse import unquote  # noqa: E402

MAX_TASK_LINES = 100
SPEC_GATE_STATES = {"pending_approval", "pending_req_approval"}
VERIFICATION_PASS_STATES = {"通过", "有条件通过"}

PLACEHOLDER_RE = re.compile(r"\{\{[^{}\n]+\}\}")
FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
CMT_INLINE_RE = re.compile(r"<!--[\s\S]*?(?:-->|$)|(?<!`)(`+)(?!`)(?:(?!\n\n)[\s\S])*?(?<!`)\1(?!`)")
INLINE_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
LIST_CB_RE = re.compile(r"^[ \t]*(?:>[ \t]*)*(?:[-+*]|\d+[.)])[ \t]+\[([ xX])\](?:[ \t]+(.*))?$", re.M)
TASK_ITEM_RE = re.compile(r"^[ \t]*[-*+][ \t]+\[([ xX])\](?:[ \t]+(.*))?$")
TABLE_CB_RE = re.compile(r"(?:\||<br\s*/?>)[ \t]*(?:[-+*][ \t]+)?\[[ xX]\](?=[ \t|]|$)|^[ \t]*\|.*\[[ xX]\].*$", re.M)
SPEC_MUT_RE = re.compile(r"^[ \t]*(?:(?:>[ \t]*|#{1,6}[ \t]+)\*{0,2}|\*{2})(?:阶段状态|批准记录|(?:验收|诊断)?结论状态)\*{0,2}[ \t]*[:：]", re.M)
VALID_STATUS_RE = re.compile(r"^(?:通过|失败|未执行|阻塞|不适用（[^）\n]+）)$")
VOLATILE_RE = re.compile(r"(?<![A-Za-z0-9_.-])(?:/private/tmp|/tmp|/var/folders)(?:/[^\s`｜|,;，；)）\"']*)?")
PERSIST_RE = re.compile(
  r"(?:^|[\s`])--[A-Za-z0-9][\w-]*|\b(?:unittest|pytest|python3?(?:\.\d+)?|npm|pnpm|yarn|cargo|go\s+test|mvn|gradle|make|bash|sh|zsh)\b"
  r"|[A-Za-z0-9_./-]+\.(?:py|sh|js|ts|go|rs|java|rb)\b|\b(?:verification|spec)\.md\b"
  r"|\b(?:evidence|tests|scripts|skills|workflow|agents|templates|docs|src|agent-features)/|\b[A-Za-z0-9_.-]*[A-Za-z][A-Za-z0-9_.-]*/[A-Za-z0-9_./-]*\.[A-Za-z0-9]+\b"
)
DEP_RE = re.compile(r"\[[^\]\n]*依赖[^\]\n]*\]|（[^）\n]*依赖[^）\n]*）|\([^)\n]*依赖[^)\n]*\)")
BRK_RE = re.compile(r"（[^）\n]*）|\([^)\n]*\)|\[[^\]\n]*\]")
RANGE_RE = re.compile(r"\bT-?(\d+)\s*(?:\.{2,3}|[-–—~～])\s*T-?(\d+)\b|\bT-?(\d+)\s*\.{2,3}\s*(\d+)\b")
SINGLE_RE = re.compile(r"\bT-?(\d+)\b")


class GateViolation(Exception):
  def __init__(self, error: str, **extra: object) -> None:
    super().__init__(error)
    self.error, self.extra = error, extra


def _req(ok: bool, err: str, **extra: object) -> None:
  if not ok:
    raise GateViolation(err, **extra)


class _Parser(argparse.ArgumentParser):
  def error(self, message: str) -> None:
    raise GateViolation(f"invalid_arguments:{message}")


def _nfc(s: str) -> str:
  return unicodedata.normalize("NFC", s)


def _unq(v: str) -> str:
  s = v.strip()
  return s[1:-1].strip() if len(s) >= 2 and s[0] == "`" and s[-1] == "`" and "`" not in s[1:-1] else s


def strip_code_and_comments(markdown_text: str, *, strip_inline_code: bool = False) -> str:
  lns, fc, fl = [], "", 0
  for raw in markdown_text.splitlines(keepends=True):
    nl, bd = ("\n" if raw.endswith(("\n", "\r")) else ""), raw.rstrip("\r\n")
    if not fc:
      m = FENCE_RE.match(bd)
      if m and (m.group(1)[0] == "~" or "`" not in m.group(2)):
        fc, fl = m.group(1)[0], len(m.group(1))
        lns.append(nl)
      else:
        lns.append(raw)
    else:
      if re.match(rf"^[ \t]*{re.escape(fc)}{{{fl},}}[ \t]*$", bd):
        fc, fl = "", 0
      lns.append(nl)
  return CMT_INLINE_RE.sub(lambda m: "\n" * m.group(0).count("\n") if (m.group(1) is None or strip_inline_code) else m.group(0), "".join(lns))


def split_table_cells(line: str) -> list[str]:
  s = line.strip()
  if not s.startswith("|"):
    return []
  mk = INLINE_RE.sub(lambda m: m.group(0).replace("|", "\x00"), s)
  pts = [p.replace("\x00", "|").replace(r"\|", "|").strip() for p in re.split(r"(?<!\\)\|", mk)]
  if pts and pts[0] == "":
    pts = pts[1:]
  if pts and pts[-1] == "" and mk.endswith("|") and not mk.endswith(r"\|"):
    pts = pts[:-1]
  return pts


def _tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
  res, lns, i = [], text.splitlines(), 0
  while i < len(lns):
    if lns[i].strip().startswith("|"):
      blk = []
      while i < len(lns) and lns[i].strip().startswith("|"):
        if r := split_table_cells(lns[i]):
          blk.append(r)
        i += 1
      if len(blk) >= 2 and all(re.match(r"^:?-{3,}:?$", c.strip()) for c in blk[1]):
        res.append((blk[0], blk[2:]))
    else:
      i += 1
  return res


def read_gate_input(path: Path, inputs: dict | None) -> str:
  data = path.read_bytes()
  if inputs is not None:
    digest = hashlib.sha256(data).hexdigest()
    _req(inputs.setdefault(path.absolute(), digest) == digest, f"gate_input_changed:{path}")
  return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _read_md(path: Path, name: str, *, cb_err: str | None = None, inputs=None) -> tuple[str, str, str]:
  _req(path.is_file(), f"missing_{name.replace('.', '_')}")
  try:
    raw = read_gate_input(path, inputs)
  except UnicodeDecodeError as exc:
    raise GateViolation(f"invalid_utf8:{name}:{exc}") from exc
  clean, no_in = strip_code_and_comments(raw), strip_code_and_comments(raw, strip_inline_code=True)
  if ph := PLACEHOLDER_RE.search(no_in):
    raise GateViolation(f"unresolved_template_placeholder:{name}:{ph.group(0)}")
  if cb_err and (LIST_CB_RE.search(no_in) or TABLE_CB_RE.search(no_in)):
    raise GateViolation(cb_err)
  return raw, clean, no_in


def _top(md: str) -> str:
  m = re.search(r"^[ \t]*##[ \t]+", md, re.M)
  return md[: m.start()] if m else md


def _sec(h_re: str, md: str, err: str) -> str:
  m = re.search(h_re, md, re.M)
  _req(m is not None, err)
  tail = md[m.end() :]
  nxt = re.search(r"^[ \t]*#{1,2}[ \t]+", tail, re.M)
  return tail[: nxt.start()] if nxt else tail


def _validate_spec(sp: Path, state: str, task_ids: set[str], inputs=None) -> str:
  _, clean, no_in = _read_md(sp, "spec.md", cb_err="spec_checkbox_forbidden", inputs=inputs)
  _req(not SPEC_MUT_RE.search(no_in), "spec_mutable_status_forbidden")
  criteria = _sec(r"^[ \t]*##[ \t]+1\..*$", clean, "missing_spec_section:1")
  sec2 = _sec(r"^[ \t]*##[ \t]+2\..*$", clean, "missing_spec_section:2")
  _req(bool(re.search(r"\bAC-\d+\b", clean)), "missing_spec_ac")
  tbls = _tables(sec2)
  utbls = [t for t in tbls if t[0] and re.search(r"单元|任务|\bunit\b", t[0][0], re.I)] or tbls
  sids: set[str] = set()

  def _exp(m: re.Match[str]) -> str:
    g1, g2, g3, g4 = m.groups()
    s, e = int(g1 or g3), int(g2 or g4)
    _req(s <= e and (e - s) <= 1000, f"task_spec_unit_mismatch:invalid_range_{s}_{e}")
    sids.update(f"T{k}" for k in range(s, e + 1))
    return " "

  for _, rows in utbls:
    for r in rows:
      if r:
        left = RANGE_RE.sub(_exp, strip_code_and_comments(BRK_RE.sub(" ", r[0])))
        sids.update(f"T{int(sm.group(1))}" for sm in SINGLE_RE.finditer(left))
  if not (state == "pending_req_approval" and not sids):
    _req(bool(sids) and sids == task_ids, f"task_spec_unit_mismatch:task={sorted(task_ids)},spec={sorted(sids)}")

  return criteria


DEFAULT_MAP = Path("verification/features/README.md")
CACHE = Path(".agents/requirement-workflow-cache")
MAP_LABEL = re.compile(r"feature[ -]?map|功能(?:地图|索引)|(?:项目)?验证(?:入口|索引|指针|说明|\s*skill)", re.I)
POINTER = re.compile(rf"(?:{MAP_LABEL.pattern}|项目验证)\s*(?:[:：]\s*|(?:见|指向)\s*|(?=[~\[]))", re.I)
LEGACY_GUIDE = re.compile(r"(?:^|/)verify-[^/]+/(?:SKILL|features/README)\.md$", re.I)
DEST = r'''(?:<([^<>\n]+)>|((?:[^\s()<>]|\([^\s()]*\))+))'''
TITLE = r'''(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?'''
DEFINITION = re.compile(r"^ {0,3}\[([^\]\n]+)\]:[ \t]*" + DEST + TITLE + r"[ \t]*$", re.M)
LINK = re.compile(r"(?<!\\)(!?)\[([^\]\n]*)\](?:\(\s*" + DEST + TITLE + r"\s*\)|\[([^\]\n]*)\]|(?![\[(]))")


def map_path(root: Path, rel: Path) -> Path:
  _req(not rel.is_absolute() and rel.suffix.lower() == ".md", f"invalid_map_path:{rel}")
  cur = root
  for part in rel.parts:
    cur = cur / part
    _req(not cur.is_symlink() or cur.exists(), f"dangling_map_path:{rel}")
    cur = cur.resolve()
    _req(cur.is_relative_to(root) and not cur.is_relative_to(root / CACHE), f"invalid_map_target:{rel}")
    if cur.exists() and (root / CACHE).exists():
      _req(not cur.samefile(root / CACHE), f"invalid_map_target:{rel}")
  _req(not cur.exists() or cur.is_file(), f"invalid_map_file:{rel}")
  _req(all(not p.exists() or p.is_dir() for p in cur.parents), f"invalid_map_parent:{rel}")
  return cur


def map_prose(raw: str) -> str:
  """Strip block code relative to its enclosing quotes and list items."""
  lines, containers = [], []
  quote = re.compile(r" {0,3}> ?")
  marker = re.compile(r" {0,3}(?:[-+*]|\d{1,9}[.)]) {1,4}(?! )")
  fence = None
  for line in raw.expandtabs(4).splitlines():
    for level, prefix in enumerate(containers):
      match = prefix.match(line)
      if match:
        line = line[match.end():]
      elif line.strip() or prefix is quote:
        del containers[level:]
        fence = None
        break
    if fence:
      if fence.fullmatch(line):
        fence = None
      continue
    while True:
      if match := quote.match(line):
        containers.append(quote)
      elif match := marker.match(line):
        containers.append(re.compile(" " * match.end()))
      else:
        break
      line = line[match.end():]
    if line.startswith("    "):
      continue
    opening = FENCE_RE.match(line)
    if opening and (opening[1][0] == "~" or "`" not in opening[2]):
      fence = re.compile(r" {0,3}" + opening[1][0] + "{%d,} *" % len(opening[1]))
    else:
      lines.append(line)
  return CMT_INLINE_RE.sub(lambda m: m[0] if m[1] else "\n" * m[0].count("\n"), "\n".join(lines))


def map_lines(raw: str):
  """Match references document-wide, preserving original line offsets for guide declarations."""
  prose = map_prose(raw)
  masked = CMT_INLINE_RE.sub(lambda m: re.sub(r"[^\n]", "~", m[0]), prose)
  def key(label):
    return " ".join(label.split()).casefold()
  definitions = {}
  for match in DEFINITION.finditer(masked):
    definitions.setdefault(key(match[1]), match[2] or match[3])
  for original, line in zip(prose.splitlines(), masked.splitlines()):
    if DEFINITION.fullmatch(line):
      continue
    links = {}
    for match in LINK.finditer(line):
      dest = match[3] or match[4] or definitions.get(key(match[5] or match[2]))
      if dest and not match[1]:
        links[match.start()] = (match[2], unquote(dest.partition("#")[0]))
    yield original, line, links


def links_to(raw, base, target):
  return any(link and not Path(link).is_absolute() and (base / link).resolve() == target
             for _, _, links in map_lines(raw) for _, link in links.values())


def declares_companion(task):
  names = {"spec.md", "verification.md"}
  for original, _, links in map_lines(task):
    if any(str(Path(dest)) in names for _, dest in links.values()):
      return True
    field = re.match(r"([^:：]+)[:：]\**\s*(.*)", original)
    if not field:
      continue
    label, value = field[1].strip(" *"), field[2]
    if label == "文档":
      paths = re.split(r"[|｜、,，]", value.removeprefix("见").lstrip())
    elif label.startswith(("目标与验收标准", "验收标准", "统一规格与架构契约")) and (ref := re.match(r"(?:参见|详见|见)\s*`([^`]+)`", value)):
      paths = [ref[1]]
    else:
      continue
    if any(str(Path(_unq(p).partition("#")[0])) in names for p in paths):
      return True
  return False


def map_pointer(root: Path, guide: Path, inputs=None) -> Path | None:
  if not guide.exists():
    return None
  raw = read_gate_input(guide, inputs)
  raw = re.sub(r"<!-- requirement-workflow:begin -->.*?<!-- requirement-workflow:end -->", "", raw, flags=re.S)
  refs = set()
  for original, line, links in map_lines(raw):
    for label, ref in links.values():
      if MAP_LABEL.search(label) or LEGACY_GUIDE.search(ref):
        refs.add(ref)
    for span in INLINE_RE.finditer(original):
      ref = span[0].strip("`")
      if LEGACY_GUIDE.search(ref):
        refs.add(ref)
    for marker in POINTER.finditer(line):
      pos = marker.end()
      if pos in links:
        refs.add(links[pos][1])
      else:
        literal = re.match(r"`([^`]+)`|([^\s，。；,;]+)", original[pos:])
        _req(literal and original[pos] != "[", f"invalid_map_pointer:{guide}")
        refs.add(literal[1] or literal[2])
  paths = set()
  for ref in refs:
    _req(ref.lower().endswith(".md") and not re.match(r"\w+:", ref), f"invalid_map_pointer:{guide}:{ref}")
    paths.add(map_path(root, guide.parent.relative_to(root) / ref))
  _req(len(paths) <= 1, "ambiguous_feature_map", candidates=sorted(map(str, paths)))
  return next(iter(paths), None)


def selected_index(root: Path, inputs=None) -> Path:
  explicit = map_pointer(root, root / "AGENTS.md", inputs)
  if explicit:
    if explicit.name.lower() == "skill.md":
      _req(explicit.is_file(), f"missing_map_guide:{explicit}")
      index = map_pointer(root, explicit, inputs)
      if index is None:
        index = map_path(root, (explicit.parent / "features/README.md").relative_to(root))
        _req(index.is_file(), f"missing_map_pointer:{explicit}")
      return index
    return explicit
  default = map_path(root, DEFAULT_MAP)
  if default.exists():
    return default
  legacy = list(root.glob(".agents/skills/verify-*/features/README.md"))
  _req(len(legacy) <= 1, "ambiguous_feature_map", candidates=sorted(map(str, legacy)))
  return map_path(root, legacy[0].relative_to(root)) if legacy else default


def check_map(root: Path, index: Path, entry: Path, prewrite: bool, allowed: list[str], inputs=None) -> dict:
  root = root.resolve()
  _req(root.is_dir(), f"repo_root_not_found:{root}")
  chosen = selected_index(root, inputs)
  supplied, target = map_path(root, index), map_path(root, entry)
  _req(supplied == chosen, "feature_map_index_mismatch", selected_index=str(chosen.relative_to(root)), supplied_index=str(index))
  _req(chosen != target, f"feature_map_entry_is_index:{entry}")
  if prewrite:
    for rel, actual in ((index, supplied), (entry, target)):
      _req(not allowed or all(_allowed(str(p), allowed) for p in (rel, actual.relative_to(root))), f"map_write_not_allowed:{rel}")
  else:
    content, _, _ = _read_md(chosen, str(index), inputs=inputs)
    _req(links_to(content, chosen.parent, target), f"feature_map_link_missing:{index}:{entry}")
    _, content, _ = _read_md(target, str(entry), inputs=inputs)
    _req(bool(content.strip()) and not PLACEHOLDER_RE.search(content), f"empty_map_entry:{entry}")
  return {"ok": True, "mode": "check-feature-map", "index": str(index), "entry": str(entry), "prewrite": prewrite}


def features_base(config, root):
  workspace = config.get("workspace", {})
  _req(isinstance(workspace, dict), f"invalid_workspace:{root}")
  base = workspace.get("features_dir", "agent-features")
  _req(isinstance(base, str) and base and not Path(base).is_absolute() and ".." not in Path(base).parts, "invalid_features_dir")
  owner = (root / base).resolve()
  _req(owner.is_relative_to(root) and not owner.is_relative_to(root / CACHE), "invalid_features_dir")
  return owner


def retained_ownership(root, feature, parser, expected):
  guide = root / "AGENTS.md"
  if guide.is_file():
    data = guide.read_bytes()
    if links_to(data.decode(), root, feature / "task.md"):
      proof = {"source": "AGENTS.md", "sha256": hashlib.sha256(data).hexdigest()}
      if expected is None or proof == expected:
        return proof
  git = ["git", "-C", str(root)]
  log = subprocess.run([*git, "log", "--format=%H", "--", "workflow.yaml"], capture_output=True, text=True)
  for revision in log.stdout.splitlines():
    if expected is not None and revision != expected.get("revision"):
      continue
    previous = subprocess.run([*git, "show", f"{revision}:./workflow.yaml"], capture_output=True)
    if previous.returncode == 0:
      try:
        if features_base(parser(previous.stdout.decode()), root) == feature.parent:
          proof = {"source": "git", "revision": revision, "sha256": hashlib.sha256(previous.stdout).hexdigest()}
          if expected is None or proof == expected:
            return proof
      except (GateViolation, ValueError):
        continue
  return None


def project_root(feature: Path, phase: str, inputs=None, expected=None):
  import runpy
  parser = runpy.run_path(str(Path(__file__).resolve().parents[2] / "setup-requirement-workflow/scripts/install_helper.py"))["parse_simple_yaml"]
  for root in feature.resolve().parents:
    config, lock = root / "workflow.yaml", root / "workflow.lock.yaml"
    guide = root / "AGENTS.md"
    if not (config.exists() or lock.exists() or (guide.is_file() and "<!-- requirement-workflow:begin -->" in guide.read_text(encoding="utf-8"))):
      continue
    _req(lock.is_file() and not lock.is_symlink(), f"invalid_project_lock:{root}")
    data = parser(read_gate_input(lock, inputs))
    pkg = data.get("package")
    source = data.get("source")
    _req(data.get("schema_version") == 1 and isinstance(pkg, dict) and pkg.get("name") == "multi-agent-requirement-workflow"
         and pkg.get("protocol_version") == 5 and isinstance(pkg.get("version"), str)
         and re.fullmatch("[0-9a-f]{64}", str(pkg.get("sha256"))) and isinstance(source, dict)
         and source.get("kind") in ("git", "manual", "self"), f"invalid_project_lock:{root}")
    kind, rev, loc = source["kind"], source.get("revision"), source.get("location")
    _req(isinstance(loc, str) and loc.strip() and
         ((kind == "self" and loc == "." and rev == "self") or (kind == "manual" and rev is None)
          or (kind == "git" and re.fullmatch("[0-9a-f]{40}", str(rev)))), f"invalid_project_lock:{root}")
    owner = features_base(parser(read_gate_input(config, inputs)) if config.exists() else {}, root)
    item = feature.resolve()
    _req(not item.is_relative_to(root / CACHE), f"feature_project_mismatch:{feature}")
    proof = None
    if item.parent != owner:
      proof = retained_ownership(root, item, parser, expected) if phase == "verified" else None
      _req(proof is not None, f"feature_project_mismatch:{feature}")
      if inputs is not None and proof["source"] == "AGENTS.md":
        inputs[guide] = proof["sha256"]
    return root, proof
  raise GateViolation(f"missing_project_lock:{feature}")


def check_ownership(feature):
  feature = feature.resolve()
  record = json.loads((feature / "delivery-receipt.json").read_bytes())
  _req(isinstance(record, dict), "invalid_receipt")
  expected = record.get("ownership")
  _req(expected is None or isinstance(expected, dict), "invalid_receipt_ownership")
  root, proof = project_root(feature, "verified", expected=expected)
  _req(record.get("task") == (feature / "task.md").relative_to(root).as_posix(), "receipt_task_mismatch")
  _req(expected == proof, "receipt_ownership_changed")
  return {"ok": True, "mode": "check-ownership"}


AC_ID = re.compile(r"(?<![A-Za-z0-9_-])AC-?\d+(?![A-Za-z0-9_-])")
COMMAND = re.compile(r"`(?:[A-Za-z./][\w./=-]* [^`\n]+|\./[\w./-]+|pytest|make)`|\b(?:python3?|node|make|npm|pytest|curl|GET|POST) [\w./-]+")
EXIT_CODE = re.compile(r"(?:^|[，,；;。`])\s*(?:exit(?:[ _-]?code)?|退出(?:码)?)\s*(?:[:：=]|均?为)?\s*(-?\d+)(?![\w.])", re.I)
OBSERVED = re.compile(r"(?:^|[\s`，,；;。])(?:实测|观测(?:结果)?|实际(?:输出)?|输出|observed|stdout)\s*[:：=]?\s*([^，,；;。\n]+)", re.I)


MISSING_RESULT = re.compile(
  r"(?:尚?未|没有|无法|没能|无需|待)(?:能|实际)?(?:运行|执行|验证|观[测察]|实测|采集|获[取得]|取得|记录|确认|补充?)"
  r"|\b(?:todo|tbd|n/a|not[ _-](?:run|observed|measured|available)|no (?:result|observation))\b", re.I)
# A bare number/unit or status code, an explicit field value, or literal UI/output text.
RESULT_VALUE = re.compile(r"""(?:[+-]?\d+(?:\.\d+)?(?:\s*[%°\w/]+)?|[A-Za-z][\w.-]*|[\w.-]+\s*[=:：]\s*\S.*|["“「].+["”」])""")
UI_ACTION = re.compile(r"(?:点击|输入|选择|滑动|打开|click|select|swipe)\s*[「“\"#][^，,；;。]+", re.I)


def action(record):
  # Match the operation itself, not a command mentioned in a static explanation.
  record = re.sub(r"^\s*(?:[-*]\s+|(?:执行|实跑|运行)[：:\s]*)?", "", record)
  return COMMAND.match(record) or UI_ACTION.match(record)


def run_observed(record, expected):
  codes = EXIT_CODE.findall(record)
  observation = OBSERVED.search(EXIT_CODE.sub("", record))
  if len(codes) != 1 or codes[0] not in expected or not observation:
    return False
  value = observation[1].strip(" \t`，,；;。：:=")
  return bool(RESULT_VALUE.fullmatch(value) and not MISSING_RESULT.search(value))


def business_evidence(rows, criteria, report):
  approved = set(AC_ID.findall(criteria))
  expected_codes = {}
  for line in criteria.splitlines():
    ids = set(AC_ID.findall(line))
    declared = re.search(r"\bexpected_exit=(-?\d+)\b", line)
    if len(ids) == 1 and declared:
      expected_codes[ids.pop()] = declared[1]
  for scope, status, evidence, *_ in rows:
    ids = approved.intersection(AC_ID.findall(scope))
    if _unq(status) != "通过" or not ids:
      continue
    expected = {expected_codes.get(ac, "0") for ac in ids}
    if len(expected) != 1:
      continue

    def inline(record):
      command = action(record)
      return command and run_observed(command.string[command.end():], expected)

    if inline(evidence):
      return True
    if "verification.md" in evidence and not EXIT_CODE.search(evidence):
      for _, checks in _tables(report):
        for check in checks:
          if (len(check) == 5 and _unq(check[3]) == "通过" and ids.intersection(AC_ID.findall(check[0]))
              and action(check[2]) and run_observed(check[4], expected)):
            return True
      for section in re.split(r"(?=^#{1,6} )", report, flags=re.M):
        heading, _, prose = section.partition("\n")
        if ids.intersection(AC_ID.findall(heading)) and any(
            inline(line) for line in prose.splitlines() if not line.lstrip().startswith("|")):
          return True
  return False


def map_rows(rows: list, root: Path, phase: str, criteria: str, report: str, inputs=None) -> None:
  declarations = [row for row in rows if _unq(row[0]) == "Feature Map"]
  _req(bool(declarations), "missing_feature_map_declaration")
  for _, status, evidence, *_ in declarations:
    if _unq(status).startswith("不适用（"):
      _req(len(declarations) == 1, "mixed_feature_map_declarations")
      continue
    pair = re.fullmatch(r"`([^`]+)`\s+`([^`]+)`", evidence)
    _req(pair is not None, "invalid_feature_map_declaration")
    check_map(root, Path(pair[1]), Path(pair[2]), phase == "spec-gate", [], inputs)
  if phase == "verified" and any(_unq(row[1]) == "通过" for row in declarations):
    _req(business_evidence(rows, criteria, report), "missing_business_ac_evidence")


def verify_feature_dir(feature_dir: Path, phase: str, *, archive: bool = False, receipt: bool = False) -> dict[str, object]:
  _req(not receipt or (phase == "verified" and not archive), "receipt_requires_verified_delivery")
  inputs = {} if receipt else None
  _req(not feature_dir.is_symlink(), f"symlink_rejected:{feature_dir.name}")
  _req(feature_dir.exists() and feature_dir.is_dir(), f"feature_dir_not_found:{feature_dir}")
  feature_dir = feature_dir.resolve()
  for rt, ds, fs in os.walk(feature_dir, followlinks=False):
    b = Path(rt)
    for d in ds:
      _req(not (b / d).is_symlink(), f"symlink_rejected:{d}")
    for f in fs:
      fp = b / f
      _req(not (fp.is_symlink() and (f.lower().endswith(".md") or fp.is_dir())), f"symlink_rejected:{f}")
  raw, clean, no_in = _read_md(feature_dir / "task.md", "task.md", inputs=inputs)
  lines = len(raw.splitlines())
  _req(lines <= MAX_TASK_LINES, f"task_lines_exceeded:{lines}")
  _req(not TABLE_CB_RE.search(no_in), "table_checkbox_forbidden")
  top = _top(clean)
  st = re.findall(r"^[ \t]*>[ \t]*\*\*阶段状态\*\*[ \t]*[:：][ \t]*(.*?)[ \t]*$", top, re.M)
  _req(len(st) == 1, "invalid_stage_state:missing_or_duplicate")
  state = _unq(st[0])
  _req((phase == "spec-gate" and state in SPEC_GATE_STATES) or (phase == "verified" and state == "verified"), f"invalid_stage_state:{state}")
  ap = re.findall(r"^[ \t]*>[ \t]*\*\*批准记录\*\*[ \t]*[:：][ \t]*(.*?)[ \t]*$", top, re.M)
  _req(len(ap) == 1 and bool(_unq(ap[0])), "invalid_approval_record:empty_or_missing")
  _req(phase != "spec-gate" or "待确认" in ap[0], "invalid_approval_record:missing_pending")
  _req(phase != "verified" or "待确认" not in ap[0], "invalid_approval_record:contains_pending")
  _req(phase != "verified" or not re.search(r"^[ \t]*#{1,6}[ \t]+本次请确认(?:\s|$)", clean, re.M), "confirmation_section_remaining")

  tasks, seen = [], set()
  for ln in clean.splitlines():
    if m := TASK_ITEM_RE.match(ln):
      mk, rest = m.group(1), (m.group(2) or "").strip()
      idm = SINGLE_RE.search(strip_code_and_comments(DEP_RE.sub(" ", rest), strip_inline_code=True))
      if idm is None and (lt := re.match(r"^`([^`\n]+)`", rest)):
        idm = SINGLE_RE.fullmatch(lt.group(1).strip())
      _req(idm is not None, f"missing_task_id:{rest[:40]}")
      tid = f"T{int(idm.group(1))}"
      _req(tid not in seen, f"duplicate_task_id:{tid}")
      seen.add(tid)
      tasks.append((tid, mk))
  _req(bool(tasks), "no_task_checkboxes")
  tids, unck = {t for t, _ in tasks}, [t for t, m in tasks if m == " "]
  _req(phase != "spec-gate" or bool(unck), "no_unchecked_tasks_in_spec_gate")
  _req(phase != "verified" or not unck, f"unchecked_tasks_remaining:{','.join(unck)}")

  vtbls = _tables(_sec(r"^[ \t]*##[ \t]+验证摘要与阻塞[ \t]*$", clean, "missing_verification_section"))
  _req(bool(vtbls) and bool(vtbls[0][1]), "empty_verification_table")
  passed = 0
  for row in vtbls[0][1]:
    _req(len(row) >= 3, "invalid_verification_table_row")
    sv, ev = _unq(row[1]), row[2].strip()
    _req(bool(VALID_STATUS_RE.match(sv)), f"invalid_table_status:{sv}")
    if phase == "verified":
      if sv == "通过":
        passed += int(archive or _unq(row[0]) != "Feature Map")
        _req(bool(_unq(ev)), "empty_verification_evidence")
      else:
        _req(sv.startswith("不适用（"), f"unverified_table_row:{sv}")
      _req(not (VOLATILE_RE.search(ev) and not PERSIST_RE.search(VOLATILE_RE.sub(" ", ev))), "volatile_evidence_only")
  _req(phase != "verified" or passed >= 1, "unverified_table_row:no_passed_rows")

  blk = re.findall(r"^[ \t]*[-*+]?[ \t]*\*\*当前阻塞\*\*[ \t]*[:：][ \t]*(.*?)[ \t]*$", clean, re.M)
  _req((len(blk) == 1 and _unq(blk[0]) == "无") if phase == "verified" else (bool(blk) and bool(_unq(blk[0]))), "active_blocker_remaining" if phase == "verified" else "missing_blocker_field")

  sp = feature_dir / "spec.md"
  cpx = sp.exists() or (feature_dir / "verification.md").exists() or declares_companion(raw)
  vc = ""
  if not cpx:
    nc = re.sub(r"^[ \t]*#{1,6}[ \t]+本次请确认(?:\s.*)?$(?:\n(?!^[ \t]*#{1,2}[ \t]+).*)*", "", clean, flags=re.M)
    if not archive:
      nc = re.split(r"^[ \t]*##[ \t]+验证摘要与阻塞[ \t]*$", nc, maxsplit=1, flags=re.M)[0]
    body = "\n".join(ln for ln in nc.splitlines() if not re.match(r"^[ \t]*#", ln) and not TASK_ITEM_RE.match(ln))
    _req(bool(re.search(r"\bAC-?\d+\b", body) or re.search(r"(?:验收标准|验收条件|\bAC\b)[^\n:：]*[:：][ \t]*\S+", body)), "missing_regular_ac")
  else:
    body = _validate_spec(sp, state, tids, inputs)
    if phase == "verified":
      _, vc, _ = _read_md(feature_dir / "verification.md", "verification.md", cb_err="verification_checkbox_forbidden", inputs=inputs)
      vst = re.findall(r"^[ \t]*>[ \t]*\*\*(?:验收)?结论状态\*\*[ \t]*[:：][ \t]*(.*?)[ \t]*$", _top(vc), re.M)
      _req(len(vst) == 1 and _unq(vst[0]) in VERIFICATION_PASS_STATES, f"verification_not_passed:{_unq(vst[0]) if len(vst) == 1 else 'missing'}")
  if not archive:
    root, ownership = project_root(feature_dir, phase, inputs)
    map_rows(vtbls[0][1], root, phase, body, vc, inputs)
  result = {"ok": True, "mode": "archive" if archive else "phase", "delivery": phase == "verified" and not archive, "phase": phase, "complex": cpx, "stage_state": state, "task_lines": lines, "tasks": sorted(tids, key=lambda x: int(x[1:]))}

  if not archive and phase == "verified":
    check_delivery_list(raw, clean, root, feature_dir.resolve(), inputs, body)
  if receipt:
    result["receipt"] = write_receipt(feature_dir.resolve(), root, result, inputs, ownership)
  return result


def unique_fields(pairs):
  result = {}
  for key, value in pairs:
    _req(key not in result, f"duplicate_checklist_field:{key}")
    result[key] = value
  return result


def check_delivery_list(raw, clean, root, feature, inputs, criteria):
  headings = list(re.finditer(r"^ {0,3}##[ \t]+交付清单[ \t]*$", clean, re.M))
  if not headings and inputs is None:
    return  # Legacy read-only verification.
  _req(len(headings) == 1, "expected_one_delivery_checklist")
  line = clean.count("\n", 0, headings[0].start())
  section = re.sub(r"^(?:[ \t]*\n)*", "", "\n".join(raw.splitlines()[line + 1:]))
  block = re.match(r"^ {0,3}(`{3,}|~{3,})json[ \t]*\n(.*?)\n {0,3}\1[ \t]*(?:\n|$)", section, re.S)
  _req(block is not None, "invalid_checklist_block")
  try:
    data = json.loads(block[2], object_pairs_hook=unique_fields)
  except json.JSONDecodeError as exc:
    raise GateViolation(f"invalid_checklist_json:{exc.msg}") from exc
  _req(isinstance(data, dict) and set(data) == {"files", "env"}, "invalid_checklist_fields")
  files, env = data["files"], data["env"]
  _req(isinstance(files, dict) and files, "empty_checklist_files")
  _req(isinstance(env, list), "invalid_checklist_env")
  approved = set(AC_ID.findall(criteria))
  for condition in env:
    _req(isinstance(condition, dict) and set(condition) == {"ac", "source", "expected"}
         and all(isinstance(v, str) and v.strip() and not PLACEHOLDER_RE.search(v)
                 for v in condition.values()), "invalid_checklist_env")
    ids = re.split(r"[、,，\s]+", condition["ac"].strip())
    _req(set(ids) <= approved, "unknown_checklist_ac")
  for name, digest in files.items():
    rel = Path(name)
    _req(name == rel.as_posix() and not rel.is_absolute() and ".." not in rel.parts
         and isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), f"invalid_checklist_file:{name}")
    path = root / rel
    real = path.resolve()
    _req(real.is_relative_to(root) and ".git" not in real.relative_to(root).parts
         and not real.is_relative_to(root / CACHE) and real != feature / "delivery-receipt.json"
         and path.is_file(), f"invalid_checklist_target:{name}")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    _req(actual == digest, f"checklist_digest_mismatch:{name}")
    if inputs is not None:
      _req(inputs.setdefault(path, actual) == actual, f"gate_input_changed:{name}")


def write_receipt(feature: Path, root: Path, result: dict, inputs: dict, ownership) -> str:
  target = feature / "delivery-receipt.json"
  _req(not target.is_symlink(), f"symlink_rejected:{target.name}")
  fingerprints = {}
  for path, digest in inputs.items():
    rel = path.relative_to(root).as_posix()
    _req(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"gate_input_changed:{rel}")
    fingerprints[rel] = digest
  if ownership and ownership["source"] == "git":
    _req(project_root(feature, "verified", expected=ownership) == (root, ownership), "receipt_ownership_changed")
  record = {"schema_version": 2, "task": (feature / "task.md").relative_to(root).as_posix(),
            "gate": result, "sha256": fingerprints}
  if ownership:
    record["ownership"] = ownership
  data = (json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
  if target.exists():
    _req(target.is_file(), f"invalid_receipt_target:{target.name}")
    if target.read_bytes() == data:
      return target.relative_to(root).as_posix()
  temp = tempfile.NamedTemporaryFile(dir=feature, prefix=".delivery-receipt-", delete=False)
  try:
    with temp:
      temp.write(data)
    os.replace(temp.name, target)
  finally:
    Path(temp.name).unlink(missing_ok=True)
  return target.relative_to(root).as_posix()


def _leaf(p: Path) -> Path:
  return p.parent.resolve() / p.name


def _rel(lf: Path, rr: Path) -> str:
  try:
    return _nfc(lf.relative_to(rr).as_posix())
  except ValueError:
    return _nfc(lf.as_posix())


def _dig(p: Path) -> dict[str, object]:
  if p.is_symlink():
    return {"sha256": "SYMLINK", "symlink_target": os.readlink(p)}
  if not p.exists():
    return {"sha256": "DELETED"}
  return {"sha256": hashlib.sha256(p.read_bytes()).hexdigest()} if p.is_file() else {"sha256": "DIR"}


def _git_entries(repo_root: Path, skip: Path | None) -> dict[str, dict[str, object]]:
  _req(repo_root.exists() and repo_root.is_dir(), f"repo_root_not_found:{repo_root}")
  pr = subprocess.run(["git", "-C", str(repo_root), "status", "-z", "--porcelain=v1", "-uall"], capture_output=True)
  _req(pr.returncode == 0, f"git_status_failed:{pr.stderr.decode('utf-8', 'replace').strip()}")
  rr = repo_root.resolve()
  srel = _rel(skip, rr) if skip is not None else None
  toks = [t for t in pr.stdout.split(b"\x00") if t]
  out: dict[str, dict[str, object]] = {}
  i = 0
  while i < len(toks):
    tok = toks[i]
    i += 1
    _req(len(tok) >= 4 and tok[2:3] == b" ", f"malformed_git_status_token:{tok!r}")
    xy, raw_r = tok[:2].decode("ascii", "replace"), tok[3:].decode("utf-8")
    rp, orig = _nfc(raw_r), None
    if "R" in xy or "C" in xy:
      _req(i < len(toks), f"missing_rename_source_for:{rp}")
      orig = _nfc(toks[i].decode("utf-8"))
      i += 1
    if srel is not None and rp == srel and orig is None:
      continue
    dk = repo_root / raw_r
    if not dk.is_symlink() and not dk.exists():
      dk = repo_root / rp
    out[rp] = {**_dig(dk), "status": xy, "orig_path": orig}
  return out


def _feat_files(repo_root: Path, fdir: Path | None, skip: Path | None) -> dict[str, dict[str, object]]:
  if fdir is None or (not fdir.exists() and not fdir.is_symlink()):
    return {}
  rr = repo_root.resolve()
  if fdir.is_symlink():
    lf = _leaf(fdir)
    return {_rel(lf, rr): _dig(fdir)} if lf != skip else {}
  out: dict[str, dict[str, object]] = {}
  for rt, ds, fs in os.walk(fdir, followlinks=False):
    b, br = Path(rt), Path(rt).resolve()
    for d in ds:
      dp, dl = b / d, br / d
      if dp.is_symlink() and dl != skip:
        out[_rel(dl, rr)] = _dig(dp)
    for f in fs:
      fp, fl = b / f, br / f
      if fl != skip:
        out[_rel(fl, rr)] = _dig(fp)
  return out


def write_snapshot(snap_path: Path, repo_root: Path, feature_dir: Path | None) -> dict[str, object]:
  skip = _leaf(snap_path)
  ge, ff = _git_entries(repo_root, skip), _feat_files(repo_root, feature_dir, skip)
  snap_path.parent.mkdir(parents=True, exist_ok=True)
  snap_path.write_text(json.dumps({"version": 1, "repo_root": _nfc(str(repo_root.resolve())), "feature_dir": _nfc(str(feature_dir)) if feature_dir is not None else None, "git_entries": ge, "feature_files": ff}, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
  return {"ok": True, "mode": "write-snapshot", "snapshot": _nfc(str(snap_path)), "git_entry_count": len(ge), "feature_file_count": len(ff)}


def _allowed(rel_path: str, patterns: list[str]) -> bool:
  norm = _nfc(rel_path)
  for raw in patterns:
    pat = _nfc(raw.strip().replace("\\", "/"))
    while pat.startswith("./"):
      pat = pat[2:]
    if not pat or pat == "/":
      continue
    base = pat.rstrip("/")
    if norm == base or (not any(c in pat for c in "*?[") and norm.startswith(base + "/")) or fnmatch.fnmatchcase(norm, pat):
      return True
  return False


def check_writes(repo_root: Path, since_path: Path | None, feature_dir: Path | None, allow_patterns: list[str]) -> dict[str, object]:
  skip = _leaf(since_path) if since_path is not None else None
  cur_git, chg = _git_entries(repo_root, skip), set()
  if since_path is None:
    for p, info in cur_git.items():
      chg.add(p)
      if isinstance(info.get("orig_path"), str) and info["orig_path"]:
        chg.add(str(info["orig_path"]))
  else:
    _req(since_path.is_file(), f"snapshot_not_found:{since_path}")
    try:
      snap = json.loads(since_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
      raise GateViolation(f"invalid_snapshot:{exc}") from exc
    _req(isinstance(snap, dict) and "git_entries" in snap, "invalid_snapshot_schema")
    og, of = snap.get("git_entries", {}), snap.get("feature_files", {})
    cf = _feat_files(repo_root, feature_dir or (Path(snap["feature_dir"]) if snap.get("feature_dir") else None), skip)
    for p in set(cur_git) | set(og):
      ci, oi = cur_git.get(p), og.get(p)
      if ci != oi:
        chg.add(_nfc(p))
        for it in (ci, oi):
          if isinstance(it, dict) and isinstance(it.get("orig_path"), str) and it["orig_path"]:
            chg.add(_nfc(str(it["orig_path"])))
    chg.update(_nfc(fp) for fp in (set(cf) | set(of)) if cf.get(fp) != of.get(fp))
  v = sorted(p for p in chg if not _allowed(p, allow_patterns))
  _req(not v, "unauthorized_write_detected", violations=v)
  return {"ok": True, "mode": "check-writes", "changed": sorted(chg), "violations": []}


def main(argv: list[str] | None = None) -> int:
  try:
    p = _Parser(prog="verify_feature.py")
    for fl in ("--feature-dir", "--write-snapshot", "--repo-root", "--since", "--index", "--entry"):
      p.add_argument(fl, type=Path, default=None)
    p.add_argument("--phase", choices=("spec-gate", "verified"), default=None)
    p.add_argument("--check-ownership", action="store_true")
    p.add_argument("--check-writes", action="store_true", default=False)
    p.add_argument("--check-feature-map", action="store_true")
    p.add_argument("--prewrite", action="store_true")
    p.add_argument("--check-archive", action="store_true")
    p.add_argument("--receipt", action="store_true", help="issue delivery-receipt.json on successful verified delivery")
    p.add_argument("--allow", nargs="+", action="extend", default=[])
    a = p.parse_args(argv)
    _req(sum([a.phase is not None, a.write_snapshot is not None, a.check_writes, a.check_feature_map, a.check_archive, a.check_ownership]) == 1, "invalid_arguments:must_select_exactly_one_mode")
    _req(a.check_feature_map or not (a.index or a.entry or a.prewrite), "invalid_arguments:unexpected_map_args")
    _req(not a.receipt or a.phase == "verified", "receipt_requires_verified_delivery")
    if a.check_ownership:
      _req(a.feature_dir and not (a.since or a.allow or a.repo_root), "invalid_arguments:ownership")
      res = check_ownership(a.feature_dir)
    elif a.check_feature_map:
      _req(a.repo_root and a.index and a.entry and not (a.since or a.feature_dir) and (a.prewrite or not a.allow), "invalid_arguments:invalid_map_args")
      res = check_map(a.repo_root, a.index, a.entry, a.prewrite, a.allow)
    elif a.phase or a.check_archive:
      _req(a.feature_dir and not (a.since or a.allow or a.repo_root), "invalid_arguments:invalid_phase_args")
      res = verify_feature_dir(a.feature_dir, a.phase or "verified", archive=a.check_archive, receipt=a.receipt)
    elif a.write_snapshot is not None:
      _req(a.repo_root is not None and a.since is None and not a.allow, "invalid_arguments:invalid_snapshot_args")
      res = write_snapshot(a.write_snapshot, a.repo_root, a.feature_dir)
    else:
      _req(a.repo_root is not None, "invalid_arguments:check_writes_requires_repo_root")
      res = check_writes(a.repo_root, a.since, a.feature_dir, a.allow)
    sys.stdout.write(json.dumps(res, ensure_ascii=False) + "\n")
    return 0
  except GateViolation as exc:
    sys.stderr.write(json.dumps({"ok": False, "error": exc.error, **exc.extra}, ensure_ascii=False) + "\n")
    return 2
  except (OSError, ValueError, RuntimeError) as exc:
    sys.stderr.write(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False) + "\n")
    return 2


if __name__ == "__main__":
  raise SystemExit(main())
