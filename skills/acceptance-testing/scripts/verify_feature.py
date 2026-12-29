#!/usr/bin/env python3
import sys
sys.dont_write_bytecode = True
import argparse, fnmatch, hashlib, json, os, re, runpy, shlex, subprocess, tempfile, unicodedata
from decimal import Decimal
from pathlib import Path
from urllib.parse import unquote

SG_ST = {"pending_approval", "pending_req_approval"}
ALL_ST = SG_ST | {"ready_to_implement", "verified", "blocked"}
PH_RE = re.compile(r"\{\{[^{}\n]+\}\}")
FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
CI_RE = re.compile(r"<!--[\s\S]*?(?:-->|$)|(?<!`)(`+)(?!`)(?:(?!\n\n)[\s\S])*?(?<!`)\1(?!`)")
INLINE_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
LCB_RE = re.compile(r"^[ \t]*(?:>[ \t]*)*(?:[-+*]|\d+[.)])[ \t]+\[([ xX])\](?:[ \t]+(.*))?$", re.M)
TI_RE = re.compile(r"^[ \t]*[-*+][ \t]+\[([ xX])\](?:[ \t]+(.*))?$")
TCB_RE = re.compile(r"(?:\||<br\s*/?>)[ \t]*(?:[-+*][ \t]+)?\[[ xX]\](?=[ \t|]|$)|^[ \t]*\|.*\[[ xX]\].*$", re.M)
SMUT_RE = re.compile(r"^[ \t]*(?:(?:>[ \t]*|#{1,6}[ \t]+)\*{0,2}|\*{2})(?:阶段状态|批准记录|(?:验收|诊断)?结论状态)\*{0,2}[ \t]*[:：]", re.M)
VST_RE = re.compile(r"^(?:通过|失败|未执行|阻塞|不适用（[^）\n]+）)$")
VOL_RE = re.compile(r"(?<![A-Za-z0-9_.-])(?:/private/tmp|/tmp|/var/folders)(?:/[^\s`｜|,;，；)）\"']*)?")
PERS_RE = re.compile(
 r"(?:^|[\s`])--[A-Za-z0-9][\w-]*|\b(?:unittest|pytest|python3?(?:\.\d+)?|npm|pnpm|yarn|cargo|go\s+test|mvn|gradle|make|bash|sh|zsh)\b"
 r"|[A-Za-z0-9_./-]+\.(?:py|sh|js|ts|go|rs|java|rb)\b|\b(?:verification|spec)\.md\b"
 r"|\b(?:evidence|tests|scripts|skills|workflow|agents|templates|docs|src|agent-features)/|\b[A-Za-z0-9_.-]*[A-Za-z][A-Za-z0-9_.-]*/[A-Za-z0-9_./-]*\.[A-Za-z0-9]+\b"
)
DEP_RE = re.compile(r"\[[^\]\n]*依赖[^\]\n]*\]|（[^）\n]*依赖[^）\n]*）|\([^)\n]*依赖[^)\n]*\)")
BRK_RE = re.compile(r"（[^）\n]*）|\([^)\n]*\)|\[[^\]\n]*\]")
RNG_RE = re.compile(r"\bT-?(\d+)\s*(?:\.{2,3}|[-–—~～])\s*T-?(\d+)\b|\bT-?(\d+)\s*\.{2,3}\s*(\d+)\b")
SNG_RE = re.compile(r"\bT-?(\d+)\b")
REG_H_RE = re.compile(r"^ {0,3}##[ \t]+目标(?:[、，,\s/与及和]*(?:AC|验收标准|范围|边界|文档))*[ \t]*$", re.M)
ACD_RE = re.compile(r"^[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(?:\*{0,2}(?:目标与)?验收(?:标准|条件)(?:[（(]AC[)）])?\*{0,2}[ \t]*[:：][ \t]*)?[*`]*(AC-?\d+)[*`]*(?=$|[\s:：、，,。；;（(\[｜|-])")
ACT_RE = re.compile(r"^[ \t]*(?:件|列|项|条|个|次|行|秒|分|元|字节|文件|阶段|轮|步|章|关|帧|倍|路|套|张|种|类|组|处|点|页|表|包|仓|%|(?:ms|s|kb|mb|gb|b)\b)", re.I)
DEFAULT_MAP, CACHE = Path("verification/features/README.md"), Path(".agents/requirement-workflow-cache")
REC, VER = "delivery-receipt.json", "verification.md"
H64 = re.compile("[0-9a-f]{64}").fullmatch
MLBL = re.compile(r"feature[ -]?map|功能(?:地图|索引)|(?:项目)?验证(?:入口|索引|指针|说明|\s*skill)", re.I)
PTR_RE = re.compile(rf"(?:{MLBL.pattern}|项目验证)\s*(?:[:：]\s*|(?:见|指向)\s*|(?=[~\[]))", re.I)
LEG_RE = re.compile(r"(?:^|/)verify-[^/]+/(?:SKILL|features/README)\.md$", re.I)
_DST, _TTL = r'''(?:<([^<>\n]+)>|((?:[^\s()<>]|\([^\s()]*\))+))''', r'''(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?'''
DEFN_RE = re.compile(r"^ {0,3}\[([^\]\n]+)\]:[ \t]*" + _DST + _TTL + r"[ \t]*$", re.M)
LINK_RE = re.compile(r"(?<!\\)(!?)\[([^\]\n]*)\](?:\(\s*" + _DST + _TTL + r"\s*\)|\[([^\]\n]*)\]|(?![\[(]))")
AC_ID = re.compile(r"(?<![A-Za-z0-9_-])AC-?\d+(?![A-Za-z0-9_-])")
CMD_RE = re.compile(r"`(?:[A-Za-z./][\w./=-]* [^`\n]+|\./[\w./-]+|pytest|make)`|\b(?:python3?|node|make|npm|pytest|curl|GET|POST) [\w./-]+")
EXIT_RE = re.compile(r"(?:^|[，,；;。`])\s*(?:exit(?:[ _-]?code)?|退出(?:码)?)\s*(?:[:：=]|均?为)?\s*(-?\d+)(?![\w.])", re.I)
OBS_RE = re.compile(r"(?:^|[\s`，,；;。])(?:实测|观测(?:结果)?|实际(?:输出)?|输出|observed|stdout)\s*[:：=]?\s*([^，,；;。\n]+)", re.I)
MISS_RE = re.compile(r"(?:尚?未|没有|无法|没能|无需|待)(?:能|实际)?(?:运行|执行|验证|观[测察]|实测|采集|获[取得]|取得|记录|确认|补充?)|\b(?:todo|tbd|n/a|not[ _-](?:run|observed|measured|available)|no (?:result|observation))\b", re.I)
RVAL_RE = re.compile(r"""(?:[+-]?\d+(?:\.\d+)?(?:\s*[%°\w/]+)?|[A-Za-z][\w.-]*|[\w.-]+\s*[=:：]\s*\S.*|["“「].+["”」])""")
UI_RE = re.compile(r"(?:点击|输入|选择|滑动|打开|click|select|swipe)\s*[「“\"#][^，,；;。]+", re.I)

class GateViolation(Exception):
 def __init__(self, error, **extra):
  super().__init__(error)
  self.error, self.extra = error, extra

ERROR_HINTS = {
 "missing_task_md": "在 <feature-dir> 创建 task.md（参考 templates/task.md），补齐阶段状态、批准记录、目标与 AC、任务进度及验证摘要。",
 "missing_spec_md": "复杂事项需在 <feature-dir> 创建 spec.md（参考 templates/spec.md），或移除 task.md 中对 spec.md/verification.md 的伴随声明。",
 "missing_verification_md": "复杂事项进入 verified 前需由独立验收会话创建 verification.md（或单轨原样归档带编号外部终审裁定块）。",
 "unresolved_template_placeholder": "将报错指出的 {{...}} 模板占位符替换为真实内容后再重跑门禁。",
 "task_lines_exceeded": "精简 task.md 至 100 行以内（将冗长设计或明细移入 spec.md / verification.md，仅留摘要与链接）。",
 "invalid_stage_state": "检查 task.md 顶部 > **阶段状态**（spec-gate 需 pending_approval/pending_req_approval，verified 需 verified，且仅出现 1 次）。",
 "invalid_approval_record:empty_or_missing": "在 task.md 顶部保留且仅保留 1 行 > **批准记录**：待确认（或获批原话与 scope-v1）。",
 "invalid_approval_record:missing_pending": "spec-gate 阶段 task.md 的 > **批准记录** 须包含“待确认”。",
 "invalid_approval_record:contains_pending": "verified 阶段须将 task.md 的 > **批准记录** 改为批准日期、原话约束与同行 <!-- scope-v1=<64hex> -->，移除“待确认”。",
 "invalid_approval_record": "修正 task.md 顶部 > **批准记录** 以匹配当前阶段要求。",
 "confirmation_section_remaining": "获批进入 verified 前须删除 task.md 中的 ## 本次请确认 章节。",
 "missing_approval_scope_digest": "先运行 --phase spec-gate 获取 scope_sha256，并在 task.md 的 > **批准记录** 同行追加 <!-- scope-v1=<64hex> -->。",
 "duplicate_approval_scope_digest": "task.md 的 > **批准记录** 行仅允许保留 1 个 scope-v1=<64hex> 摘要。",
 "invalid_approval_scope_digest": "确认 scope-v1=<64hex> 为 --phase spec-gate 输出的 64 位小写十六进制 SHA-256。",
 "approval_scope_mismatch": "范围相对批准摘要已变更；若为授权续改请重跑 --phase spec-gate 并在批准行尾加 Δ [AC-xx] 与新 scope-v1，否则还原未授权修改。",
 "missing_delta_approval_record": "相对上次交付回执范围已变，须在 task.md 批准行尾追加 Δ [授权AC或范围/全文] 并更新 scope-v1。",
 "missing_delta_authorized_ac": "在 Δ [...] 中写明具体授权 AC（如 Δ [AC-02]）或“范围”/“全文”。",
 "unauthorized_delta_ac_change": "本次修改涉及未在 Δ [...] 授权的 AC，请还原多余改动或获批后补入 Δ [...] 。",
 "unauthorized_delta_prose_change": "本次修改变更了非 AC 正文说明，请还原或获批后在 Δ [...] 中声明“范围”/“全文”。",
 "no_task_checkboxes": "在 task.md 的 ## 任务进度 添加至少 1 条带编号任务（如 - [ ] T1 [AC-01]：...）。",
 "no_unchecked_tasks_in_spec_gate": "spec-gate 阶段 task.md 须保留至少 1 条未勾选 [ ] 任务项。",
 "unchecked_tasks_remaining": "verified 阶段须完成全部任务并在 task.md 中勾选为 [x]。",
 "missing_task_id": "为报错任务行补齐编号（如 T1 或 T-01）。",
 "duplicate_task_id": "合并或重编 task.md 中重复的 T 编号，保证唯一。",
 "task_spec_unit_mismatch": "对齐 task.md 与 spec.md §2 单元表的 T 编号集合（支持 T1..T3 展开）。",
 "unassigned_implementation_ac": "将报错列出的 AC 分配到 spec.md §2 业务实施单元（纯写 verification.md 的验收单元不计实施覆盖）。",
 "missing_implementation_unit": "在 spec.md §2 单元表中添加至少 1 个业务/测试代码实施单元。",
 "unknown_ac_reference": "核对未知 AC 编号，确保其已在 spec.md §1（或常规 task.md 目标节）正式声明。",
 "missing_feature_map_declaration": "在 task.md 验证表添加 | Feature Map | 通过 | `<索引.md>` `<条目.md>` | 或 | Feature Map | 不适用（原因） | ... |。",
 "invalid_feature_map_declaration": "将 Feature Map 证据写成两个反引号相对路径 `<索引.md>` `<条目.md>`，或状态改为 不适用（原因）。",
 "feature_map_link_missing": "在 Feature Map 索引中添加指向目标条目 .md 的有效 Markdown 链接。",
 "unverified_ac": "在验证明细表（常规 task.md / 复杂 verification.md）中补充报错 AC 的实测通过记录。",
 "missing_counterexample": "在验证明细表单列至少 1 行以“反例”开头、使用独立操作与结果的通过记录（复制主路径无效）。",
 "counterexample_not_passed": "反例行状态必须为 通过，不得填 不适用 或其他状态。",
 "invalid_counterexample_evidence": "反例行须包含真实命令/界面操作、明确 exit=N 与非占位实测输出。",
 "invalid_ac_evidence": "AC 实测行须包含真实命令/界面操作、匹配预期退出码（默认 exit=0，负向可注 expected_exit=N）及非占位实测值。",
 "ac_result_mismatch": "实测输出与已批 AC 预期值不符，请修复实现后重测，严禁篡改预期。",
 "ambiguous_ac_result": "该 AC 实测记录含零个或多个实测值，请分行实测并仅保留 1 个明确实测值。",
 "missing_verification_detail_table": "在 verification.md 中添加含检查/验收/AC/实测首列与五态状态列的实测明细表。",
 "verification_not_passed": "确保 verification.md 顶部 > **验收结论状态** 为 通过/有条件通过（或外部裁定 本地合入裁定 为 GO 且未闭环缺陷无阻塞项）。",
 "verification_detail_not_passed": "将 verification.md 明细表中未通过项修复复验至 通过（或合法 不适用（原因））。",
 "invalid_table_status": "表格状态列仅允许五态枚举：通过 | 失败 | 未执行 | 阻塞 | 不适用（原因），请修正非法状态值。",
 "verification_summary_conflict": "对齐 task.md 验证摘要表与 verification.md 明细表中同一 AC 的状态。",
 "duplicate_verification_ac_row": "原位合并 verification.md 重复 AC 行（旧失败记入文字说明，明细表每 AC 仅留最新 1 行）。",
 "duplicate_verification_status_header": "在 verification.md 顶部仅保留 1 个 > **验收结论状态** 行，删除重复状态头。",
 "expected_one_delivery_checklist": "在 task.md 末尾添加且仅保留 1 个 ## 交付清单 章节及 ```json 代码块。",
 "invalid_checklist_block": "在 task.md ## 交付清单 下紧邻放置 ```json ... ``` 代码块。",
 "invalid_checklist_json": "修复 task.md ## 交付清单 中的 JSON 语法错误（检查引号、逗号与重复键）。",
 "invalid_checklist_fields": "交付清单 JSON 仅允许 files（对象，配 --since/--since-rev 时可为 {}）与 env（数组，无跨环境断言填 []）。",
 "empty_checklist_files": "在交付清单 files 中填入受验文件 SHA-256，或配合 --since/--since-rev <开工前基线> 自动采集。",
 "invalid_checklist_env": "无跨环境版本断言请填 \"env\": []；有则每项须含非空 ac、source、expected 字符串且无 {{...}}。",
 "checklist_digest_mismatch": "受验文件与清单/回执哈希不一致，核查未同步变更后重跑 --phase verified --receipt。",
 "unauthorized_write_detected": "存在允许写集外的改动（见 violations），请还原越界文件或补充已批 --allow 路径。",
 "untracked_files_outside_feature": "清理或提交事项目录外的未跟踪文件后再用 --since-rev 签发回执。",
 "no_changes_since_rev": "--since-rev 基线与当前无净变化，请改传本特性开工前基线 commit/分支而非 HEAD。",
 "active_blocker_remaining": "解除阻塞后将 task.md 的 - **当前阻塞** 改为 无，再进入 verified。",
 "missing_blocker_field": "在 task.md ## 验证摘要与阻塞 末尾补写 - **当前阻塞**：无（或阻塞说明）。",
 "goal_anchor_outside_section1": "仅在 spec.md §1 保留原生 3 行目标锚点，删除 spec.md §1 外及 task.md/verification.md 中的副本。",
 "ac_outside_section1": "将 AC-xx 正式定义收归 spec.md §1，删除 §1 外新增的裸 AC 定义。",
 "spec_mutable_status_forbidden": "删除 spec.md 中的阶段状态/批准记录/结论状态头（可变状态唯一归 task.md）。",
 "spec_checkbox_forbidden": "删除 spec.md 中的复选框（复选框仅允许用于 task.md 任务进度）。",
 "verification_checkbox_forbidden": "删除 verification.md 中的复选框，改用五态枚举表格记录。",
 "table_checkbox_forbidden": "删除 Markdown 表格中的复选框，改用状态枚举文字。",
 "volatile_evidence_only": "证据不能仅引用 /tmp 或 /var/folders 临时路径，须补持久化命令、脚本或仓内证据。",
 "missing_passed_ac": "至少须有 1 条业务 AC 的实测状态为 通过（不能全部填 不适用）。",
 "missing_regular_ac": "在常规 task.md 的 ## 目标、AC 与文档（或 ## 目标与 AC）声明至少 1 条 AC-xx。",
 "missing_spec_ac": "在 spec.md §1 中声明至少 1 条 AC-xx 验收标准。",
 "feature_map_audit_failed": "修复 errors 中列出的断链、断锚点、挥发链接或孤儿地图后重跑 --audit-feature-map。",
 "invalid_allow_pattern": "修正 --allow 路径模式（检查花括号配对/非空项，禁止绝对路径、.. 越界、~、$VAR 或通配全仓别名）。",
}

def _error_hint(error):
 if error in ERROR_HINTS:
  return ERROR_HINTS[error]
 base = error.split(":", 1)[0]
 return ERROR_HINTS.get(base)
def _req(ok, err, **extra):
 if not ok:
  raise GateViolation(err, **extra)
class _Parser(argparse.ArgumentParser):
 def error(self, msg):
  raise GateViolation(f"invalid_arguments:{msg}")
def _nfc(s):
 return unicodedata.normalize("NFC", s)
def _unq(v):
 s = v.strip()
 return s[1:-1].strip() if len(s) >= 2 and s[0] == "`" and s[-1] == "`" and "`" not in s[1:-1] else s
def _pln(v):
 return re.sub(r"[*`]", "", v).strip()
def _rpos(p, r):
 return p.relative_to(r).as_posix()
def _jd(o, **kw):
 return json.dumps(o, ensure_ascii=False, **kw)
def _h256(s):
 return hashlib.sha256(s.encode() if isinstance(s, str) else s).hexdigest()
def _fopen(bd):
 m = FENCE_RE.match(bd)
 return (m[1][0], len(m[1])) if m and (m[1][0] == "~" or "`" not in m[2]) else None
def _fclose(bd, fc, fl):
 return bool(re.match(rf"^[ \t]*{re.escape(fc)}{{{fl},}}[ \t]*$", bd))
def _no_vol(ev, act=""):
 _req(not (VOL_RE.search(ev) and not PERS_RE.search(VOL_RE.sub(" ", (act + " " + ev).strip()))), "volatile_evidence_only")
def _lf_norm(s):
 return s.replace("\r\n", "\n").replace("\r", "\n")
def _bq(k, md, pfx=">"):
 return re.findall(rf"^[ \t]*{pfx}[ \t]*\*\*{k}\*\*[ \t]*[:：][ \t]*(.*?)[ \t]*$", md, re.M)

def strip_code_and_comments(md, *, strip_inline_code=False):
 lns, fc, fl = [], "", 0
 for raw in md.splitlines(keepends=True):
  nl, bd = ("\n" if raw.endswith(("\n", "\r")) else ""), raw.rstrip("\r\n")
  if not fc:
   if fo := _fopen(bd):
    fc, fl = fo
    lns.append(nl)
   else:
    lns.append(raw)
  else:
   if _fclose(bd, fc, fl):
    fc, fl = "", 0
   lns.append(nl)
 return CI_RE.sub(lambda m: "\n" * m[0].count("\n") if (m[1] is None or strip_inline_code) else m[0], "".join(lns))

def _cells(line):
 s = line.strip()
 if not s.startswith("|"):
  return []
 mk = INLINE_RE.sub(lambda m: m[0].replace("|", "\x00"), s)
 pts = [p.replace("\x00", "|").replace(r"\|", "|").strip() for p in re.split(r"(?<!\\)\|", mk)]
 if pts and pts[0] == "":
  pts = pts[1:]
 if pts and pts[-1] == "" and mk.endswith("|") and not mk.endswith(r"\|"):
  pts = pts[:-1]
 return pts

def _tbl_blk(lns, i):
 j, blk = i, []
 while j < len(lns) and lns[j].strip().startswith("|") and (r := _cells(lns[j])):
  blk.append((j, r))
  j += 1
 return (j, blk) if len(blk) >= 2 and all(re.match(r"^:?-{3,}:?$", c.strip()) for c in blk[1][1]) else (i, [])

def _tables(text):
 res, lns, i = [], text.splitlines(), 0
 while i < len(lns):
  if lns[i].strip().startswith("|"):
   j, blk = _tbl_blk(lns, i)
   if blk:
    res.append((blk[0][1], [r for _, r in blk[2:]]))
    i = j
   else:
    while i < len(lns) and lns[i].strip().startswith("|") and _cells(lns[i]):
     i += 1
  else:
   i += 1
 return res

def _read_in(p, inp):
 dt = p.read_bytes()
 if inp is not None:
  dg = _h256(dt)
  _req(inp.setdefault(p.absolute(), dg) == dg, f"gate_input_changed:{p}")
 return _lf_norm(dt.decode())

def _read_md(p, nm, *, cb_err=None, inp=None):
 _req(p.is_file(), f"missing_{nm.replace('.', '_')}")
 try:
  raw = _read_in(p, inp)
 except UnicodeDecodeError as exc:
  raise GateViolation(f"invalid_utf8:{nm}:{exc}") from exc
 cl, ni = strip_code_and_comments(raw), strip_code_and_comments(raw, strip_inline_code=True)
 if ph := PH_RE.search(ni):
  raise GateViolation(f"unresolved_template_placeholder:{nm}:{ph[0]}")
 if cb_err and (LCB_RE.search(ni) or TCB_RE.search(ni)):
  raise GateViolation(cb_err)
 return raw, cl, ni

def _top(md):
 return md[: m.start()] if (m := re.search(r"^[ \t]*##[ \t]+", md, re.M)) else md
def _sec(hr, md, err):
 _req((m := re.search(hr, md, re.M)) is not None, err)
 tl = md[m.end() :]
 return tl[: nx.start()] if (nx := re.search(r"^[ \t]*#{1,2}[ \t]+", tl, re.M)) else tl
def _slns(rl, cl, m):
 st = cl.count("\n", 0, m.start()) + 1
 nx = re.search(r"^ {0,3}#{1,2}[ \t]+", cl[m.end() :], re.M)
 return rl[st : cl.count("\n", 0, m.end() + nx.start()) if nx else len(rl)]

ANCHOR_OUT_RE = re.compile(r"^[ \t]*(?:>[ \t]*)*(?:(?:[-*+]|\d+[.)])[ \t]+|#{1,6}[ \t]+(?:\d+(?:\.\d+)*[.)、]?[ \t]+)?|\|[ \t]*)?[*`]*(?:目标锚点|Goal[ \t]+Anchor|原始痛点|本次必达|禁切红线)[*`]*(?:[（(][^）)\n]*[）)])?[ \t]*(?:[:：|]|$)", re.M | re.I)
SEC2_MATRIX_RE = re.compile(r"全读写|读写入口|正交|状态象限|状态机|矩阵|不适用|(?<![A-Za-z0-9])(?:matrix|state[ \t_-]+machine|read/write|n/a|not[ \t]+applicable)(?![A-Za-z0-9])", re.I)
OS_JUNK = {".DS_Store", "Thumbs.db"}

def _premature_empty_verif_warning(fd):
 vp = fd / VER
 if (fd / REC).exists() or not vp.is_file() or vp.is_symlink():
  return None
 try:
  _, vc_sg, _ = _read_md(vp, VER)
 except GateViolation:
  return "premature_empty_verification_skeleton"
 vst = _bq("(?:验收)?结论状态", _top(vc_sg))
 has_passed = any(
  _cst(r[si]) == "通过"
  for _, rows, si, _ in _verif_tables(vc_sg, strict=False)[0]
  for r in rows
  if si < len(r)
 )
 ext_v = _parse_external_verdict(vc_sg)
 if not has_passed and (not vst or _unq(vst[0]) == "未完成") and not (ext_v and ext_v["local"] == "GO"):
  return "premature_empty_verification_skeleton"
 return None

def _sec2_missing_matrix_warning(raw_sp):
 cl = strip_code_and_comments(_lf_norm(raw_sp))
 if (m := re.search(r"^ {0,3}##[ \t]+2\..*$", cl, re.M)) is None:
  return None
 tl = cl[m.end() :]
 s2 = tl[: nx.start()] if (nx := re.search(r"^ {0,3}#{1,2}[ \t]+", tl, re.M)) else tl
 return None if SEC2_MATRIX_RE.search(s2) else "spec_sec2_missing_matrix_or_na"

def _outside_sec1_issues(raw_sp):
 cl = strip_code_and_comments(_lf_norm(raw_sp))
 h2s = list(re.finditer(r"^ {0,3}##[ \t]+(.+?)[ \t]*$", cl, re.M))
 i1 = next((i for i, m in enumerate(h2s) if re.match(r"^1\.", m[1].strip())), None)
 i2 = next((i for i, m in enumerate(h2s) if re.match(r"^2\.", m[1].strip())), None)
 fb_i = None
 if i1 is not None:
  s1_end = h2s[i1 + 1].start() if i1 + 1 < len(h2s) else len(cl)
  if not re.search(r"\bAC-?\d+\b", cl[h2s[i1].end() : s1_end]):
   fbs = [i for i, m in enumerate(h2s) if re.match(r"^\d+\.[ \t]*验收标准", m[1].strip())]
   if len(fbs) == 1:
    fb_i = fbs[0]
 slices = [("pre", cl[: h2s[0].start()] if h2s else cl)]
 for i, m in enumerate(h2s):
  if i == i1:
   continue
  end = h2s[i + 1].start() if i + 1 < len(h2s) else len(cl)
  slices.append((i, cl[m.start() : end]))
 ga_out, ac_out = False, False
 for tag, body in slices:
  if not ga_out and ANCHOR_OUT_RE.search(body):
   ga_out = True
  if ac_out or tag == fb_i:
   continue
  lns, i, ce = body.splitlines(), 0, False
  while i < len(lns):
   ln = lns[i]
   if re.match(r"^ {0,3}#{1,6}[ \t]+", ln):
    ce = "反例" in ln
   elif not ce and ln.strip().startswith("|") and (tb := _tbl_blk(lns, i))[1]:
    h0 = _pln(tb[1][0][1][0])
    skip_tbl = (tag == i2) and (bool(re.search(r"单元|任务|\bunit\b", h0, re.I)) or bool(re.fullmatch(r"AC", h0, re.I)))
    if not skip_tbl:
     for _, cells in tb[1][2:]:
      c0 = _unq(_pln(cells[0]))
      if re.match(r"^AC-?\d+(?=$|[\s:：、，,（(\[·—–-])", c0):
       ac_out = True
       break
    i = tb[0]
    continue
   elif not ce and (dm := ACD_RE.match(ln)):
    if not (len(_safe_ac_refs(re.split(r"[:：·]", ln, maxsplit=1)[0])) > 1 and re.match(r"^[ \t]*(?:[/、,，与和]|(?:\.{2,3}|[-–—~～])[ \t]*(?:AC-?)?\d)", ln[dm.end() :].lstrip("*` "))):
     ac_out = True
   i += 1
 return [x for x, hit in (("goal_anchor_outside_section1", ga_out), ("ac_outside_section1", ac_out)) if hit]

def extract_scope_section(raw_md, *, complex_mode):
 nr = _lf_norm(raw_md)
 cl, rl = strip_code_and_comments(nr), nr.splitlines()
 if complex_mode:
  _req((m := re.search(r"^ {0,3}##[ \t]+1\..*$", cl, re.M)) is not None, "missing_spec_section:1")
  out = "\n".join(_slns(rl, cl, m))
  if not re.search(r"\bAC-?\d+\b", strip_code_and_comments(out)) and len(fb := list(re.finditer(r"^ {0,3}##[ \t]+\d+\.[ \t]*验收标准.*$", cl, re.M))) == 1:
   out = "\n".join(_slns(rl, cl, fb[0]))
  if m2 := re.search(r"^ {0,3}##[ \t]+2\..*$", cl, re.M):
   s2l, i, fc, fl, ex = _slns(rl, cl, m2), 0, "", 0, []
   while i < len(s2l):
    ln = s2l[i]
    if not fc:
     if fo := _fopen(ln):
      fc, fl = fo
     elif ln.strip().startswith("|") and (tb := _tbl_blk(s2l, i))[1]:
      if re.fullmatch(r"AC", _pln(tb[1][0][1][0]), re.I):
       ex.append("\n".join(s2l[i : tb[0]]))
      i = tb[0]
      continue
    elif _fclose(ln, fc, fl):
     fc, fl = "", 0
    i += 1
   if ex:
    eb = "\n\n".join(ex)
    out = (out[: mc.start()].rstrip("\n") + "\n\n" + eb + "\n\n" + out[mc.start() :]) if (mc := re.search(r"^ {0,3}#{3,6}[ \t]+[^\n]*反例.*$", out, re.M)) else (out + "\n\n" + eb)
  return out
 ms = list(REG_H_RE.finditer(cl))
 _req(len(ms) == 1, "missing_target_section" if not ms else "ambiguous_target_section")
 return "\n".join(_slns(rl, cl, ms[0]))

def normalize_scope(scope_md):
 out, buf, fc, fl = [], [], "", 0
 def _fl():
  if not buf:
   return
  lns, nl, i = CI_RE.sub(lambda m: m[0] if m[1] else "", "".join(buf)).splitlines(), [], 0
  while i < len(lns):
   j, blk = _tbl_blk(lns, i) if lns[i].strip().startswith("|") else (i, [])
   if blk:
    nl.extend(["| " + " | ".join(blk[0][1]) + " |", "| " + " | ".join((":" if c.startswith(":") else "") + "---" + (":" if c.endswith(":") else "") for c in blk[1][1]) + " |", *("| " + " | ".join(r) + " |" for _, r in blk[2:])])
    i = j
   else:
    nl.append(lns[i].rstrip(" \t"))
    i += 1
  out.append(re.sub(r"\n{3,}", "\n\n", "\n".join(nl)))
  buf.clear()
 for raw in _lf_norm(scope_md).splitlines(keepends=True):
  bd = raw.rstrip("\n")
  if not fc:
   if fo := _fopen(bd):
    _fl()
    fc, fl = fo
    out.append(bd + "\n")
   else:
    buf.append(raw)
  else:
   out.append(bd + "\n")
   if _fclose(bd, fc, fl):
    fc, fl = "", 0
 _fl()
 return "".join(out).strip("\n")

def expand_ac_refs(text):
 res, cl, plim = [], strip_code_and_comments(text).replace("`", " "), 0
 for m in re.finditer(r"(?<![A-Za-z0-9_-])AC(-?)(\d+)(?![A-Za-z0-9_])", cl):
  if res and m.start() < plim:
   continue
  pfx, w, cur, pos = f"AC{m[1]}", len(m[2]), int(m[2]), m.end()
  res.append(f"{pfx}{m[2]}")
  while pos < len(cl):
   if rm := re.match(r"([ \t]*)(\.{2,3}|[-–—~～])([ \t]*)(AC-?)?(\d+)(?![A-Za-z0-9_])", cl[pos:]):
    if not rm[4] and ((rm[2] == "-" and (rm[1] or rm[3])) or (w >= 2 and len(rm[5]) != w) or ACT_RE.match(cl[pos + rm.end() :])):
     break
    end = int(rm[5])
    _req(cur <= end and (end - cur) <= 500, f"invalid_ac_range:{cl[m.start():pos+rm.end()].strip()}")
    res.extend(f"{pfx}{k:0{w}d}" for k in range(cur + 1, end + 1))
    cur, pos = end, pos + rm.end()
   elif lm := re.match(r"[ \t]*[、,，/与和][ \t]*(?!AC-?\d)(\d+)(?![A-Za-z0-9_])", cl[pos:]):
    if (w >= 2 and len(lm[1]) != w) or ACT_RE.match(cl[pos + lm.end() :]):
     break
    cur, pos = int(lm[1]), pos + lm.end()
    res.append(f"{pfx}{cur:0{w}d}")
   else:
    break
  plim = pos
 sn = set()
 return [x for x in res if not (x in sn or sn.add(x))]

def declared_acs(norm_scope, *, complex_mode=True, result_cells=None):
 lns, td, bd, ti, bi, fc, fl, ce_sub, i = norm_scope.splitlines(), {}, {}, set(), set(), "", 0, False, 0
 while i < len(lns):
  ln = lns[i]
  if not fc:
   if fo := _fopen(ln):
    fc, fl = fo
   elif re.match(r"^ {0,3}#{1,6}[ \t]+", ln):
    ce_sub = "反例" in ln
   elif not ce_sub and ln.strip().startswith("|") and (tb := _tbl_blk(lns, i))[1]:
    cols = [j for j, h in enumerate(tb[1][0][1]) if j and re.fullmatch(r"(?:可观察|预期|期望)?(?:结果|输出|值)|预期|expected", _pln(h), re.I)]
    for ridx, cells in tb[1][2:]:
     c0 = _unq(_pln(cells[0]))
     acs = expand_ac_refs(c0)
     if len(acs) == 1 and (re.match(r"^AC-?\d+(?=$|[\s:：、，,（(\[·—–-])", c0) or re.search(r"[，,/\s]" + re.escape(acs[0]) + r"$", c0)):
      _req((cid := acs[0]) not in td, f"duplicate_ac_declaration:{cid}")
      td[cid] = lns[ridx]
      if result_cells is not None and len(cols) == 1 and cols[0] < len(cells):
       result_cells[cid] = cells[cols[0]]
      ti.add(ridx)
    i = tb[0]
    continue
   elif not ce_sub and (dm := ACD_RE.match(ln)):
    if len(expand_ac_refs(re.split(r"[:：·]", ln, maxsplit=1)[0])) > 1 and re.match(r"^[ \t]*(?:[/、,，与和]|(?:\.{2,3}|[-–—~～])[ \t]*(?:AC-?)?\d)", ln[dm.end() :].lstrip("*` ")):
     i += 1
     continue
    _req((cid := dm[1]) not in bd, f"duplicate_ac_declaration:{cid}")
    bl, k = [ln], i + 1
    bi.add(i)
    while k < len(lns) and lns[k].strip() and not lns[k].strip().startswith(("|", "#")) and not FENCE_RE.match(lns[k]) and not re.match(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+", lns[k]) and not ACD_RE.match(lns[k]):
     bl.append(lns[k])
     bi.add(k)
     k += 1
    bd[cid], i = "\n".join(bl), k
    continue
  elif _fclose(ln, fc, fl):
   fc, fl = "", 0
  i += 1
 decls, aidx = (td, ti) if td else (bd, bi)
 _req(bool(decls), "missing_spec_ac" if complex_mode else "missing_regular_ac")
 return decls, re.sub(r"\n{3,}", "\n\n", "\n".join(ln for k, ln in enumerate(lns) if k not in aidx)).strip("\n")

def _scope_info(kind, scope_md, *, result_cells=None):
 norm = normalize_scope(scope_md)
 decls, prose = declared_acs(norm, complex_mode=(kind == "complex"), result_cells=result_cells)
 return (_h256(f"v1\n{kind}\n{norm}"), {k: _h256(f"v1\n{k}\n{v}") for k, v in decls.items()}, _h256(f"v1\nprose\n{prose}")), decls
def scope_digests(kind, scope_md):
 return _scope_info(kind, scope_md)[0]
def extract_approval_raw_line(raw_task_md, clean_top=None):
 ct = _top(strip_code_and_comments(raw_task_md)) if clean_top is None else clean_top
 _req((m := re.search(r"^[ \t]*>[ \t]*\*\*批准记录\*\*[ \t]*[:：][ \t]*(.*?)[ \t]*$", ct, re.M)) is not None, "invalid_approval_record:empty_or_missing")
 return INLINE_RE.sub("", _lf_norm(raw_task_md).splitlines()[ct.count("\n", 0, m.start())])

def _delta_diff(pg, cur):
 s_sha, a_sha, p_sha = cur
 pa, pp = pg.get("ac_sha256", {}), pg.get("prose_sha256")
 return {"scope_changed": pg.get("scope_sha256") != s_sha, "prose_changed": pp is not None and pp != p_sha, "changed_acs": sorted(k for k in (set(a_sha) & set(pa)) if a_sha[k] != pa[k]), "added_acs": sorted(set(a_sha) - set(pa)), "removed_acs": sorted(set(pa) - set(a_sha))}
def _prev_gate(rp):
 if not rp.is_file() or rp.is_symlink():
  return None
 try:
  g = json.loads(rp.read_bytes()).get("gate")
 except Exception:
  return None
 return g if isinstance(g, dict) and isinstance(g.get("scope_sha256"), str) and isinstance(g.get("ac_sha256"), dict) else None
def check_delta_scope(ap_line, prev_receipt, cur):
 if (pg := _prev_gate(prev_receipt)) is None or not (df := _delta_diff(pg, cur))["scope_changed"]:
  return
 _req(bool(ds := list(re.finditer(r"Δ[ \t]*\[([^\]\n]+)\]", re.sub(r"<!--[\s\S]*?(?:-->|$)", " ", ap_line)))), "missing_delta_approval_record")
 ar = ds[-1][1].strip()
 aa = set(expand_ac_refs(ar))
 f_ok = bool(re.search(r"(?<![A-Za-z0-9_-])全文(?![A-Za-z0-9_-])", ar))
 p_ok = f_ok or bool(re.search(r"(?<![A-Za-z0-9_-])范围(?![A-Za-z0-9_-])", ar))
 _req(p_ok or bool(aa), "missing_delta_authorized_ac")
 if not f_ok:
  _req(not (un := sorted((set(df["changed_acs"]) | set(df["added_acs"]) | set(df["removed_acs"])) - aa)), f"unauthorized_delta_ac_change:{','.join(un)}")
  _req(not df["prose_changed"] or p_ok, "unauthorized_delta_prose_change")

def _is_vunit(c0, c1, fbr, fdr):
 if "仅验收" in c0:
  return True
 rt = [t for s in re.findall(r"`([^`\n]+)`", c1) for t in re.split(r"[、,，｜|\s]+", s.strip())] + re.findall(r"[A-Za-z0-9_./*-]+", BRK_RE.sub(" ", INLINE_RE.sub(" ", c1)))
 if not (toks := [re.sub(r"^\./+", "", t.strip()).rstrip("/") for t in rt if t.strip() and not re.fullmatch(r"[-*]+", t.strip())]):
  return False
 for t in toks:
  sb = t[len(fdr) + 1 :] if (fdr and t.startswith(fdr + "/")) else (rs.split("/", 1)[1] if (fbr and t.startswith(fbr + "/") and "/" in (rs := t[len(fbr) + 1 :])) else t)
  if sb not in {VER, "task.md", REC, "evidence"} and not sb.startswith("evidence/"):
   return False
 return True

def _act(rec):
 rec = re.sub(r"^\s*(?:[-*]\s+|(?:执行|实跑|运行)[：:\s]*)?", "", rec)
 return CMD_RE.match(rec) or UI_RE.match(rec)
def _robs(rec, exp):
 cds, obs = EXIT_RE.findall(rec), OBS_RE.search(EXIT_RE.sub("", rec))
 return len(cds) == 1 and cds[0] in exp and bool(obs) and bool(RVAL_RE.fullmatch(v := obs[1].strip(" \t`，,；;。：:=")) and not MISS_RE.search(v))
def _obs_ok(act_s, obs_s, exp):
 if not (cmd := _act(act_s)):
  return False
 tl = cmd.string[cmd.end() :] if obs_s is None else obs_s
 return (len(exp) == 1 and _robs(tl, exp)) if exp is not None else (len(cds := EXIT_RE.findall(tl)) == 1 and _robs(tl, {cds[0]}))

# Only a positive, single literal result in the approved AC is machine comparable.
# Inputs, inequalities and free prose remain the responsibility of the project test.
RESULT_RE = re.compile(r"(?:显示|输出|返回|合计|结果|预期值?|期望值?|状态码)\s*(?:应为|为|是|[:：=])?\s*")
NUMBER_RE = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*([a-zA-Z%°/]+|[元角分件次条个项行秒页张天人倍]|毫秒|分钟|小时|字节|美元|公里)?")
GROUPED_NUMBER = re.compile(r'(?<![\d,])\d{1,3}(?:,\d{3})+(?!\d)')

def _ungroup(text):
 return GROUPED_NUMBER.sub(lambda m: m[0].replace(",", ""), text)

def _literal(value):
 value = _unq(value)
 if m := NUMBER_RE.fullmatch(value):
  return Decimal(m[1]), m[2]
 if len(value) > 2 and (value[0], value[-1]) in {('"', '"'), ("“", "”"), ("「", "」")}:
  return value[1:-1]

def _approved_result(decl, cell=None):
 # In a table the scenario column can itself mention a previous output.
 text = cell if cell is not None else (_cells(decl)[-1] if decl.startswith("|") else decl)
 text = re.sub(r"[(（]?\s*`?expected_exit=-?\d+`?\s*[)）]?", "", text.replace("**", ""))
 if cell is not None and (bare := _literal(_ungroup(text).strip().rstrip("。."))) is not None:
  return bare
 values = set()
 for clause in re.split(r"[，,；;。\n]", _ungroup(text)):
  clause = clause.strip().removesuffix(".")
  if re.search(r"若|如果|假如|(?:不|未|禁止|避免|无需|无须|原先|原本|曾)(?:再|得|可|应|能|允许|应该|会)?\s*(?:显示|输出|返回|合计|结果|预期|期望|状态码)", clause):
   continue
  for marker in RESULT_RE.finditer(clause):
   if (value := _literal(clause[marker.end():])) is not None:
    values.add(value)
 return next(iter(values)) if len(values) == 1 else None

def _observations(record):
 values = []
 for text in OBS_RE.findall(EXIT_RE.sub("", _ungroup(record))):
  actual = re.sub(r"^[\w.-]+\s*[=:：]\s*", "", _unq(text))
  values.append(_literal(actual) or actual)
 return tuple(values)

def _action_key(action, fallback):
 if not action or action.re is UI_RE:
  return action[0] if action else fallback
 command = _unq(action[0])
 try:
  return tuple(shlex.split(command))
 except ValueError:
  return command

def _check_results(decls, refs, observations, result_cells):
 for ac in refs:
  expected = _approved_result(decls[ac], result_cells.get(ac))
  if expected is None:
   continue
  _req(len(observations) == 1, f"ambiguous_ac_result:{ac}")
  _req(observations[0] == expected, f"ac_result_mismatch:{ac}")

def _cst(v):
 return _unq(re.sub(r"^\*{1,2}|\*{1,2}$", "", _unq(v).strip()).strip())
def _pce(lb):
 return bool(re.match(r"^(?:独立|自选|高风险)*反例(?:$|[\s:：#（(\d-])", _pln(lb)))
def _utbls(s2):
 tb = [t for t in _tables(s2) if not (t[0] and re.fullmatch(r"AC", _pln(t[0][0]), re.I))]
 return [t for t in tb if t[0] and re.search(r"单元|任务|\bunit\b", t[0][0], re.I)] or tb

def _safe_ac_refs(text):
 try:
  return expand_ac_refs(text)
 except GateViolation:
  return []

EXT_VID_RE = re.compile(r"\*{0,2}裁定编号\*{0,2}(?:[（(][^）)\n]*[）)])?[ \t\u3000]*(?:[:：][ \t\u3000]*|[ \t\u3000]+)[*`]*([^|｜、，,；;。：:）)\s`]+)")
EXT_LOCAL_RE = re.compile(r"\*{0,2}本地合入裁定\*{0,2}(?:[（(][^）)\n]*[）)])?[ \t\u3000]*(?:[:：][ \t\u3000]*|[ \t\u3000]+)[*`]*(NO-GO|GO)(?![A-Za-z0-9_-])", re.I)
EXT_PROD_RE = re.compile(r"\*{0,2}真实环境上线裁定\*{0,2}(?:[（(][^）)\n]*[）)])?[ \t\u3000]*(?:[:：][ \t\u3000]*|[ \t\u3000]+)[*`]*(NO-GO|GO|不适用(?:[（(][^）)\n]*[）)])?)", re.I)
EXT_OPEN_RE = re.compile(r"\*{0,2}未闭环缺陷\*{0,2}(?:[（(][^）)\n]*[）)])?[ \t\u3000]*(?:[:：][ \t\u3000]*|[ \t\u3000]+)([^|｜；;。\n]+)")
EXT_LIMIT_RE = re.compile(r"\*{0,2}上线前置限制(?:清单)?\*{0,2}(?:[（(][^）)\n]*[）)])?[ \t\u3000]*(?:[:：][ \t\u3000]*|[ \t\u3000]+)([^|｜\n]+)")
EXT_ZERO_OPEN_RE = re.compile(
 r"(?:(?:无|零|(?<![0-9])0(?![0-9])[ \t\u3000]*(?:个|项)?)[ \t\u3000]*P0[ \t\u3000]*/[ \t\u3000]*P1(?![0-9A-Za-z_])"
 r"|(?<![A-Za-z0-9_])P0[ \t\u3000]*/[ \t\u3000]*P1[ \t\u3000]*(?:均?为|[:：=×x*])[ \t\u3000]*(?:0(?![0-9])|[无零])"
 r"|(?<![0-9])0(?![0-9])[ \t\u3000]*(?:个|项)?[ \t\u3000]*P[01](?![0-9A-Za-z_])"
 r"|(?<![A-Za-z0-9_])P[01][ \t\u3000]*(?:[:：=×x*为][ \t\u3000]*)?(?:0(?![0-9])|[无零])"
 r"|(?:无|零)[ \t\u3000]*P[01](?![0-9A-Za-z_]))",
 re.I,
)
EXT_OPEN_BLOCK_RE = re.compile(r"(?<![A-Za-z0-9_])P[01](?:-[0-9]+|(?![A-Za-z0-9_]))", re.I)

def _is_open_defect_blocked(open_d):
 if not open_d:
  return False
 residual = EXT_ZERO_OPEN_RE.sub(" ", open_d)
 return bool(EXT_OPEN_BLOCK_RE.search(residual))

def _parse_verdict_decision(val):
 clean = _unq(_pln(val)).upper()
 if clean == "NO-GO" or re.match(r"^NO-GO\b", clean):
  return "NO-GO"
 if clean == "GO" or re.match(r"^GO\b", clean):
  return "GO"
 if "不适用" in val:
  return "不适用"
 return None

def _parse_external_verdict(vc):
 vid, local, prod, open_d, limit, open_blocked = None, None, None, None, None, False
 for raw_ln in vc.splitlines():
  ln = raw_ln.strip()
  if not ln:
   continue
  if ln.startswith("|"):
   cells = _cells(ln)
   if len(cells) == 2:
    k, v = _pln(cells[0]), _unq(_pln(cells[1])).strip()
    if vid is None and "裁定编号" in k and v:
     vid = v.split()[0]
    elif "本地合入裁定" in k:
     cand_local = _parse_verdict_decision(v)
     if cand_local == "NO-GO":
      local = "NO-GO"
     elif cand_local == "GO" and local is None:
      local = "GO"
    elif prod is None and "真实环境上线裁定" in k:
     prod = _parse_verdict_decision(v)
    elif "未闭环缺陷" in k and v:
     if open_d is None:
      open_d = v
     if _is_open_defect_blocked(v):
      open_blocked = True
      open_d = v
    elif limit is None and "上线前置限制" in k:
     limit = v
   continue
  if vid is None and (m := EXT_VID_RE.search(ln)):
   cand = _unq(_pln(m[1])).strip()
   if cand:
    vid = cand
  for m in EXT_LOCAL_RE.finditer(ln):
   cand_local = _parse_verdict_decision(m[1])
   if cand_local == "NO-GO":
    local = "NO-GO"
   elif cand_local == "GO" and local is None:
    local = "GO"
  if prod is None and (m := EXT_PROD_RE.search(ln)):
   prod = _parse_verdict_decision(m[1])
  for m in EXT_OPEN_RE.finditer(ln):
   cand_open = _unq(_pln(m[1])).strip()
   if cand_open:
    if open_d is None:
     open_d = cand_open
    if _is_open_defect_blocked(cand_open):
     open_blocked = True
     open_d = cand_open
  if limit is None and (m := EXT_LIMIT_RE.search(ln)):
   limit = _unq(_pln(m[1])).strip()
 if not (vid and local):
  return None
 return {"id": vid, "local": local, "prod": prod, "open_defects": open_d, "open_blocked": open_blocked, "limits": limit}

def _verif_tables(vc, *, strict=True, ext_verdict=False):
 fn = expand_ac_refs if strict else _safe_ac_refs
 cands = []
 for hdr, rows in _tables(vc):
  if len(hdr) < 3 or not rows:
   continue
  sis = [i for i, h in enumerate(hdr) if i > 0 and re.search(r"^(?:验收)?(?:结果|状态|结论|判定)$", _pln(h))]
  if len(sis) != 1:
   continue
  si = sis[0]
  h0 = _pln(hdr[0])
  has_ac_or_ce = any(fn(r[0]) or ("反例" in r[0]) for r in rows if r)
  primary_hdr = bool(re.search(r"检查|验收|编号|\bAC\b", h0, re.I))
  ext_hdr = bool(re.search(r"实测|测试项|用例|场景", h0, re.I))
  if primary_hdr:
   cands.append((hdr, rows, si, has_ac_or_ce))
  elif ext_hdr and (has_ac_or_ce or (ext_verdict and all(len(r) == len(hdr) and VST_RE.match(_cst(r[si])) for r in rows))):
   cands.append((hdr, rows, si, has_ac_or_ce))
 return cands, [c for c in cands if c[3]] or cands

def _verif_cols(hdr, si):
 excl = {i for i, h in enumerate(hdr) if i not in (0, si) and re.search(r"角色|层级|场景|预期|期望|expected", _pln(h), re.I)}
 ai = next((i for i, h in enumerate(hdr) if i not in (0, si) and re.search(r"动作|命令|操作|探针|方式|检查", _pln(h), re.I)), next((i for i in range(1, len(hdr)) if i != si and i not in excl), None))
 return ai, [i for i in range(1, len(hdr)) if i not in (0, si, ai) and i not in excl]

def _verif_ac_dups(vc, *, strict=True, ext_verdict=False):
 fn = expand_ac_refs if strict else _safe_ac_refs
 _, act_cands = _verif_tables(vc, strict=strict, ext_verdict=ext_verdict)
 seen, dups = set(), []
 for _, rows, _, _ in act_cands:
  tbl_acs = []
  for r in rows:
   if r and not _pce(r[0]):
    for a in fn(r[0]):
     if a not in tbl_acs:
      tbl_acs.append(a)
  for a in tbl_acs:
   if a in seen and a not in dups:
    dups.append(a)
  seen.update(tbl_acs)
 return dups

DEP_CLAUSE_RE = re.compile(r"(无需|不需|不再|[不无非未没])?依赖(.*?)(?=(?:无需|不需|不再|[不无非未没])?依赖|[\]）)；;。]|$)")
DEP_RNG_RE = re.compile(r"(?<![A-Za-z0-9_-])T-?(\d+)\s*(?:\.{2,3}|[-–—~～])\s*(?:T-?)?(\d+)(?![A-Za-z0-9_])")
DEP_SNG_RE = re.compile(r"(?<![A-Za-z0-9_-])T-?(\d+)(?![A-Za-z0-9_])")

def _dep_inversions(cl):
 items, deps = {}, {}
 for ln in cl.splitlines():
  if m := TI_RE.match(ln):
   mk, rest = m[1], (m[2] or "").strip()
   idm = SNG_RE.search(strip_code_and_comments(DEP_RE.sub(" ", rest), strip_inline_code=True)) or (SNG_RE.fullmatch(lt[1].strip()) if (lt := re.match(r"^`([^`\n]+)`", rest)) else None)
   if not idm:
    continue
   tid = f"T{int(idm[1])}"
   items[tid] = mk != " "
   ds = set()
   for dm in DEP_RE.finditer(rest):
    for cm in DEP_CLAUSE_RE.finditer(dm[0]):
     if cm[1]:
      continue
     def _er(rm):
      s, e = int(rm[1]), int(rm[2])
      if s <= e and (e - s) <= 1000:
       ds.update(f"T{k}" for k in range(s, e + 1))
      return " "
     ds.update(f"T{int(sm[1])}" for sm in DEP_SNG_RE.finditer(DEP_RNG_RE.sub(_er, cm[2])))
   ds.discard(tid)
   deps[tid] = sorted(ds, key=lambda x: int(x[1:]))
 return [f"task_dependency_inversion:{t}:{d}" for t, done in items.items() if done for d in deps.get(t, []) if d in items and not items[d]]

def _verif_ev_risks(vc, decls):
 _, act_cands = _verif_tables(vc, strict=False)
 exs = {k: (m[1] if (m := re.search(r"\bexpected_exit=(-?\d+)\b", v)) else "0") for k, v in decls.items()}
 risks = []
 for hdr, rows, si, _ in act_cands:
  ai, evi = _verif_cols(hdr, si)
  for r in rows:
   if len(r) != len(hdr) or _cst(r[si]) != "通过":
    continue
   ulb, rf, ce = _unq(r[0]), _safe_ac_refs(r[0]), _pce(r[0])
   if not (ce or (rf and set(rf) <= set(decls))):
    continue
   a_v = r[ai].strip() if ai is not None else ""
   inl = not evi
   ev_s = a_v if inl else " ； ".join(r[i].strip() for i in evi if r[i].strip())
   mc = re.search(r"\bexpected_exit=(-?\d+)\b", r[0] + " " + ev_s) if ce else None
   ok = (bool(_unq(ev_s)) if inl else (bool(_unq(a_v)) and bool(_unq(ev_s)))) and not MISS_RE.search(ev_s) and _obs_ok(ev_s if inl else a_v, None if inl else ev_s, ({mc[1]} if mc else None) if ce else {exs[a] for a in rf})
   if not ok:
    for tag in ([ulb] if ce else rf):
     if tag not in risks:
      risks.append(tag)
 return risks

def _hygiene_warnings(fd, cl, decls=None, *, v34=True, state=None, raw_sp=""):
 warns = _dep_inversions(cl)
 if raw_sp:
  warns.extend(_outside_sec1_issues(raw_sp))
 vp = fd / VER
 if not (vp.is_file() and not vp.is_symlink()):
  return warns
 try:
  _, vc, _ = _read_md(vp, VER)
 except GateViolation:
  return warns
 if len(_bq("(?:验收)?结论状态", vc)) > 1:
  warns.append("verification_duplicate_status_header")
 if dups := _verif_ac_dups(vc, strict=False):
  warns.append(f"verification_duplicate_ac_row:{','.join(dups[:5])}")
 if decls and v34 and state != "verified":
  vis_feature = True
  try:
   vtbls = _tables(_sec(r"^[ \t]*##[ \t]+验证摘要与阻塞[ \t]*$", cl, "missing_verification_section"))
   fm_rows = [r for r in (vtbls[0][1] if vtbls else []) if r and _unq(r[0]) == "Feature Map"]
   if fm_rows and all(len(r) >= 2 and _unq(r[1]).startswith("不适用（") for r in fm_rows):
    vis_feature = False
  except GateViolation:
   pass
  if vis_feature and (risks := _verif_ev_risks(vc, decls)):
   warns.append(f"verification_evidence_format_risk:{','.join(risks[:5])}")
 return warns

def _count_writeset_paths(utbls, feature_dir, root, fbase):
 fdr = _rpos(feature_dir, root) if feature_dir.is_relative_to(root) else ""
 fbr = _rpos(fbase, root) if fbase.is_relative_to(root) else ""
 paths = set()
 def _split_outside_braces(text):
  parts, buf, depth = [], [], 0
  for ch in text:
   if ch == "{":
    depth += 1
    buf.append(ch)
   elif ch == "}":
    depth = max(0, depth - 1)
    buf.append(ch)
   elif depth == 0 and ch in "、,，｜| \t;；":
    if buf:
     parts.append("".join(buf))
     buf = []
   else:
    buf.append(ch)
  if buf:
   parts.append("".join(buf))
  return parts
 for _, rows in utbls:
  for r in rows:
   if not r or len(r) < 2 or _is_vunit(r[0], r[1], fbr, fdr):
    continue
   raw_cell = r[1]
   bt_toks = [t for s in re.findall(r"`([^`\n]+)`", raw_cell) for t in _split_outside_braces(s.strip())]
   plain_toks = [t for t in _split_outside_braces(BRK_RE.sub(" ", INLINE_RE.sub(" ", raw_cell))) if "/" in t]
   for tok in [*bt_toks, *plain_toks]:
    t = re.sub(r"^\./+", "", tok.strip().strip("`'\"")).rstrip("/")
    if not t or t.startswith(("-", "http://", "https://")) or re.fullmatch(r"[-*]+", t):
     continue
    if "/" not in t and not re.search(r"\.[A-Za-z0-9]{1,8}$", t):
     continue
    try:
     expanded = _expand_brace_token(t) if ("{" in t and "}" in t) else [t]
    except GateViolation:
     expanded = [t]
    for ep in expanded:
     ep = ep.strip().rstrip("/")
     if ep and ep not in {VER, "task.md", "spec.md", REC}:
      paths.add(ep)
 return paths

def check_unit_and_ac_coverage(phase, decls, utbls, trows, rep, *, feature_dir, root, fbase, complex_mode, visible_map, enforce_v34, has_units=True, result_cells=None, ext_verdict=False):
 if not enforce_v34:
  return
 ds, exs = set(decls), {k: (m[1] if (m := re.search(r"\bexpected_exit=(-?\d+)\b", v)) else "0") for k, v in decls.items()}
 if complex_mode and has_units:
  fdr = _rpos(feature_dir, root) if feature_dir.is_relative_to(root) else ""
  fbr = _rpos(fbase, root) if fbase.is_relative_to(root) else ""
  ia, n = set(), 0
  for hdr, rows in utbls:
   ai = next((i for i, h in enumerate(hdr) if re.search(r"\bAC\b", h, re.I)), None)
   for r in rows:
    if r:
     _req(len(r) >= (ai + 1 if ai is not None else 2), "invalid_unit_table_row")
     _req(not (uk := sorted(set(rf := expand_ac_refs(r[ai] if ai is not None else " ".join(r[2:] if len(r) > 2 else r[1:]))) - ds)), f"unknown_ac_reference:{','.join(uk)}")
     if not _is_vunit(r[0], r[1], fbr, fdr):
      n += 1
      ia.update(rf)
  _req(n >= 1, "missing_implementation_unit")
  _req(not (ms := sorted(ds - ia)), f"unassigned_implementation_ac:{','.join(ms)}")
 for r in trows:
  if _unq(r[0]) != "Feature Map":
   _req(not (uk := sorted(set(expand_ac_refs(r[0])) - ds)), f"unknown_ac_reference:{','.join(uk)}")
 if phase != "verified":
  return
 cov, rst, main, counter = set(), {}, set(), set()
 def _require_paths():
  _req(not (uv := sorted(ds - cov)), f"unverified_ac:{','.join(uv)}")
  _req(bool(main), "missing_passed_ac")
  _req(bool(counter - main), "missing_counterexample")
 def _cr(lb, act_s, st, ev_s, inl, chk_st=False):
  ulb, rf, ce = _unq(lb), expand_ac_refs(lb), _pce(lb)
  _req(not (uk := sorted(set(rf) - ds)), f"unknown_ac_reference:{','.join(uk)}")
  if not inl or chk_st:
   _req(bool(VST_RE.match(st)), f"invalid_table_status:{st}")
   _req(st == "通过" or (not ce and st.startswith("不适用（")), f"verification_detail_not_passed:{ulb}:{st}")
  if st == "通过":
   if inl:
    _req(bool(_unq(ev_s)) and not MISS_RE.search(ev_s), "missing_business_ac_evidence")
    if chk_st:
     _no_vol(ev_s)
   else:
    _req(bool(_unq(act_s)) and bool(_unq(ev_s)) and not MISS_RE.search(ev_s), f"empty_verification_evidence:{ulb}")
    _no_vol(ev_s, act_s)
   if visible_map and (ce or rf):
    mc = re.search(r"\bexpected_exit=(-?\d+)\b", lb + " " + ev_s) if ce else None
    _req(_obs_ok(ev_s if inl else act_s, None if inl else ev_s, ({mc[1]} if mc else None) if ce else {exs[a] for a in rf}), f"invalid_counterexample_evidence:{ulb}" if ce else f"invalid_ac_evidence:{','.join(rf)}")
   if not (ce or rf):
    return
   action = _act(ev_s if inl else act_s)
   record = action.string[action.end():] if inl and action else ev_s
   observations = _observations(record)
   evidence = (_action_key(action, act_s), tuple(EXIT_RE.findall(record)), observations or record.strip())
   if ce:
    counter.add(evidence)
    return
   _check_results(decls, rf, observations, result_cells or {})
   main.add(evidence)
   cov.update(rf)
   for a in rf:
    rst.setdefault(a, set()).add("通过")
  else:
   _req(not ce, "counterexample_not_passed")
   cov.update(rf)
   for a in rf:
    rst.setdefault(a, set()).add("不适用")
 if not complex_mode:
  for sc, st_c, ev_c, *_ in trows:
   if _unq(sc) != "Feature Map":
    _cr(sc, "", _cst(st_c), ev_c.strip(), True)
  _require_paths()
  return
 cands, act_cands = _verif_tables(rep, ext_verdict=ext_verdict)
 _req(bool(cands), "missing_verification_detail_table")
 for c in cands:
  hdr, rows, si, _ = c
  if c not in act_cands:
   for r in rows:
    _req(len(r) == len(hdr), "invalid_verification_detail_row")
    _req(bool(VST_RE.match(st := _cst(r[si]))), f"invalid_table_status:{st}")
    _req(st == "通过" or st.startswith("不适用（"), f"verification_detail_not_passed:{_unq(r[0])}:{st}")
   continue
  ai, evi = _verif_cols(hdr, si)
  for r in rows:
   _req(len(r) == len(hdr), "invalid_verification_detail_row")
   st, a_v = _cst(r[si]), r[ai].strip() if ai is not None else ""
   _cr(r[0], "", st, a_v, True, chk_st=True) if not evi else _cr(r[0], a_v, st, " ； ".join(r[i].strip() for i in evi if r[i].strip()), False)
 for a, sts in rst.items():
  _req(len(sts) == 1, f"verification_detail_conflict:{a}")
 _req(not (dups := _verif_ac_dups(rep, ext_verdict=ext_verdict)), f"duplicate_verification_ac_row:{','.join(dups)}")
 _require_paths()
 for sc, st_c, *_ in trows:
  if _unq(sc) != "Feature Map" and not _pce(sc):
   tk = "通过" if _cst(st_c) == "通过" else "不适用"
   for a in expand_ac_refs(sc):
    _req(rst.get(a) == {tk}, f"verification_summary_conflict:{a}")

def _val_spec(sp, state, tids, inp=None, *, sync=True):
 raw_sp, cl, ni = _read_md(sp, "spec.md", cb_err="spec_checkbox_forbidden", inp=inp)
 _req(not SMUT_RE.search(ni), "spec_mutable_status_forbidden")
 crit, utbls = _sec(r"^[ \t]*##[ \t]+1\..*$", cl, "missing_spec_section:1"), _utbls(_sec(r"^[ \t]*##[ \t]+2\..*$", cl, "missing_spec_section:2"))
 _req(bool(re.search(r"\bAC-?\d+\b", cl)), "missing_spec_ac")
 sids = set()
 def _exp(m):
  g1, g2, g3, g4 = m.groups()
  s, e = int(g1 or g3), int(g2 or g4)
  _req(s <= e and (e - s) <= 1000, f"task_spec_unit_mismatch:invalid_range_{s}_{e}")
  sids.update(f"T{k}" for k in range(s, e + 1))
  return " "
 for _, rows in utbls:
  for r in rows:
   if r:
    sids.update(f"T{int(sm[1])}" for sm in SNG_RE.finditer(RNG_RE.sub(_exp, strip_code_and_comments(BRK_RE.sub(" ", r[0])))))
 if sync and not (state == "pending_req_approval" and not sids):
  _req(bool(sids) and sids == tids, f"task_spec_unit_mismatch:task={sorted(tids)},spec={sorted(sids)}")
 return crit, utbls, raw_sp, bool(sids)

def _mpath(root, rel):
 _req(not rel.is_absolute() and rel.suffix.lower() == ".md", f"invalid_map_path:{rel}")
 cur = root
 for pt in rel.parts:
  cur = cur / pt
  _req(not cur.is_symlink() or cur.exists(), f"dangling_map_path:{rel}")
  cur = cur.resolve()
  _req(cur.is_relative_to(root) and not cur.is_relative_to(root / CACHE), f"invalid_map_target:{rel}")
  if cur.exists() and (root / CACHE).exists():
   _req(not cur.samefile(root / CACHE), f"invalid_map_target:{rel}")
 _req((not cur.exists() or cur.is_file()) and all(not p.exists() or p.is_dir() for p in cur.parents), f"invalid_map_file:{rel}" if (cur.exists() and not cur.is_file()) else f"invalid_map_parent:{rel}")
 return cur

def _mprose(raw):
 lns, cts, qt, mk, fnc = [], [], re.compile(r" {0,3}> ?"), re.compile(r" {0,3}(?:[-+*]|\d{1,9}[.)]) {1,4}(?! )"), None
 for ln in raw.expandtabs(4).splitlines():
  for lv, pfx in enumerate(cts):
   if m := pfx.match(ln):
    ln = ln[m.end() :]
   elif ln.strip() or pfx is qt:
    del cts[lv:]
    fnc = None
    break
  if fnc:
   if fnc.fullmatch(ln):
    fnc = None
   continue
  while True:
   if m := qt.match(ln):
    cts.append(qt)
   elif m := mk.match(ln):
    cts.append(re.compile(" " * m.end()))
   else:
    break
   ln = ln[m.end() :]
  if ln.startswith("    "):
   continue
  if fo := _fopen(ln):
   fnc = re.compile(r" {0,3}" + fo[0] + "{%d,} *" % fo[1])
  else:
   lns.append(ln)
 return CI_RE.sub(lambda m: m[0] if m[1] else "\n" * m[0].count("\n"), "\n".join(lns))

def _mlines(raw):
 pr = _mprose(raw)
 mk = CI_RE.sub(lambda m: re.sub(r"[^\n]", "~", m[0]), pr)
 key = lambda lb: " ".join(lb.split()).casefold()
 defs = {}
 for m in DEFN_RE.finditer(mk):
  defs.setdefault(key(m[1]), m[2] or m[3])
 for orig, ln in zip(pr.splitlines(), mk.splitlines()):
  if not DEFN_RE.fullmatch(ln):
   yield orig, ln, {m.start(): (m[2], unquote(d.partition("#")[0])) for m in LINK_RE.finditer(ln) if (d := m[3] or m[4] or defs.get(key(m[5] or m[2]))) and not m[1]}

def _links_to(raw, base, tg):
 return any(lk and not Path(lk).is_absolute() and (base / lk).resolve() == tg for _, _, lks in _mlines(raw) for _, lk in lks.values())
def _has_comp(task):
 nms = {"spec.md", VER}
 for orig, _, lks in _mlines(task):
  if any(str(Path(d)) in nms for _, d in lks.values()):
   return True
  if not (fd := re.match(r"([^:：]+)[:：]\**\s*(.*)", orig)):
   continue
  lb, val = fd[1].strip(" *"), fd[2]
  ps = re.split(r"[|｜、,，]", val.removeprefix("见").lstrip()) if lb == "文档" else ([rf[1]] if (lb.startswith(("目标与验收标准", "验收标准", "统一规格与架构契约")) and (rf := re.match(r"(?:参见|详见|见)\s*`([^`]+)`", val))) else [])
  if any(str(Path(_unq(p).partition("#")[0])) in nms for p in ps):
   return True
 return False

def _mptr(root, gd, inp=None):
 if not gd.exists():
  return None
 raw = re.sub(r"<!-- requirement-workflow:begin -->.*?<!-- requirement-workflow:end -->", "", _read_in(gd, inp), flags=re.S)
 refs = set()
 for orig, ln, lks in _mlines(raw):
  refs.update(rf for lb, rf in lks.values() if MLBL.search(lb) or LEG_RE.search(rf))
  refs.update(sp[0].strip("`") for sp in INLINE_RE.finditer(orig) if LEG_RE.search(sp[0].strip("`")))
  for mk in PTR_RE.finditer(ln):
   pos = mk.end()
   if pos in lks:
    refs.add(lks[pos][1])
   else:
    lit = re.match(r"`([^`]+)`|([^\s，。；,;]+)", orig[pos:])
    _req(lit and orig[pos] != "[", f"invalid_map_pointer:{gd}")
    refs.add(lit[1] or lit[2])
 ps = set()
 for rf in refs:
  _req(rf.lower().endswith(".md") and not re.match(r"\w+:", rf), f"invalid_map_pointer:{gd}:{rf}")
  ps.add(_mpath(root, gd.parent.relative_to(root) / rf))
 _req(len(ps) <= 1, "ambiguous_feature_map", candidates=sorted(map(str, ps)))
 return next(iter(ps), None)

def _sel_idx(root, inp=None):
 if ex := _mptr(root, root / "AGENTS.md", inp):
  if ex.name.lower() == "skill.md":
   _req(ex.is_file(), f"missing_map_guide:{ex}")
   if (idx := _mptr(root, ex, inp)) is None:
    idx = _mpath(root, (ex.parent / "features/README.md").relative_to(root))
    _req(idx.is_file(), f"missing_map_pointer:{ex}")
   return idx
  return ex
 df = _mpath(root, DEFAULT_MAP)
 if df.exists():
  return df
 lg = list(root.glob(".agents/skills/verify-*/features/README.md"))
 _req(len(lg) <= 1, "ambiguous_feature_map", candidates=sorted(map(str, lg)))
 return _mpath(root, lg[0].relative_to(root)) if lg else df

def check_map(root, index, entry, prewrite, alw, inp=None):
 root = root.resolve()
 _req(root.is_dir(), f"repo_root_not_found:{root}")
 ch, sp, tg = _sel_idx(root, inp), _mpath(root, index), _mpath(root, entry)
 _req(sp == ch, "feature_map_index_mismatch", selected_index=str(ch.relative_to(root)), supplied_index=str(index))
 _req(ch != tg, f"feature_map_entry_is_index:{entry}")
 if prewrite:
  exp_alw = _expand_allow_patterns(alw) if alw else []
  for rel, act in ((index, sp), (entry, tg)):
   _req(not exp_alw or all(_allowed(str(p), exp_alw) for p in (rel, act.relative_to(root))), f"map_write_not_allowed:{rel}")
 else:
  ct, _, _ = _read_md(ch, str(index), inp=inp)
  _req(_links_to(ct, ch.parent, tg), f"feature_map_link_missing:{index}:{entry}")
  _, ct, _ = _read_md(tg, str(entry), inp=inp)
  _req(bool(ct.strip()) and not PH_RE.search(ct), f"empty_map_entry:{entry}")
 return {"ok": True, "mode": "check-feature-map", "index": str(index), "entry": str(entry), "prewrite": prewrite}

VOL_LINK_RE = re.compile(r"(?:^|/)\.cache(?:/|$)|^/(?:private/)?tmp(?:/|$)|^/var/folders(?:/|$)", re.I)
DOCTOR_HDR_RE = re.compile(r"(?im)^ {0,3}#{1,6}[ \t]+.*(?:doctor|健康预检|健康检查)")
BT_PATH_RE = re.compile(r"`([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.[A-Za-z0-9]{1,8})`")

def _md_anchors(raw_text):
 stripped = strip_code_and_comments(raw_text, strip_inline_code=False)
 anchors, counts = set(), {}
 for m in re.finditer(r"(?m)^ {0,3}#{1,6}[ \t]+(.+?)[ \t]*#*$", stripped):
  raw = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", m[1]).replace("`", "").strip().lower()
  raw = re.sub(r"[ \t]+", "-", raw)
  slug = "".join(ch for ch in raw if ch in {"-", "_"} or unicodedata.category(ch)[0] in {"L", "N", "M"})
  if not slug:
   continue
  seen = counts.get(slug, 0)
  anchors.add(slug if seen == 0 else f"{slug}-{seen}")
  counts[slug] = seen + 1
 return anchors

def _mlines_targets(raw):
 pr = _mprose(raw)
 mk = CI_RE.sub(lambda m: re.sub(r"[^\n]", "~", m[0]), pr)
 key = lambda lb: " ".join(lb.split()).casefold()
 defs = {}
 for m in DEFN_RE.finditer(mk):
  defs.setdefault(key(m[1]), m[2] or m[3])
 for orig, ln in zip(pr.splitlines(), mk.splitlines()):
  if not DEFN_RE.fullmatch(ln):
   yield orig, [d for m in LINK_RE.finditer(ln) if (d := m[3] or m[4] or defs.get(key(m[5] or m[2]))) and not m[1]]

def audit_map(root, index=None):
 root = root.resolve()
 _req(root.is_dir(), f"repo_root_not_found:{root}")
 idx = _mpath(root, index) if index is not None else _sel_idx(root)
 _req(idx.is_file(), f"missing_feature_map_index:{idx}")
 idx_rel = _rpos(idx, root)
 idx_raw, idx_cl, _ = _read_md(idx, idx_rel)
 map_dir = idx.parent
 siblings = sorted(p for p in map_dir.glob("*.md") if p.is_file() and not p.is_symlink() and p.resolve() != idx.resolve())
 errors, warnings, anchor_cache, checked_links = [], [], {}, 0
 for sib in siblings:
  if not _links_to(idx_raw, map_dir, sib.resolve()):
   errors.append({"code": "orphan_feature_map", "file": _rpos(sib, root), "detail": f"not linked from {idx_rel}"})
 top_dirs = {p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")}
 def _get_anchors(p):
  rp = p.resolve()
  if rp not in anchor_cache:
   anchor_cache[rp] = _md_anchors(_lf_norm(rp.read_bytes().decode("utf-8")))
  return anchor_cache[rp]
 scanned = [idx, *siblings]
 idx_has_doctor = bool(DOCTOR_HDR_RE.search(idx_cl))
 any_sub_has_doctor = False
 for fp in scanned:
  rel = _rpos(fp, root)
  raw, cl, _ = _read_md(fp, rel)
  if fp.resolve() != idx.resolve() and DOCTOR_HDR_RE.search(cl):
   any_sub_has_doctor = True
  seen_stale = set()
  for orig, targets in _mlines_targets(raw):
   for raw_t in targets:
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", raw_t) or raw_t.startswith("<") or "{" in raw_t:
     continue
    checked_links += 1
    file_part, sep, frag = raw_t.partition("#")
    dec_file = unquote(file_part)
    if dec_file and VOL_LINK_RE.search(dec_file):
     errors.append({"code": "volatile_map_link", "file": rel, "target": raw_t})
     continue
    if dec_file:
     dest = Path(dec_file).resolve() if Path(dec_file).is_absolute() else (fp.parent / dec_file).resolve()
    else:
     dest = fp.resolve()
    if not dest.is_relative_to(root) or not dest.exists():
     errors.append({"code": "broken_map_link", "file": rel, "target": raw_t})
     continue
    if sep and frag and dest.is_file() and dest.suffix.lower() == ".md":
     anchor = unquote(frag).lower()
     if anchor not in _get_anchors(dest):
      errors.append({"code": "broken_map_anchor", "file": rel, "target": raw_t})
   for m in BT_PATH_RE.finditer(orig):
    tok = m[1]
    if tok not in seen_stale and tok.split("/", 1)[0] in top_dirs and not (root / tok).exists():
     seen_stale.add(tok)
     warnings.append({"code": "stale_backtick_path", "file": rel, "path": tok})
 if not idx_has_doctor and not any_sub_has_doctor:
  warnings.insert(0, {"code": "missing_doctor_section", "file": idx_rel})
 for rule_name, m_pat in (
  ("AGENTS.md", r"<!-- requirement-workflow:begin -->.*?<!-- requirement-workflow:end -->"),
  ("CLAUDE.md", r"<!-- requirement-workflow-bridge:begin -->.*?<!-- requirement-workflow-bridge:end -->"),
 ):
  rfp = root / rule_name
  if not rfp.is_file() or rfp.is_symlink():
   continue
  try:
   rule_raw = _lf_norm(rfp.read_bytes().decode("utf-8"))
  except (OSError, UnicodeDecodeError):
   continue
  unmanaged = re.sub(m_pat, "", rule_raw, flags=re.S)
  seen_rule_ptr = set()
  for orig, targets in _mlines_targets(unmanaged):
   for raw_t in targets:
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", raw_t) or raw_t.startswith(("#", "<")) or "{" in raw_t:
     continue
    file_part, sep, frag = raw_t.partition("#")
    dec_file = unquote(file_part)
    dest = Path(dec_file).resolve() if Path(dec_file).is_absolute() else (root / dec_file).resolve()
    if not dest.is_relative_to(root) or not dest.exists():
     if ("link", raw_t) not in seen_rule_ptr:
      seen_rule_ptr.add(("link", raw_t))
      warnings.append({"code": "stale_rule_pointer", "file": rule_name, "target": raw_t})
     continue
    if sep and frag and dest.is_file() and dest.suffix.lower() == ".md":
     anchor = unquote(frag).lower()
     if anchor not in _get_anchors(dest) and ("anchor", raw_t) not in seen_rule_ptr:
      seen_rule_ptr.add(("anchor", raw_t))
      warnings.append({"code": "stale_rule_anchor", "file": rule_name, "target": raw_t})
   for m in BT_PATH_RE.finditer(orig):
    tok = m[1]
    if tok.split("/", 1)[0] in top_dirs and not (root / tok).exists() and ("bt", tok) not in seen_rule_ptr:
     seen_rule_ptr.add(("bt", tok))
     warnings.append({"code": "stale_rule_pointer", "file": rule_name, "path": tok})
 payload = {"ok": len(errors) == 0, "mode": "audit-feature-map", "index": idx_rel, "scanned_maps": len(scanned), "checked_links": checked_links, "errors": errors, "warnings": warnings}
 if errors:
  raise GateViolation("feature_map_audit_failed", **{k: v for k, v in payload.items() if k != "ok"})
 return payload

def _fbase(cfg, root):
 ws = cfg.get("workspace", {})
 _req(isinstance(ws, dict), f"invalid_workspace:{root}")
 b = ws.get("features_dir", "agent-features")
 _req(isinstance(b, str) and b and not Path(b).is_absolute() and ".." not in Path(b).parts, "invalid_features_dir")
 ow = (root / b).resolve()
 _req(ow.is_relative_to(root) and not ow.is_relative_to(root / CACHE), "invalid_features_dir")
 return ow

def _git(rr, *args, **kw):
 env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", **(kw.pop("env", None) or {})}
 return subprocess.run(["git", "-C", str(rr), *args], capture_output=True, env=env, **kw)

def _ret_own(root, feat, ps, exp):
 gd = root / "AGENTS.md"
 if gd.is_file() and _links_to((dt := gd.read_bytes()).decode(), root, feat / "task.md") and (pf := {"source": "AGENTS.md", "sha256": _h256(dt)}) and (exp is None or pf == exp):
  return pf
 for rev in _git(root, "log", "--format=%H", "--", "workflow.yaml", text=True).stdout.splitlines():
  if (exp is None or rev == exp.get("revision")) and (pv := _git(root, "show", f"{rev}:./workflow.yaml")).returncode == 0:
   try:
    if _fbase(ps(pv.stdout.decode()), root) == feat.parent and (pf := {"source": "git", "revision": rev, "sha256": _h256(pv.stdout)}) and (exp is None or pf == exp):
     return pf
   except (GateViolation, ValueError):
    pass
 return None

def _resolve_repo_and_feature(repo_root, feature_dir):
 if repo_root is None:
  return None, feature_dir
 _req(repo_root.exists() and repo_root.is_dir(), f"repo_root_not_found:{repo_root}")
 rr = repo_root.resolve()
 if feature_dir is None:
  return rr, None
 fd = feature_dir if feature_dir.is_absolute() else (rr / feature_dir)
 chk = _leaf(fd) if fd.is_symlink() else fd.resolve()
 _req(chk.is_relative_to(rr), f"feature_outside_repo_root:{feature_dir}")
 return rr, fd

def project_root(feat, phase, inp=None, expected=None, repo_root=None):
 ih = runpy.run_path(str(Path(__file__).resolve().parents[2] / "setup-requirement-workflow/scripts/install_helper.py"))
 ps, h64, h40 = ih["parse_simple_yaml"], ih["HEX64"], ih["HEX40"]
 cands = [repo_root.resolve()] if repo_root is not None else list(feat.resolve().parents)
 for r in cands:
  cfg, lk, gd = r / "workflow.yaml", r / "workflow.lock.yaml", r / "AGENTS.md"
  if not (cfg.exists() or lk.exists() or (gd.is_file() and "<!-- requirement-workflow:begin -->" in gd.read_text("utf-8"))):
   continue
  _req(lk.is_file() and not lk.is_symlink(), f"invalid_project_lock:{r}")
  dt = ps(_read_in(lk, inp))
  pkg, src = dt.get("package"), dt.get("source")
  _req(dt.get("schema_version") == 1 and isinstance(pkg, dict) and pkg.get("name") == "multi-agent-requirement-workflow" and pkg.get("protocol_version") == 5 and isinstance(pkg.get("version"), str) and h64.fullmatch(str(pkg.get("sha256"))) and isinstance(src, dict) and src.get("kind") in ("git", "manual", "self"), f"invalid_project_lock:{r}")
  kd, rv, lc = src["kind"], src.get("revision"), src.get("location")
  _req(isinstance(lc, str) and lc.strip() and ((kd == "self" and lc == "." and rv == "self") or (kd == "manual" and rv is None) or (kd == "git" and h40.fullmatch(str(rv)))), f"invalid_project_lock:{r}")
  ow, it, pf = _fbase(ps(_read_in(cfg, inp)) if cfg.exists() else {}, r), feat.resolve(), None
  _req(not it.is_relative_to(r / CACHE), f"feature_project_mismatch:{feat}")
  if it.parent != ow:
   _req((pf := _ret_own(r, it, ps, expected) if phase == "verified" else None) is not None, f"feature_project_mismatch:{feat}")
   if inp is not None and pf["source"] == "AGENTS.md":
    inp[gd] = pf["sha256"]
  return r, pf, ow
 raise GateViolation(f"missing_project_lock:{feat}")

def check_ownership(feat, *, repo_root=None):
 _req(not feat.is_symlink(), f"symlink_rejected:{feat.name}")
 feat = feat.resolve()
 rp = feat / REC
 _req(not rp.is_symlink(), f"symlink_rejected:{rp.name}")
 _req(rp.is_file(), "missing_delivery_receipt")
 rec = json.loads(rp.read_bytes())
 _req(isinstance(rec, dict), "invalid_receipt")
 exp = rec.get("ownership")
 _req(exp is None or isinstance(exp, dict), "invalid_receipt_ownership")
 root, pf, _ = project_root(feat, "verified", expected=exp, repo_root=repo_root)
 _req(rec.get("task") == _rpos(feat / "task.md", root), "receipt_task_mismatch")
 _req(exp == pf, "receipt_ownership_changed")
 return {"ok": True, "mode": "check-ownership"}

def business_evidence(rows, crit, rep):
 app = set(AC_ID.findall(crit))
 exps = {next(iter(ids)): dc[1] for ln in crit.splitlines() if len(ids := set(AC_ID.findall(ln))) == 1 and (dc := re.search(r"\bexpected_exit=(-?\d+)\b", ln))}
 for sc, st, ev, *_ in rows:
  ids = app.intersection(AC_ID.findall(sc))
  if _unq(st) != "通过" or not ids or len(exp := {exps.get(a, "0") for a in ids}) != 1:
   continue
  if _obs_ok(ev, None, exp) or (VER in ev and not EXIT_RE.search(ev) and (any(len(c) == 5 and _unq(c[3]) == "通过" and ids.intersection(AC_ID.findall(c[0])) and _obs_ok(c[2], c[4], exp) for _, cs in _tables(rep) for c in cs) or any(ids.intersection(AC_ID.findall(s.partition("\n")[0])) and any(_obs_ok(l, None, exp) for l in s.partition("\n")[2].splitlines() if not l.lstrip().startswith("|")) for s in re.split(r"(?=^#{1,6} )", rep, flags=re.M)))):
   return True
 return False

def _git_receipt_meta(root, since_rev=None):
 if not (root / ".git").exists():
  return None, since_rev, []
 head = None
 try:
  head = _snapshot_head(root)
 except GateViolation:
  head = None
 dirty = []
 try:
  ge = _git_entries(root, None)
  dirty = sorted(p for p, inf in ge.items() if inf.get("status") != "??")
 except GateViolation:
  dirty = []
 return head, since_rev, dirty

def _since_rev_truncation_warning(root, fd, since_rev):
 if not since_rev or not re.fullmatch(r"HEAD(?:~1|\^1?)", since_rev.strip()):
  return None
 if not (root / ".git").exists():
  return None
 try:
  frel = _rpos(fd, root) if fd.is_relative_to(root) else None
  if frel:
   pr = _git(root, "log", "-n", "1", "--format=%H", "HEAD~1", "--", frel, text=True)
   if pr.returncode == 0 and pr.stdout.strip():
    return "since_rev_may_be_truncated"
  br = _git(root, "rev-parse", "--abbrev-ref", "HEAD", text=True)
  cur_br = br.stdout.strip() if br.returncode == 0 else ""
  if cur_br and cur_br not in ("HEAD", "main", "master"):
   for base in ("main", "master", "origin/main", "origin/master"):
    mb = _git(root, "merge-base", "HEAD", base, text=True)
    if mb.returncode == 0 and mb.stdout.strip():
     cnt = _git(root, "rev-list", "--count", f"{mb.stdout.strip()}..HEAD", text=True)
     if cnt.returncode == 0 and cnt.stdout.strip().isdigit() and int(cnt.stdout.strip()) > 1:
      return "since_rev_may_be_truncated"
     break
 except Exception:
  return None
 return None
def _chk_ap_tok(s_toks, digs, ap_txt, ap_raw, fd, req_one):
 _req(len(s_toks) == 1 if req_one else len(s_toks) <= 1, "missing_approval_scope_digest" if (req_one and not s_toks) else "duplicate_approval_scope_digest")
 if not s_toks:
  return None
 _req(bool(H64(s_toks[0])), f"invalid_approval_scope_digest:{s_toks[0]}")
 _req(s_toks[0] == digs[0], "approval_scope_mismatch", expected=s_toks[0], actual=digs[0])
 if req_one or "待确认" not in ap_txt:
  check_delta_scope(ap_raw, fd / REC, digs)
 return s_toks[0]

def verify_feature_dir(fd, phase="verified", *, archive=False, receipt=False, scope_only=False, since_snap=None, since_rev=None, repo_root=None):
 _req(not receipt or (phase == "verified" and not archive and not scope_only), "receipt_requires_verified_delivery")
 inp = {} if receipt else None
 _req(not fd.is_symlink(), f"symlink_rejected:{fd.name}")
 _req(fd.exists() and fd.is_dir(), f"feature_dir_not_found:{fd}")
 fd = fd.resolve()
 for rt, ds, fs in os.walk(fd, followlinks=False):
  b = Path(rt)
  for x in [*ds, *(f for f in fs if f.lower().endswith(".md") or (b / f).is_dir())]:
   _req(not (b / x).is_symlink(), f"symlink_rejected:{x}")
 raw, cl, ni = _read_md(fd / "task.md", "task.md", inp=inp)
 lns, top = len(raw.splitlines()), _top(cl)
 st = _bq("阶段状态", top)
 _req(len(st) == 1, "invalid_stage_state:missing_or_duplicate")
 state = _unq(st[0])
 if scope_only:
  _req(state in ALL_ST, f"invalid_stage_state:{state}")
 else:
  _req(lns <= 100, f"task_lines_exceeded:{lns}")
  _req(not TCB_RE.search(ni), "table_checkbox_forbidden")
  _req((phase == "spec-gate" and state in SG_ST) or (phase == "verified" and state == "verified"), f"invalid_stage_state:{state}")
 ap = _bq("批准记录", top)
 _req(len(ap) == 1 and bool(_unq(ap[0])), "invalid_approval_record:empty_or_missing")
 ap_raw = extract_approval_raw_line(raw, top)
 s_toks = re.findall(r"(?<![A-Za-z0-9_-])scope-v1=([^\s>\"'`]+)", ap_raw)
 sp = fd / "spec.md"
 cpx = sp.exists() or (fd / VER).exists() or _has_comp(raw)
 if scope_only:
  project_root(fd, "verified", repo_root=repo_root)
  _, _, raw_sp, has_u = _val_spec(sp, state, set(), sync=False) if cpx else ("", [], "", True)
  base = {"ok": True, "mode": "check-scope", "complex": cpx, "stage_state": state}
  if state == "pending_req_approval" and cpx and not has_u:
   return {**base, "scope_sha256": None, "approval_scope_v1": None, "scope_matches_approval": None}
  digs, dmap_sc = _scope_info("complex" if cpx else "regular", extract_scope_section(raw_sp if cpx else raw, complex_mode=cpx))
  ap_sha = _chk_ap_tok(s_toks, digs, ap[0], ap_raw, fd, False)
  res = {**base, "scope_sha256": digs[0], "ac_sha256": digs[1], "prose_sha256": digs[2], "approval_scope_v1": ap_sha, "scope_matches_approval": True if ap_sha else None}
  if (pg := _prev_gate(fd / REC)) is not None:
   res["delta"] = _delta_diff(pg, digs)
  if ws := _hygiene_warnings(fd, cl, dmap_sc, v34=bool(s_toks), state=state, raw_sp=raw_sp if cpx else ""):
   res["warnings"] = ws
  return res
 v34 = (not archive) and (phase == "spec-gate" or receipt or bool(s_toks))
 _req(phase != "spec-gate" or "待确认" in ap[0], "invalid_approval_record:missing_pending")
 _req(phase != "verified" or "待确认" not in ap[0], "invalid_approval_record:contains_pending")
 _req(phase != "verified" or not re.search(r"^[ \t]*#{1,6}[ \t]+本次请确认(?:\s|$)", cl, re.M), "confirmation_section_remaining")
 tasks, seen = [], set()
 for ln in cl.splitlines():
  if m := TI_RE.match(ln):
   mk, rest = m[1], (m[2] or "").strip()
   idm = SNG_RE.search(strip_code_and_comments(DEP_RE.sub(" ", rest), strip_inline_code=True)) or (SNG_RE.fullmatch(lt[1].strip()) if (lt := re.match(r"^`([^`\n]+)`", rest)) else None)
   _req(idm is not None, f"missing_task_id:{rest[:40]}")
   _req((tid := f"T{int(idm[1])}") not in seen, f"duplicate_task_id:{tid}")
   seen.add(tid)
   tasks.append((tid, mk))
 _req(bool(tasks), "no_task_checkboxes")
 tids, unck = {t for t, _ in tasks}, [t for t, m in tasks if m == " "]
 _req(phase != "spec-gate" or bool(unck), "no_unchecked_tasks_in_spec_gate")
 _req(phase != "verified" or not unck, f"unchecked_tasks_remaining:{','.join(unck)}")
 vtbls = _tables(_sec(r"^[ \t]*##[ \t]+验证摘要与阻塞[ \t]*$", cl, "missing_verification_section"))
 _req(bool(vtbls) and bool(vtbls[0][1]), "empty_verification_table")
 passed = 0
 for row in vtbls[0][1]:
  _req(len(row) >= 3, "invalid_verification_table_row")
  sv, ev = _unq(row[1]), row[2].strip()
  _req(bool(VST_RE.match(sv)), f"invalid_table_status:{sv}")
  if phase == "verified":
   if sv == "通过":
    passed += int(archive or _unq(row[0]) != "Feature Map")
    _req(bool(_unq(ev)), "empty_verification_evidence")
   else:
    _req(sv.startswith("不适用（"), f"unverified_table_row:{sv}")
   _no_vol(ev)
 _req(phase != "verified" or passed >= 1, "unverified_table_row:no_passed_rows")
 blk = _bq("当前阻塞", cl, "[-*+]?")
 _req((len(blk) == 1 and _unq(blk[0]) == "无") if phase == "verified" else (bool(blk) and bool(_unq(blk[0]))), "active_blocker_remaining" if phase == "verified" else "missing_blocker_field")
 vc, utbls, raw_sp, has_u, ext_v = "", [], "", True, None
 if not cpx:
  nc = re.sub(r"^[ \t]*#{1,6}[ \t]+本次请确认(?:\s.*)?$(?:\n(?!^[ \t]*#{1,2}[ \t]+).*)*", "", cl, flags=re.M)
  nc = nc if archive else re.split(r"^[ \t]*##[ \t]+验证摘要与阻塞[ \t]*$", nc, maxsplit=1, flags=re.M)[0]
  body = "\n".join(ln for ln in nc.splitlines() if not re.match(r"^[ \t]*#", ln) and not TI_RE.match(ln))
  _req(bool(re.search(r"\bAC-?\d+\b", body) or re.search(r"(?:验收标准|验收条件|\bAC\b)[^\n:：]*[:：][ \t]*\S+", body)), "missing_regular_ac")
 else:
  body, utbls, raw_sp, has_u = _val_spec(sp, state, tids, inp)
  if phase == "verified":
   _, vc, _ = _read_md(fd / VER, VER, cb_err="verification_checkbox_forbidden", inp=inp)
   _req(len(_bq("(?:验收)?结论状态", vc)) <= 1, "duplicate_verification_status_header")
   vst = _bq("(?:验收)?结论状态", _top(vc))
   ext_v = _parse_external_verdict(vc)
   if len(vst) == 1:
    _req(_unq(vst[0]) in {"通过", "有条件通过"}, f"verification_not_passed:{_unq(vst[0])}")
    if ext_v is not None:
     _req(ext_v["local"] == "GO", f"verification_not_passed:{ext_v['local']}")
     _req(not ext_v["open_blocked"], "verification_not_passed:open_defects")
   elif ext_v is not None:
    _req(ext_v["local"] == "GO", f"verification_not_passed:{ext_v['local']}")
    _req(not ext_v["open_blocked"], "verification_not_passed:open_defects")
   else:
    raise GateViolation("verification_not_passed:missing")
 vis, dmap = False, None
 res = {"ok": True, "mode": "archive" if archive else "phase", "delivery": phase == "verified" and not archive, "phase": phase, "complex": cpx, "stage_state": state, "task_lines": lns, "tasks": sorted(tids, key=lambda x: int(x[1:]))}
 if ext_v is not None:
  res["external_verdict_id"] = ext_v["id"]
  res["external_verdict_local"] = ext_v["local"]
 if not archive:
  root, own, fb = project_root(fd, phase, inp, repo_root=repo_root)
  ds = [r for r in vtbls[0][1] if _unq(r[0]) == "Feature Map"]
  _req(bool(ds), "missing_feature_map_declaration")
  for _, st_m, ev_m, *_ in ds:
   if _unq(st_m).startswith("不适用（"):
    _req(len(ds) == 1, "mixed_feature_map_declarations")
   else:
    _req((pr := re.fullmatch(r"`([^`]+)`\s+`([^`]+)`", ev_m)) is not None, "invalid_feature_map_declaration")
    check_map(root, Path(pr[1]), Path(pr[2]), phase == "spec-gate", [], inp)
  vis = any(_unq(r[1]) == "通过" for r in ds)
  if phase == "verified" and vis and not v34:
   _req(business_evidence(vtbls[0][1], body, vc), "missing_business_ac_evidence")
  if cpx and (phase == "spec-gate" or (phase == "verified" and v34)):
   for issue in _outside_sec1_issues(raw_sp):
    raise GateViolation(issue)
   if ANCHOR_OUT_RE.search(cl):
    raise GateViolation("goal_anchor_outside_section1")
   if vc and ANCHOR_OUT_RE.search(vc):
    raise GateViolation("goal_anchor_outside_section1")
   if phase == "spec-gate" and (fd / VER).is_file() and not (fd / VER).is_symlink():
    try:
     if ANCHOR_OUT_RE.search(strip_code_and_comments(_lf_norm((fd / VER).read_text("utf-8")))):
      raise GateViolation("goal_anchor_outside_section1")
    except (OSError, UnicodeDecodeError):
     pass
  if phase == "spec-gate" and cpx and (pw := _premature_empty_verif_warning(fd)):
   res.setdefault("warnings", []).append(pw)
  if phase == "spec-gate" and cpx and sp.is_file() and (w := _sec2_missing_matrix_warning(raw_sp)):
   res.setdefault("warnings", []).append(w)
  if phase == "spec-gate" and cpx and has_u:
   ws_paths = _count_writeset_paths(utbls, fd, root, fb)
   if len(ws_paths) > 25:
    res.setdefault("warnings", []).append("oversized_writeset_split_recommended")
  if phase == "spec-gate" and state == "pending_req_approval" and not has_u:
   res["scope_sha256"] = None
  else:
   digs, result_cells = None, {}
   try:
    digs, dmap = _scope_info("complex" if cpx else "regular", extract_scope_section(raw_sp if cpx else raw, complex_mode=cpx), result_cells=result_cells)
   except GateViolation:
    if v34:
     raise
   if digs and dmap:
    res["scope_sha256"], res["ac_sha256"], res["prose_sha256"] = digs
    if phase == "spec-gate" and (pg := _prev_gate(fd / REC)) is not None:
     res["delta"] = _delta_diff(pg, digs)
    if phase == "verified" and v34:
     _chk_ap_tok(s_toks, digs, ap[0], ap_raw, fd, True)
    check_unit_and_ac_coverage(phase, dmap, utbls, vtbls[0][1], vc, feature_dir=fd, root=root, fbase=fb, complex_mode=cpx, visible_map=vis, enforce_v34=v34, has_units=has_u, result_cells=result_cells, ext_verdict=(ext_v is not None))
  deleted = []
  if phase == "verified":
   vcnt, deleted = _chk_dlist(raw, cl, root, fd, inp, body, set(dmap) if (v34 and dmap) else None, fbase=fb, since_snap=since_snap, since_rev=since_rev)
   if since_snap is not None or since_rev is not None:
    res["verified_files"] = vcnt
   if since_rev is not None and (tw := _since_rev_truncation_warning(root, fd, since_rev)):
    res.setdefault("warnings", []).append(tw)
  if receipt:
   hd_sha, srev, dtr = _git_receipt_meta(root, since_rev=since_rev)
   res["receipt"] = _w_rec(fd, root, res, inp, own, deleted=deleted, head_commit=hd_sha, since_rev=srev, dirty_tracked=dtr)
 return res

def _ufields(pairs):
 r = {}
 for k, v in pairs:
  _req(k not in r, f"duplicate_checklist_field:{k}")
  r[k] = v
 return r

def _is_sibling_feature(root, rel, feat, fbase):
 if fbase is None:
  return False
 cand = Path(os.path.normpath(str(root / rel)))
 return cand.is_relative_to(fbase) and cand != fbase and not cand.is_relative_to(feat)

def _load_valid_receipt(rp):
 if not rp.is_file() or rp.is_symlink():
  return None
 try:
  rec = json.loads(rp.read_bytes())
 except Exception:
  return None
 return rec if isinstance(rec, dict) and isinstance(rec.get("sha256"), dict) and rec["sha256"] else None

def _verify_receipt_disk(root, feat, rec):
 for nm, dg in rec["sha256"].items():
  rel = Path(nm)
  _req(nm == rel.as_posix() and not rel.is_absolute() and ".." not in rel.parts and isinstance(dg, str) and bool(H64(dg)), f"invalid_checklist_file:{nm}")
  p = root / rel
  _req(not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(root), f"checklist_digest_mismatch:{nm}")
  _req(_h256(p.read_bytes()) == dg, f"checklist_digest_mismatch:{nm}")
 dels = rec.get("deleted", [])
 _req(isinstance(dels, list), "invalid_receipt")
 for nm in dels:
  rel = Path(nm)
  _req(isinstance(nm, str) and nm == rel.as_posix() and not rel.is_absolute() and ".." not in rel.parts, f"invalid_checklist_file:{nm}")
  p = root / rel
  _req(not p.exists() and not p.is_symlink(), f"checklist_digest_mismatch:{nm}")

def _collect_since_files(root, feat, *, fbase=None, since_snap=None, since_rev=None):
 skip = _leaf(since_snap) if since_snap is not None else None
 chg = _changed_since_snapshot(root, since_snap, feat) if since_snap is not None else _changed_since_rev(root, since_rev)
 ge = _git_entries(root, skip)
 out, deleted, untracked_ext = {}, [], []
 for nm in sorted(chg):
  rel = Path(nm)
  if rel.is_absolute() or ".." in rel.parts or ".git" in rel.parts or rel.name in OS_JUNK:
   continue
  if _is_sibling_feature(root, rel, feat, fbase):
   continue
  p = root / rel
  if skip is not None and _leaf(p) == skip:
   continue
  if p == feat / REC or Path(os.path.normpath(str(p))).is_relative_to(root / CACHE):
   continue
  if not p.exists() and not p.is_symlink():
   deleted.append(rel.as_posix())
   continue
  if p.is_symlink() or not p.is_file():
   continue
  rl = p.resolve()
  if not rl.is_relative_to(root) or rl.is_relative_to(root / CACHE) or rl == feat / REC:
   continue
  if (inf := ge.get(nm)) and inf.get("status") == "??" and not rl.is_relative_to(feat):
   untracked_ext.append(rel.as_posix())
   continue
  out[_rpos(rl, root)] = _h256(p.read_bytes())
 _req(not untracked_ext, f"untracked_files_outside_feature:{','.join(sorted(untracked_ext))}")
 if since_rev is not None and not out and not deleted:
  raise GateViolation("no_changes_since_rev")
 return out, sorted(deleted)

def _chk_dlist(raw, cl, root, feat, inp, crit, dset=None, *, fbase=None, since_snap=None, since_rev=None):
 auto = (since_snap is not None) or (since_rev is not None)
 hs = list(re.finditer(r"^ {0,3}##[ \t]+交付清单[ \t]*$", cl, re.M))
 if not hs and inp is None and not auto:
  if (rec := _load_valid_receipt(feat / REC)) is not None and isinstance(rec.get("gate"), dict) and "verified_files" in rec["gate"]:
   _verify_receipt_disk(root, feat, rec)
  return 0, []
 fls, env, use_rec = {}, [], False
 if hs or not auto:
  _req(len(hs) == 1, "expected_one_delivery_checklist")
  sec = re.sub(r"^(?:[ \t]*\n)*", "", "\n".join(raw.splitlines()[cl.count("\n", 0, hs[0].start()) + 1 :]))
  _req((blk := re.match(r"^ {0,3}(`{3,}|~{3,})json[ \t]*\n(.*?)\n {0,3}\1[ \t]*(?:\n|$)", sec, re.S)) is not None, "invalid_checklist_block")
  try:
   dt = json.loads(blk[2], object_pairs_hook=_ufields)
  except json.JSONDecodeError as exc:
   raise GateViolation(f"invalid_checklist_json:{exc.msg}") from exc
  if auto:
   _req(isinstance(dt, dict) and set(dt) <= {"files", "env"} and "env" in dt, "invalid_checklist_fields")
   fls, env = dt.get("files", {}), dt["env"]
   _req(isinstance(fls, dict), "invalid_checklist_fields")
  else:
   _req(isinstance(dt, dict) and set(dt) <= {"files", "env"} and "env" in dt, "invalid_checklist_fields")
   has_f = "files" in dt
   fls, env = dt.get("files", {}), dt["env"]
   _req(isinstance(fls, dict), "invalid_checklist_fields")
   if not fls:
    if inp is None and (rec := _load_valid_receipt(feat / REC)) is not None:
     use_rec = True
    else:
     _req(has_f, "invalid_checklist_fields")
     raise GateViolation("empty_checklist_files")
 _req(isinstance(env, list), "invalid_checklist_env")
 app = dset if dset is not None else set(AC_ID.findall(crit))
 for cd in env:
  _req(isinstance(cd, dict) and set(cd) == {"ac", "source", "expected"} and all(isinstance(v, str) and v.strip() and not PH_RE.search(v) for v in cd.values()), "invalid_checklist_env")
  ids = expand_ac_refs(cd["ac"]) if dset is not None else re.split(r"[、,，\s]+", cd["ac"].strip())
  _req(bool(ids) and set(ids) <= app, "unknown_checklist_ac")
 if use_rec:
  _verify_receipt_disk(root, feat, _load_valid_receipt(feat / REC))
  return 0, []
 for nm, dg in fls.items():
  rel = Path(nm)
  _req(nm == rel.as_posix() and not rel.is_absolute() and ".." not in rel.parts and isinstance(dg, str) and bool(H64(dg)), f"invalid_checklist_file:{nm}")
  p, rl = root / rel, (root / rel).resolve()
  _req(rl.is_relative_to(root) and ".git" not in _rpos(rl, root).split("/") and not rl.is_relative_to(root / CACHE) and rl != feat / REC and p.is_file(), f"invalid_checklist_target:{nm}")
  _req((act := _h256(p.read_bytes())) == dg, f"checklist_digest_mismatch:{nm}")
  if inp is not None:
   _req(inp.setdefault(p, act) == act, f"gate_input_changed:{nm}")
 merged, deleted = dict(fls), []
 if auto:
  auto_fls, deleted = _collect_since_files(root, feat, fbase=fbase, since_snap=since_snap, since_rev=since_rev)
  for nm, act in auto_fls.items():
   if nm in fls:
    _req(fls[nm] == act, f"checklist_digest_mismatch:{nm}")
   if inp is not None:
    _req(inp.setdefault(root / nm, act) == act, f"gate_input_changed:{nm}")
   merged[nm] = act
  _req(bool(merged) or bool(deleted), "empty_checklist_files")
 return len(merged), deleted

def _w_rec(feat, root, res, inp, own, *, deleted=None, head_commit=None, since_rev=None, dirty_tracked=None):
 tg = feat / REC
 _req(not tg.is_symlink(), f"symlink_rejected:{tg.name}")
 fps = {}
 for p, dg in inp.items():
  rel = _rpos(p, root)
  _req(_h256(p.read_bytes()) == dg, f"gate_input_changed:{rel}")
  fps[rel] = dg
 if own and own["source"] == "git":
  _req(project_root(feat, "verified", expected=own, repo_root=root)[:2] == (root, own), "receipt_ownership_changed")
 payload = {"schema_version": 3, "head_commit": head_commit, "since_rev": since_rev, "dirty_tracked_files": sorted(dirty_tracked or []), "task": _rpos(feat / "task.md", root), "gate": res, "sha256": fps, **({"deleted": sorted(deleted)} if deleted else {}), **({"ownership": own} if own else {})}
 dt = (_jd(payload, indent=2, sort_keys=True) + "\n").encode()
 if tg.exists():
  _req(tg.is_file(), f"invalid_receipt_target:{tg.name}")
  if tg.read_bytes() == dt:
   return _rpos(tg, root)
 tmp = tempfile.NamedTemporaryFile(dir=feat, prefix=".delivery-receipt-", delete=False)
 try:
  with tmp:
   tmp.write(dt)
  os.replace(tmp.name, tg)
 finally:
  Path(tmp.name).unlink(missing_ok=True)
 return _rpos(tg, root)

def _leaf(p):
 return p.parent.resolve() / p.name
def _rel(lf, rr):
 return _nfc(lf.relative_to(rr).as_posix()) if lf.is_relative_to(rr) else _nfc(lf.as_posix())
def _dig(p):
 return {"sha256": "SYMLINK", "symlink_target": os.readlink(p)} if p.is_symlink() else ({"sha256": "DELETED"} if not p.exists() else ({"sha256": _h256(p.read_bytes())} if p.is_file() else {"sha256": "DIR"}))

def _git_entries(rr, skip):
 _req(rr.exists() and rr.is_dir(), f"repo_root_not_found:{rr}")
 pr = _git(rr, "status", "-z", "--porcelain=v2", "-uall")
 _req(pr.returncode == 0, f"git_status_failed:{pr.stderr.decode('utf-8', 'replace').strip()}")
 rrr = rr.resolve()
 srel, toks, out, i = _rel(skip, rrr) if skip is not None else None, [t for t in pr.stdout.split(b"\x00") if t], {}, 0
 while i < len(toks):
  tok, i = toks[i], i + 1
  # Porcelain v2 includes the staged blob and modes even when XY stays MM.
  # Split only the fixed fields so spaces and newlines in paths survive.
  kind = tok[:1]
  prefix = {b"?": 1, b"1": 8, b"2": 9, b"u": 10}.get(kind)
  _req(prefix and len(fields := tok.split(b" ", prefix)) == prefix + 1, f"malformed_git_status_token:{tok!r}")
  xy = "??" if kind == b"?" else fields[1].decode("ascii").replace(".", " ")
  raw_r = fields[-1].decode()
  rp, orig = _nfc(raw_r), None
  if kind == b"2":
   _req(i < len(toks), f"missing_rename_source_for:{rp}")
   orig, i = _nfc(toks[i].decode()), i + 1
  if srel is not None and rp == srel and orig is None:
   continue
  dk = rr / raw_r
  if not dk.is_symlink() and not dk.exists():
   dk = rr / rp
  out[rp] = {**_dig(dk), "status": xy, "orig_path": orig}
  if kind != b"?" and xy[0] != " ":
   out[rp]["index"] = b" ".join(fields[3:10] if kind == b"u" else [fields[4], fields[7]]).decode("ascii")
 return out

def _feat_files(rr, fdir, skip):
 if fdir is None or (not fdir.exists() and not fdir.is_symlink()):
  return {}
 rrr = rr.resolve()
 if fdir.is_symlink():
  return {_rel(lf, rrr): _dig(fdir)} if (lf := _leaf(fdir)) != skip else {}
 out = {}
 for rt, ds, fs in os.walk(fdir, followlinks=False):
  b, br = Path(rt), Path(rt).resolve()
  for d in ds:
   if (b / d).is_symlink() and (br / d) != skip:
    out[_rel(br / d, rrr)] = _dig(b / d)
  for f in fs:
   if (br / f) != skip:
    out[_rel(br / f, rrr)] = _dig(b / f)
 return out

_ALLOW_FORBIDDEN_ALIASES = {".", "./", "/", "*", "**", "**/*", "~", "ALL", "all"}

def _expand_brace_token(token, *, max_depth=5, max_items=256):
 depth, cur = 0, 0
 for ch in token:
  if ch == "{":
   cur += 1
   _req(cur <= max_depth, f"invalid_allow_pattern:brace_depth_exceeded:{token}")
   depth = max(depth, cur)
  elif ch == "}":
   _req(cur > 0, f"invalid_allow_pattern:unbalanced_braces:{token}")
   cur -= 1
 _req(cur == 0, f"invalid_allow_pattern:unbalanced_braces:{token}")
 if depth == 0:
  return [token]
 items = [token]
 while True:
  nxt = []
  changed = False
  for it in items:
   m = re.search(r"\{([^{}]*)\}", it)
   if not m:
    nxt.append(it)
    continue
   changed = True
   body = m[1]
   _req(bool(body) and "," in body, f"invalid_allow_pattern:invalid_brace:{token}")
   parts = body.split(",")
   _req(all(bool(p.strip()) for p in parts), f"invalid_allow_pattern:empty_brace_item:{token}")
   pre, suf = it[: m.start()], it[m.end() :]
   for p in parts:
    nxt.append(pre + p.strip() + suf)
    _req(len(nxt) <= max_items, f"invalid_allow_pattern:too_many_expansions:{token}")
  items = nxt
  if not changed:
   return items

def _expand_allow_patterns(pats):
 expanded = []
 for raw in pats:
  pt = _nfc(raw.strip().replace("\\", "/"))
  _req(bool(pt), "invalid_allow_pattern:empty")
  _req(pt not in _ALLOW_FORBIDDEN_ALIASES, f"invalid_allow_pattern:alias:{raw}")
  _req(not pt.startswith(("/", "~/", "$")) and not re.match(r"^[A-Za-z]:/", pt), f"invalid_allow_pattern:alias:{raw}")
  for exp in _expand_brace_token(pt):
   norm = re.sub(r"^(?:\./)+", "", exp.strip())
   segs = [s for s in norm.split("/") if s]
   _req(
    bool(norm)
    and norm not in _ALLOW_FORBIDDEN_ALIASES
    and not norm.startswith(("/", "~/", "$"))
    and not re.match(r"^[A-Za-z]:/", norm)
    and ".." not in segs
    and bool(segs)
    and not all(re.fullmatch(r"[*?.]+", s) for s in segs),
    f"invalid_allow_pattern:alias:{raw}",
   )
   expanded.append(norm)
 return expanded

def _allowed(rp, pats):
 nm = _nfc(rp)
 for raw in pats:
  pt = re.sub(r"^(?:\./)+", "", _nfc(raw.strip().replace("\\", "/")))
  if pt and pt != "/" and (nm == (bs := pt.rstrip("/")) or (not any(c in pt for c in "*?[") and nm.startswith(bs + "/")) or fnmatch.fnmatchcase(nm, pt)):
   return True
 return False

def _snapshot_head(rr):
 head = _git(rr, "--no-replace-objects", "rev-parse", "--verify", "HEAD^{commit}", text=True)
 if head.returncode == 0:
  return head.stdout.strip()
 # Only a branch without a first commit has a valid empty baseline.
 branch = _git(rr, "symbolic-ref", "-q", "HEAD", text=True)
 _req(branch.returncode == 0 and branch.stdout.startswith("refs/heads/") and
      _git(rr, "show-ref", "--verify", "--quiet", branch.stdout.strip()).returncode == 1, "snapshot_head_unavailable")
 return None

def _snapshot_fingerprint(head, entries):
 return _h256(_jd({"head": head, "git_entries": entries}, sort_keys=True))

def _committed_paths(rr, old, new):
 if old == new:
  return set()
 _req(new is not None, "snapshot_head_unavailable")
 if old is None:
  paths = _git(rr, "--no-replace-objects", "ls-tree", "-r", "-z", "--full-tree", "--name-only", new, "--")
 else:
  _req(len(old) == len(new) and _git(rr, "--no-replace-objects", "cat-file", "-t", old).stdout == b"commit\n",
       "snapshot_baseline_unavailable")
  # Treat a rename as deletion + addition so both paths need authorization.
  paths = _git(rr, "--no-replace-objects", "diff", "--no-ext-diff", "--no-renames", "--no-relative",
               "--ignore-submodules=none", "--name-only", "-z", old, new, "--")
 _req(paths.returncode == 0, "snapshot_diff_failed")
 return {_nfc(p.decode()) for p in paths.stdout.split(b"\0") if p}

def _changed_since_snapshot(rr, sp, fd):
 sk = _leaf(sp)
 head = _snapshot_head(rr)
 cg, chg = _git_entries(rr, sk), set()
 _req(sp.is_file(), f"snapshot_not_found:{sp}")
 try:
  sn = json.loads(sp.read_text("utf-8"))
 except (UnicodeDecodeError, json.JSONDecodeError) as exc:
  raise GateViolation(f"invalid_snapshot:{exc}") from exc
 _req(isinstance(sn, dict) and sn.get("version") == 1 and "head" in sn and
      isinstance(sn.get("git_entries"), dict) and isinstance(sn.get("feature_files"), dict) and
      (sn.get("feature_dir") is None or isinstance(sn["feature_dir"], str)), "invalid_snapshot_schema")
 _req(sn.get("repo_root") == _nfc(str(rr.resolve())), "snapshot_repo_mismatch")
 old, og, of = sn["head"], sn["git_entries"], sn["feature_files"]
 _req(old is None or (isinstance(old, str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", old)), "invalid_snapshot_head")
 _req(sn.get("workspace_fingerprint") == _snapshot_fingerprint(old, og), "snapshot_fingerprint_mismatch")
 chg.update(_committed_paths(rr, old, head))
 cf = _feat_files(rr, fd or (Path(sn["feature_dir"]) if sn.get("feature_dir") else None), sk)
 _req(head == _snapshot_head(rr), "snapshot_head_changed")
 for p in set(cg) | set(og):
  if (ci := cg.get(p)) != (oi := og.get(p)):
   chg.add(_nfc(p))
   chg.update(_nfc(str(it["orig_path"])) for it in (ci, oi) if isinstance(it, dict) and it.get("orig_path"))
 chg.update(_nfc(fp) for fp in (set(cf) | set(of)) if cf.get(fp) != of.get(fp))
 return chg

def _changed_since_rev(rr, rev):
 _req(isinstance(rev, str) and bool(rev.strip()), "invalid_since_rev:empty")
 pr = _git(rr, "--no-replace-objects", "rev-parse", "--verify", f"{rev}^{{commit}}", text=True)
 _req(pr.returncode == 0, f"invalid_since_rev:{rev}")
 old, head = pr.stdout.strip(), _snapshot_head(rr)
 chg = set(_committed_paths(rr, old, head))
 for p, inf in _git_entries(rr, None).items():
  chg.update([p, *([inf["orig_path"]] if inf.get("orig_path") else [])])
 _req(head == _snapshot_head(rr), "snapshot_head_changed")
 return chg

def check_writes(rr, sp, fd, pats):
 exp_pats = _expand_allow_patterns(pats)
 if not sp:
  chg = set()
  for p, inf in _git_entries(rr, None).items():
   chg.update([p, *([inf["orig_path"]] if inf.get("orig_path") else [])])
 else:
  chg = _changed_since_snapshot(rr, sp, fd)
 _req(not (v := sorted(p for p in chg if not _allowed(p, exp_pats))), "unauthorized_write_detected", violations=v)
 return {"ok": True, "mode": "check-writes", "changed": sorted(chg), "violations": []}

def main(argv=None):
 try:
  p = _Parser(prog="verify_feature.py")
  for fl in ("--feature-dir", "--write-snapshot", "--repo-root", "--since", "--index", "--entry"):
   p.add_argument(fl, type=Path)
  p.add_argument("--since-rev", type=str)
  p.add_argument("--phase", choices=("spec-gate", "verified"))
  for fl in ("--check-ownership", "--check-scope", "--check-writes", "--check-feature-map", "--audit-feature-map", "--prewrite", "--check-archive", "--receipt"):
   p.add_argument(fl, action="store_true")
  p.add_argument("--allow", nargs="+", action="extend", default=[])
  a = p.parse_args(argv)
  _req(sum(map(bool, [a.phase, a.write_snapshot, a.check_writes, a.check_feature_map, a.audit_feature_map, a.check_archive, a.check_ownership, a.check_scope])) == 1, "invalid_arguments:mode")
  _req(a.check_feature_map or (a.audit_feature_map and not (a.entry or a.prewrite)) or not (a.index or a.entry or a.prewrite), "invalid_arguments:map")
  _req(not a.receipt or a.phase == "verified", "receipt_requires_verified_delivery")
  _req(not (a.since and a.since_rev), "invalid_arguments:since_conflict")
  _req(not a.since_rev or a.phase == "verified", "invalid_arguments:since_rev")
  nw = not (a.since or a.since_rev or a.allow)
  if a.write_snapshot:
   _req(a.repo_root and not a.since and not a.since_rev and not a.allow, "invalid_arguments:snapshot")
   rr, fd = _resolve_repo_and_feature(a.repo_root, a.feature_dir)
   sk = _leaf(a.write_snapshot)
   hd = _snapshot_head(rr)
   ge, ff = _git_entries(rr, sk), _feat_files(rr, fd, sk)
   _req(hd == _snapshot_head(rr), "snapshot_head_changed")
   a.write_snapshot.parent.mkdir(parents=True, exist_ok=True)
   sn = _nfc(str(a.write_snapshot))
   fp = _snapshot_fingerprint(hd, ge)
   a.write_snapshot.write_text(_jd({"version": 1, "repo_root": _nfc(str(rr)), "feature_dir": _nfc(str(fd)) if fd else None, "head": hd, "workspace_fingerprint": fp, "git_entries": ge, "feature_files": ff}, sort_keys=True) + "\n", "utf-8")
   res = {"ok": True, "mode": "write-snapshot", "snapshot": sn, "head": hd, "workspace_fingerprint": fp, "git_entry_count": len(ge), "feature_file_count": len(ff)}
  elif a.check_writes:
   _req(bool(a.repo_root), "invalid_arguments:repo_root")
   rr, fd = _resolve_repo_and_feature(a.repo_root, a.feature_dir)
   res = check_writes(rr, a.since, fd, a.allow)
  elif a.check_feature_map:
   _req(a.repo_root and a.index and a.entry and not (a.since or a.since_rev or a.feature_dir) and (a.prewrite or not a.allow), "invalid_arguments:map")
   res = check_map(a.repo_root, a.index, a.entry, a.prewrite, a.allow)
  elif a.audit_feature_map:
   _req(a.repo_root and not (a.entry or a.prewrite or a.since or a.since_rev or a.feature_dir or a.allow), "invalid_arguments:map")
   res = audit_map(a.repo_root, a.index)
  else:
   ok_args = (not a.allow) if a.phase == "verified" else nw
   _req(a.feature_dir and ok_args, "invalid_arguments:feature")
   rr, fd = _resolve_repo_and_feature(a.repo_root, a.feature_dir)
   res = check_ownership(fd, repo_root=rr) if a.check_ownership else (verify_feature_dir(fd, scope_only=True, repo_root=rr) if a.check_scope else verify_feature_dir(fd, a.phase or "verified", archive=a.check_archive, receipt=a.receipt, since_snap=a.since, since_rev=a.since_rev, repo_root=rr))
  sys.stdout.write(_jd(res) + "\n")
  return 0
 except GateViolation as exc:
  payload = {"ok": False, "error": exc.error, **exc.extra}
  if "hint" not in payload and (hint := _error_hint(exc.error)):
   payload["hint"] = hint
  sys.stderr.write(_jd(payload) + "\n")
  return 2
 except (OSError, ValueError, RuntimeError) as exc:
  sys.stderr.write(_jd({"ok": False, "error": str(exc)}) + "\n")
  return 2

if __name__ == "__main__":
 raise SystemExit(main())
