#!/usr/bin/env python3
import sys
sys.dont_write_bytecode = True
import argparse, base64, hashlib, importlib.util, json, os, posixpath, re, shutil, stat, subprocess, tempfile
from pathlib import Path

PROTOCOL_VERSION = 5
ROOT_FILES = {"framework.yaml", "LICENSE"}
ROOT_DIRS = {"agents", "skills", "workflow", "templates"}
FORBIDDEN = {"__pycache__", ".DS_Store"}
EXCL = ("skills/system/",)
HEX64, HEX40 = re.compile(r"[0-9a-f]{64}\Z"), re.compile(r"[0-9a-f]{40}\Z")
HOSTS = ("codex", "claude-code", "opencode", "agents-md")
HOST_ALIASES = {"zed": "agents-md"}
TPL_REL = "skills/setup-requirement-workflow/assets/templates"
CREG_REL = "skills/setup-requirement-workflow/scripts/codex_registry.py"
CREL, LOCK = ".agents/requirement-workflow-cache", "workflow.lock.yaml"
PY_CANDS = ("python3.13", "python3.12", "python3.11", "python3.10", "/opt/homebrew/bin/python3", "/usr/bin/python3")
BLOCKS = (
 ("AGENTS.md", "project-entry-light.md", b"requirement-workflow:", b"<!-- requirement-workflow:begin -->", b"<!-- requirement-workflow:end -->"),
 (".gitignore", "gitignore.txt", b"requirement-workflow-local:", b"# requirement-workflow-local:begin", b"# requirement-workflow-local:end"),
 ("CLAUDE.md", "claude-entry.md", b"requirement-workflow-bridge:", b"<!-- requirement-workflow-bridge:begin -->", b"<!-- requirement-workflow-bridge:end -->"),
)
ROLES = {
 "product": ("product-agent", "requirement-analysis", "澄清需求并输出验收标准"),
 "development": ("development-agent", "feature-development", "实现已批准需求并完成自验"),
 "testing": ("testing-agent", "acceptance-testing", "独立验收当前开发基线并报告缺陷"),
 "bug": ("bug-agent", "bug-fixing", "诊断并修复缺陷并完成自验"),
}
DEF_WF = b'schema_version: 1\nworkspace:\n  features_dir: agent-features\ndocuments:\n  provider: local\n  feishu:\n    parent_node_url: null\n    write_enabled: false\napproval:\n  channel: coordinator\nissue_tracking:\n  binding: "off"\n  sync: "off"\n'
_TPL_RE = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0d\x0e-\x1f\x7f]")
_CMAP = {"\x08": r"\b", "\x0c": r"\f", "\x0d": r"\r"}
_LINK_RE = re.compile(r"(?m)^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:^ {0,3}\1[ \t]*(?=\r?\n|\Z)|\Z)|<!--[\s\S]*?-->|(`+)(?!`)[^\n]*?(?<!`)\2(?!`)|\]\(([^)\s]+)\)")

class HelperError(ValueError):
 pass
def _req(ok, err):
 if not ok:
  raise HelperError(err)
def normalize_hosts(raw):
 _req(isinstance(raw, str), "unsupported_or_empty_hosts")
 hs = list(dict.fromkeys(HOST_ALIASES.get(h, h) for h in (x.strip() for x in raw.split(",")) if h))
 _req(bool(hs) and all(h in HOSTS for h in hs), "unsupported_or_empty_hosts")
 return hs
def _bad_loc(loc):
 return not isinstance(loc, str) or not loc.strip() or ("://" in loc and "@" in loc.split("://", 1)[1].split("/", 1)[0])

def parse_simple_yaml(text):
 root = {}
 stk, need = [root], False
 for no, raw in enumerate(text.splitlines(), 1):
  _req("\t" not in raw, f"yaml_tab_rejected:{no}")
  if raw.lstrip(" ").startswith("#"):
   ln = ""
  else:
   q, ln = None, raw.rstrip(" ")
   for i, ch in enumerate(raw):
    if q is None:
     if ch in ('"', "'"):
      q = ch
     elif ch == "#" and (i == 0 or raw[i - 1] == " "):
      ln = raw[:i].rstrip(" ")
      break
    elif ch == q and (q == "'" or i == 0 or raw[i - 1] != "\\"):
     q = None
   _req(q is None, "yaml_unclosed_quote")
  if not ln.strip():
   continue
  ind = len(ln) - len(ln.lstrip(" "))
  _req(ind % 2 == 0, f"yaml_odd_indent:{no}")
  lvl = ind // 2
  if need:
   _req(lvl == len(stk) - 1, f"yaml_unexpected_indent:{no}")
   need = False
  else:
   _req(lvl < len(stk), f"yaml_unexpected_indent:{no}")
   del stk[lvl + 1 :]
  bd = ln[ind:]
  _req(":" in bd, f"yaml_invalid_line:{no}")
  rk, rv = bd.split(":", 1)
  k = rk.strip()
  _req(rk == k and bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k)) and (not rv or rv.startswith(" ")), f"yaml_invalid_key:{no}" if (rk != k or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k)) else f"yaml_invalid_line:{no}")
  rest, cur = rv.strip(), stk[lvl]
  _req(k not in cur, f"yaml_duplicate_key:{k}")
  if rest == "":
   cur[k] = chd = {}
   stk.append(chd)
   need = True
  elif rest in ("null", "~"):
   cur[k] = None
  elif rest in ("true", "false"):
   cur[k] = rest == "true"
  elif re.fullmatch(r"-?[0-9]+", rest):
   cur[k] = int(rest)
  else:
   _req(not rest.startswith(("&", "*")), "yaml_anchor_rejected")
   if rest[0] in ('"', "'"):
    _req(len(rest) >= 2 and rest[-1] == rest[0], "yaml_unclosed_quote")
    rest = rest[1:-1]
   cur[k] = rest
 _req(not need, "yaml_empty_mapping_rejected")
 return root

def _read_fw(pr):
 fw = parse_simple_yaml((pr / "framework.yaml").read_text("utf-8"))
 ver, pv = fw.get("version"), fw.get("protocol_version")
 _req(fw.get("schema_version") == 1 and fw.get("name") == "multi-agent-requirement-workflow" and isinstance(ver, str) and bool(ver.strip()), "invalid_framework_yaml")
 _req(type(pv) is int and pv == PROTOCOL_VERSION, "invalid_protocol_version")
 return fw
def _fmt_lock(fw, sha, kd, loc, rev):
 return f"schema_version: 1\npackage:\n  name: {fw['name']}\n  version: {fw['version']}\n  protocol_version: {PROTOCOL_VERSION}\n  sha256: {sha}\nsource:\n  kind: {kd}\n  location: {loc}\n  revision: {'null' if rev is None else rev}\n".encode()
def _bad_art(p):
 _req(p.name not in FORBIDDEN and p.suffix not in {".pyc", ".pyo"}, f"bytecode or system artifact rejected: {p}")
def _no_sym_root(raw_path):
 p = Path(os.path.abspath(os.fspath(raw_path)))
 _req(not (os.path.lexists(p) and stat.S_ISLNK(p.lstat().st_mode)), f"symlink_rejected:{p}")
 return p.resolve()
def _no_sym_under(root, p):
 root_real = root.resolve()
 abs_p = Path(os.path.abspath(os.fspath(p))) if p.is_absolute() else Path(os.path.abspath(os.fspath(root_real / p)))
 try:
  rel = abs_p.relative_to(root_real)
 except ValueError:
  try:
   rel = abs_p.relative_to(Path(os.path.abspath(os.fspath(root))))
  except ValueError:
   raise HelperError(f"symlink_rejected:{p}")
 cur = root_real
 for part in rel.parts:
  _req(part != "..", f"symlink_rejected:{p}")
  cur = cur / part
  _req(not (os.path.lexists(cur) and stat.S_ISLNK(cur.lstat().st_mode)), f"symlink_rejected:{cur}")
def _no_sym(p):
 _no_sym_root(p)

def compute_digest(root):
 _req(stat.S_ISDIR(root.lstat().st_mode), "package root must be an ordinary directory")
 names, exp = {p.name for p in root.iterdir()}, ROOT_FILES | ROOT_DIRS
 _req(names == exp, f"missing={sorted(exp - names)}, extra={sorted(names - exp)}")
 rows = []
 def visit(p):
  _bad_art(p)
  m = p.lstat().st_mode
  if stat.S_ISREG(m):
   rows.append([p.relative_to(root).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest()])
  elif stat.S_ISDIR(m):
   ch = list(p.iterdir())
   _req(bool(ch), f"empty_package_directory_present:{p.relative_to(root).as_posix()}")
   for c in ch:
    visit(c)
  else:
   raise HelperError(f"link or special file rejected: {p}")
 for n in names:
  p = root / n
  _req((stat.S_ISDIR if n in ROOT_DIRS else stat.S_ISREG)(p.lstat().st_mode), f"unexpected package entry type: {p}")
  visit(p)
 rows.sort(key=lambda r: r[0])
 return {"file_count": len(rows), "sha256": hashlib.sha256(_jcs(rows).encode()).hexdigest()}

def _git_env():
 return {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
def _global_cache_root():
 ov = os.environ.get("REQUIREMENT_WORKFLOW_CACHE_HOME", "").strip()
 if ov:
  return Path(ov).expanduser()
 xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
 if xdg:
  return Path(xdg).expanduser() / "multi-agent-requirement-workflow"
 return Path.home() / ".cache" / "multi-agent-requirement-workflow"

def _verify_cached_dir(cdir, expected_sha):
 try:
  if not os.path.lexists(cdir) or stat.S_ISLNK(cdir.lstat().st_mode) or not cdir.is_dir():
   return None
  inf = compute_digest(cdir)
  if inf["sha256"] != expected_sha:
   return None
  _read_fw(cdir)
  return inf
 except (HelperError, OSError, ValueError):
  return None

def _copy_verified_cache(cdir, dest, expected_sha):
 dest.mkdir(parents=True, exist_ok=True)
 def walk(p):
  _bad_art(p)
  m = p.lstat().st_mode
  if stat.S_ISDIR(m):
   for sub in p.iterdir():
    walk(sub)
  elif stat.S_ISREG(m):
   dp = dest / p.relative_to(cdir)
   dp.parent.mkdir(parents=True, exist_ok=True)
   dp.write_bytes(p.read_bytes())
  else:
   raise HelperError(f"link or special file rejected: {p}")
 for n in ROOT_FILES | ROOT_DIRS:
  walk(cdir / n)
 inf = compute_digest(dest)
 _req(inf["sha256"] == expected_sha, "framework_integrity_mismatch")
 _read_fw(dest)
 return inf

def _mirror_global_cache(staged, expected_sha):
 try:
  gr = _global_cache_root()
  if os.path.lexists(gr) and stat.S_ISLNK(gr.lstat().st_mode):
   return False
  gr.mkdir(parents=True, exist_ok=True)
  gr_real = gr.resolve()
  gdir = gr_real / expected_sha
  if os.path.lexists(gdir):
   if stat.S_ISLNK(gdir.lstat().st_mode):
    return False
   if _verify_cached_dir(gdir, expected_sha) is not None:
    return False
   corrupt = gr_real / f".corrupt-{os.getpid()}-{id(staged)}-{expected_sha[:12]}"
   try:
    gdir.rename(corrupt)
    shutil.rmtree(corrupt, ignore_errors=True)
   except OSError:
    return False
  tmp = gr_real / f".tmp-{os.getpid()}-{id(staged)}-{expected_sha[:12]}"
  shutil.rmtree(tmp, ignore_errors=True)
  shutil.copytree(staged, tmp)
  if compute_digest(tmp)["sha256"] != expected_sha:
   shutil.rmtree(tmp, ignore_errors=True)
   return False
  for p in tmp.rglob("*"):
   if p.is_file() and not p.is_symlink():
    os.chmod(p, 0o444)
  try:
   tmp.rename(gdir)
   return True
  except OSError:
   shutil.rmtree(tmp, ignore_errors=True)
   return False
 except (HelperError, OSError):
  return False

def _find_worktree_main_root(target_root):
 try:
  pr = subprocess.run(
   ["git", "-C", str(target_root), "rev-parse", "--git-dir", "--git-common-dir"],
   capture_output=True, text=True, env=_git_env(), timeout=10,
  )
  if pr.returncode != 0:
   return None
  lines = [ln.strip() for ln in pr.stdout.splitlines() if ln.strip()]
  if len(lines) != 2:
   return None
  gd = (target_root / lines[0]).resolve() if not Path(lines[0]).is_absolute() else Path(lines[0]).resolve()
  cd = (target_root / lines[1]).resolve() if not Path(lines[1]).is_absolute() else Path(lines[1]).resolve()
  if gd == cd or cd.name != ".git":
   return None
  mr = cd.parent
  return mr if mr != target_root.resolve() and mr.is_dir() else None
 except (OSError, subprocess.SubprocessError):
  return None

def _referenced_worktree_shas(target_root):
 shas = set()
 try:
  pr = subprocess.run(
   ["git", "-C", str(target_root), "worktree", "list", "--porcelain"],
   capture_output=True, text=True, env=_git_env(), timeout=10,
  )
  if pr.returncode != 0:
   return shas
  tr = target_root.resolve()
  for ln in pr.stdout.splitlines():
   if ln.startswith("worktree "):
    wt = Path(ln[len("worktree "):].strip())
    if wt.exists() and wt.resolve() == tr:
     continue
    lp = wt / LOCK
    if lp.is_file() and not lp.is_symlink():
     try:
      lk = parse_simple_yaml(lp.read_text("utf-8"))
      s = (lk.get("package") or {}).get("sha256")
      if isinstance(s, str) and HEX64.fullmatch(s):
       shas.add(s)
     except (HelperError, OSError, UnicodeDecodeError):
      pass
 except (OSError, subprocess.SubprocessError):
  pass
 return shas

def _clone_git_source(loc, rev, dest):
 try:
  cl = subprocess.run(
   ["git", "clone", "--quiet", "--no-checkout", loc, str(dest)],
   capture_output=True, text=True, env=_git_env(), timeout=60,
  )
  _req(cl.returncode == 0, f"restore_failed:source_unavailable:{cl.stderr.strip() or loc}")
  co = subprocess.run(
   ["git", "-C", str(dest), "checkout", "--quiet", rev],
   capture_output=True, text=True, env=_git_env(), timeout=30,
  )
  _req(co.returncode == 0, f"restore_failed:revision_unavailable:{rev}")
 except subprocess.TimeoutExpired as exc:
  raise HelperError(f"restore_failed:source_timeout:{loc}") from exc

def stage_clean_package(source_root, dest, *, include_working_tree=False):
 source_root = _no_sym_root(source_root)
 _req(source_root.is_dir(), "source_root_not_directory")
 tr = {e for e in subprocess.check_output(["git", "ls-files", "-z"], cwd=source_root, env=_git_env()).decode().split("\0") if e} if ((source_root / ".git").exists() and not include_working_tree) else None
 dest.mkdir(parents=True, exist_ok=True)
 def walk(p, top=False):
  rel = p.relative_to(source_root).as_posix()
  if not top and any(rel == px.rstrip("/") or rel.startswith(px) for px in EXCL):
   return
  _no_sym_under(source_root, p)
  _bad_art(p)
  m = p.lstat().st_mode
  if top:
   _req((stat.S_ISDIR if p.name in ROOT_DIRS else stat.S_ISREG)(m), f"unexpected package entry type: {p}")
  if stat.S_ISDIR(m):
   if tr is None:
    (dest / rel).mkdir(parents=True, exist_ok=True)
   for sub in p.iterdir():
    walk(sub)
  else:
   _req(stat.S_ISREG(m), f"non_regular_package_file:{rel}")
   if tr is None or rel in tr:
    dp = dest / rel
    dp.parent.mkdir(parents=True, exist_ok=True)
    dp.write_bytes(p.read_bytes())
 for n in ROOT_FILES | ROOT_DIRS:
  if os.path.lexists(source_root / n):
   walk(source_root / n, top=True)
 return compute_digest(dest)

def _merge_block(orig, blk, tok, bl, el, *, upg, ro):
 blk = blk if blk.endswith(b"\n") else blk + b"\n"
 cnt = orig.count(tok)
 _req(cnt in (0, 2), "adapter_modified:incomplete_or_duplicate_markers")
 if cnt == 2:
  sm, em = list(re.finditer(rb"(?m)^" + re.escape(bl) + rb"\r?\n", orig)), list(re.finditer(rb"(?m)^" + re.escape(el) + rb"(?:\r?\n|\Z)", orig))
  _req(len(sm) == 1 and len(em) == 1 and em[0].start() >= sm[0].end(), "adapter_modified:noncanonical_markers")
  s, e = sm[0].start(), em[0].end()
  nm = orig[s:e].replace(b"\r\n", b"\n")
  if (nm if nm.endswith(b"\n") else nm + b"\n") != blk:
   _req(upg and not ro, "adapter_modified:block_differs_without_upgrade")
   return orig[:s] + blk + orig[e:]
  return orig
 _req(not ro, "restore_failed:managed_block_missing")
 return orig + (b"\n" if orig and not orig.endswith(b"\n") else b"") + blk

def _load_codex_reg(pr):
 hp = pr / CREG_REL
 sp = importlib.util.spec_from_file_location("codex_registry", hp)
 rg = importlib.util.module_from_spec(sp)
 sp.loader.exec_module(rg)
 return hp, rg
def _toml_sub(hp, body, pl, err):
 sn = "import sys,importlib.util as u,json,base64 as b;sys.dont_write_bytecode=True;p=json.loads(sys.stdin.read());s=u.spec_from_file_location('cr',p['h']);m=u.module_from_spec(s);s.loader.exec_module(m);m.tomllib is None and sys.exit(3)\n" + body
 inp = json.dumps({"h": str(hp), **pl})
 for c in PY_CANDS:
  if exe := shutil.which(c):
   pr = subprocess.run([exe, "-B", "-c", sn], input=inp, capture_output=True, text=True)
   if pr.returncode == 0:
    return pr.stdout.strip()
   if pr.returncode != 3:
    raise HelperError(pr.stderr.strip() or err)
 raise HelperError("toml_parser_unavailable")
def _merge_codex(pr, orig, blk, *, upg, ro):
 hp, rg = _load_codex_reg(pr)
 pv = hashlib.sha256(orig[slice(*rg._span(orig))]).hexdigest() if (upg and b"requirement-workflow:codex-registry:" in orig) else None
 if rg.tomllib is not None:
  try:
   return rg.merge(orig, blk, restore_only=ro, previous_sha256=pv)
  except rg.RegistryError as exc:
   raise HelperError(str(exc)) from exc
 b64 = lambda x: base64.b64encode(x).decode()
 return base64.b64decode(_toml_sub(hp, "print(b.b64encode(m.merge(b.b64decode(p['o']),b.b64decode(p['b']),restore_only=p['r'],previous_sha256=p['p'])).decode())\n", {"o": b64(orig), "b": b64(blk), "r": ro, "p": pv}, "codex_registry_merge_failed"))

def _strip_doc_header(markdown):
 t = re.sub(r"\A---\r?\n.*?\r?\n---\r?\n*", "", markdown, count=1, flags=re.S)
 return re.sub(r"\A(?:\r?\n)*#[ \t]+[^\r\n]*(?:\r?\n)*", "", t, count=1).strip()
def _rewrite_pkg_links(markdown, rel_dir, cache_rel):
 bd, cb = rel_dir.strip("/"), cache_rel.rstrip("/")
 def repl(m):
  t = m.group(3)
  if not t or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", t) or t[0] == "#" or "{" in t or "<" in t:
   return m.group(0)
  fp, sep, frag = t.partition("#")
  _req(not fp.startswith("/") and "\\" not in fp, f"link_escapes_package_root:{t}")
  np = posixpath.normpath(posixpath.join(bd, fp) if bd and bd != "." else fp)
  _req(np not in ("", ".", "..") and not np.startswith("../"), f"link_escapes_package_root:{t}")
  return f"]({cb}/{np}{sep}{frag})"
 return _LINK_RE.sub(repl, markdown)
def _render(tpl, vals):
 rem = _TPL_RE.sub("", tpl)
 _req("{{" not in rem and "}}" not in rem, "unresolved_template_parameter")
 def repl(m):
  _req(m.group(1) in vals, f"unresolved_template_parameter:{m.group(1)}")
  return vals[m.group(1)]
 return _TPL_RE.sub(repl, tpl)

def _build_roles(pkg_root, hosts, sha256):
 _req(isinstance(sha256, str) and bool(HEX64.fullmatch(sha256)), "invalid_package_sha256")
 cdir, td = f"{CREL}/{sha256}", pkg_root / TPL_REL
 btpl = (td / "role-body.md").read_text("utf-8")
 specs = {"codex": (".codex/agents", "_", "toml", "native-codex.toml"), "claude-code": (".claude/agents", "-", "md", "native-claude-code.md"), "opencode": (".opencode/agents", "-", "md", "native-opencode.md")}
 secs = {lg: (rl, dc, _rewrite_pkg_links(_strip_doc_header((pkg_root / f"agents/{rl}.md").read_text("utf-8")), "agents", cdir), _rewrite_pkg_links(_strip_doc_header((pkg_root / f"skills/{sk}/SKILL.md").read_text("utf-8")), f"skills/{sk}", cdir)) for lg, (rl, sk, dc) in ROLES.items()}
 out, chks = {}, []
 for rh in hosts:
  h = HOST_ALIASES.get(rh, rh)
  if h == "agents-md":
   continue
  _req(h in specs, "unsupported_or_empty_hosts")
  rdir, sep, ext, tn = specs[h]
  nt = (td / tn).read_text("utf-8")
  for lg, (rl, dc, rb, sb) in secs.items():
   nm = f"requirement{sep}{lg}"
   vals = {"native_name": nm, "role": rl, "description": dc, "cache_dir": cdir, "role_content": rb, "skill_content": sb}
   bd = _render(btpl, vals)
   vals.update(role_body=bd, role_body_toml=_CTRL_RE.sub(lambda m: _CMAP.get(m.group(0), f"\\u{ord(m.group(0)):04x}"), bd.replace("\\", "\\\\").replace('"""', r'\"\"\"')))
   raw = _render(nt, vals).encode()
   out[f"{rdir}/{nm}.{ext}"] = raw
   if h == "codex":
    chks.append((raw, nm, dc, bd + "\n"))
 if chks:
  hp, rg = _load_codex_reg(pkg_root)
  if rg.tomllib is not None:
   for raw, nm, dc, exp in chks:
    try:
     p = rg._parse(raw)
    except rg.RegistryError as exc:
     raise HelperError(str(exc)) from exc
    _req(p.get("name") == nm and p.get("description") == dc and p.get("developer_instructions") == exp, f"codex_role_toml_roundtrip_mismatch:{nm}")
  else:
   _toml_sub(hp, "for r,n,d,i in p['c']:\n x=m._parse(b.b64decode(r))\n if x.get('name')!=n or x.get('description')!=d or x.get('developer_instructions')!=i:sys.exit(4)\n", {"c": [[base64.b64encode(r).decode(), n, d, i] for r, n, d, i in chks]}, "codex_role_toml_roundtrip_mismatch")
 return out

def _populate_cache(staged, target_root, expected_sha, *, prune_others=False):
 target_root = target_root.resolve()
 par = target_root / CREL
 cdir = par / expected_sha
 def _ok():
  _no_sym_under(target_root, cdir)
  _req(cdir.is_dir() and compute_digest(cdir)["sha256"] == expected_sha, "framework_integrity_mismatch")
  return False
 _no_sym_under(target_root, cdir)
 if cdir.exists():
  cr = _ok()
 else:
  par.mkdir(parents=True, exist_ok=True)
  tmp = par / f".tmp-{os.getpid()}-{id(staged)}-{expected_sha[:12]}"
  shutil.rmtree(tmp, ignore_errors=True)
  shutil.copytree(staged, tmp)
  if compute_digest(tmp)["sha256"] != expected_sha:
   shutil.rmtree(tmp, ignore_errors=True)
   raise HelperError("staged_cache_digest_mismatch")
  try:
   tmp.rename(cdir)
   cr = True
  except OSError:
   shutil.rmtree(tmp, ignore_errors=True)
   cr = _ok()
 if prune_others and par.is_dir():
  keep = {expected_sha} | _referenced_worktree_shas(target_root)
  for e in list(par.iterdir()):
   if e.name not in keep and HEX64.fullmatch(e.name):
    _no_sym_under(target_root, e)
    e.is_dir() and shutil.rmtree(e)
 return cr

def _jcs(o):
 return json.dumps(o, ensure_ascii=False, separators=(",", ":"))
def _jout(o):
 print(_jcs(o))

def cmd_digest(a):
 _req(a.expected_sha256 is None or bool(HEX64.fullmatch(a.expected_sha256)), "expected_sha256 must be 64 lowercase hex characters")
 if a.package_root is not None:
  pr = _no_sym_root(a.package_root)
  res = compute_digest(pr)
  _read_fw(pr)
 else:
  src = _no_sym_root(a.source_root)
  with tempfile.TemporaryDirectory() as tmp:
   st = Path(tmp).resolve() / "pkg"
   inf = stage_clean_package(src, st, include_working_tree=a.include_working_tree)
   fw = _read_fw(st)
   res = {"version": str(fw["version"]), "protocol_version": PROTOCOL_VERSION, "file_count": inf["file_count"], "total_bytes": sum(p.stat().st_size for p in st.rglob("*") if p.is_file()), "sha256": inf["sha256"]}
 if a.expected_sha256 is not None:
  res["matches_expected"] = res["sha256"] == a.expected_sha256
  _jout(res)
  return 0 if res["matches_expected"] else 1
 _jout(res)
 return 0

def _strip_jsonc(text):
 out, i, n, in_str, esc = [], 0, len(text), False, False
 while i < n:
  ch = text[i]
  if in_str:
   out.append(ch)
   if esc:
    esc = False
   elif ch == "\\":
    esc = True
   elif ch == '"':
    in_str = False
   i += 1
  elif ch == '"':
   in_str = True
   out.append(ch)
   i += 1
  elif ch == "/" and i + 1 < n and text[i + 1] == "/":
   i += 2
   while i < n and text[i] not in "\r\n":
    i += 1
  elif ch == "/" and i + 1 < n and text[i + 1] == "*":
   end = text.find("*/", i + 2)
   _req(end != -1, "opencode_config_invalid:unclosed_block_comment")
   i = end + 2
  else:
   out.append(ch)
   i += 1
 s = "".join(out)
 res, i, n, in_str, esc = [], 0, len(s), False, False
 while i < n:
  ch = s[i]
  if in_str:
   res.append(ch)
   if esc:
    esc = False
   elif ch == "\\":
    esc = True
   elif ch == '"':
    in_str = False
   i += 1
  elif ch == '"':
   in_str = True
   res.append(ch)
   i += 1
  elif ch == ",":
   j = i + 1
   while j < n and s[j] in " \t\r\n":
    j += 1
   if j < n and s[j] in "}]":
    i += 1
   else:
    res.append(ch)
    i += 1
  else:
   res.append(ch)
   i += 1
 return "".join(res)

def _check_opencode_config(dst):
 managed = {f"requirement-{lg}" for lg in ROLES}
 for name in ("opencode.json", "opencode.jsonc"):
  fp = dst / name
  if not (fp.exists() or os.path.lexists(fp)):
   continue
  _no_sym_under(dst, fp)
  _req(fp.is_file(), f"opencode_config_invalid:{name}")
  try:
   data = json.loads(_strip_jsonc(fp.read_text("utf-8")))
  except (UnicodeDecodeError, json.JSONDecodeError) as exc:
   raise HelperError(f"opencode_config_invalid:{name}:{exc}") from exc
  _req(isinstance(data, dict), f"opencode_config_invalid:{name}")
  for key in ("agent", "agents"):
   blk = data.get(key)
   if blk is None:
    continue
   _req(isinstance(blk, dict), f"opencode_config_invalid:{name}:{key}")
   for nm, cfg in blk.items():
    if nm in managed:
     if isinstance(cfg, dict) and (cfg.get("disable") is True or cfg.get("enabled") is False):
      raise HelperError(f"opencode_role_disabled:{name}:{nm}")
     raise HelperError(f"opencode_role_conflict:{name}:{nm}")

def _sync_host_files(st, dst, hosts, sha, *, upg, ro):
 td, pl = st / TPL_REL, {}
 if "opencode" in hosts:
  _check_opencode_config(dst)
 for rel, tn, tok, bl, el in BLOCKS:
  if rel == "CLAUDE.md" and "claude-code" not in hosts:
   continue
  fp = dst / rel
  if ro and not fp.is_file():
   _req(rel != "AGENTS.md", "restore_failed:missing_agents_md")
   continue
  if fp.exists() or os.path.lexists(fp):
   _no_sym_under(dst, fp)
  orig = fp.read_bytes() if fp.exists() else b""
  m = _merge_block(orig, (td / tn).read_bytes(), tok, bl, el, upg=upg, ro=ro)
  if m != orig:
   pl[rel] = m
 if "codex" in hosts:
  cxp = dst / ".codex/config.toml"
  if ro:
   _req(cxp.is_file(), "restore_failed:missing_codex_config")
  if cxp.exists() or os.path.lexists(cxp):
   _no_sym_under(dst, cxp)
  ocx = cxp.read_bytes() if cxp.exists() else b""
  mcx = _merge_codex(st, ocx, (td / "codex-registry.toml").read_bytes(), upg=upg, ro=ro)
  if mcx != ocx:
   pl[".codex/config.toml"] = mcx
 for rel, ct in _build_roles(st, hosts, sha).items():
  fp = dst / rel
  if ro:
   _no_sym_under(dst, fp)
   _req(fp.is_file() and fp.read_bytes() == ct, f"adapter_modified:{rel}")
  elif fp.exists() or os.path.lexists(fp):
   _no_sym_under(dst, fp)
   if fp.read_bytes() != ct:
    _req(upg, f"role_file_modified_without_upgrade:{rel}")
    pl[rel] = ct
  else:
   _no_sym_under(dst, fp.parent)
   pl[rel] = ct
 return pl

def _res_base(sha, inf):
 return {"package_sha256": sha, "file_count": inf["file_count"], "cache_dir": f"{CREL}/{sha}"}

def cmd_install(a):
 src, dst = _no_sym_root(a.source_root), _no_sym_root(a.target_root)
 _req(dst.is_dir(), "target_root_not_directory")
 hosts, sk, loc, sr = normalize_hosts(a.hosts), a.source_kind, a.source_location, a.source_revision
 if sk == "self":
  _req(src == dst and loc == ".", "invalid_source_metadata:self_requires_same_root_and_dot_location")
  _req(sr in (None, "self"), "invalid_source_metadata:self_revision_must_be_self")
  rev, inc = "self", True
 elif sk == "git":
  _req(not _bad_loc(loc), "invalid_source_metadata")
  _req(bool(sr) and bool(HEX40.fullmatch(sr)), "git_source_requires_40_hex_revision")
  rev, inc = sr, a.include_working_tree
 elif sk == "manual":
  _req(not _bad_loc(loc), "invalid_source_metadata")
  _req(not sr, "manual_source_forbids_revision")
  rev, inc = None, a.include_working_tree
 else:
  raise HelperError("invalid_source_metadata")
 with tempfile.TemporaryDirectory() as tmp:
  st = Path(tmp).resolve() / "pkg"
  inf = stage_clean_package(src, st, include_working_tree=inc)
  sha, fw, pl = inf["sha256"], _read_fw(st), {}
  lp, lb = dst / LOCK, _fmt_lock(fw, sha, sk, loc, rev)
  if lp.exists() or os.path.lexists(lp):
   _no_sym_under(dst, lp)
   ex = (parse_simple_yaml(lp.read_text("utf-8")).get("package") or {}).get("sha256")
   _req(ex == sha or a.upgrade, "lock_mismatch_use_upgrade")
   if lp.read_bytes() != lb:
    _req(a.upgrade or ex != sha, "lock_metadata_modified")
    pl[LOCK] = lb
  else:
   pl[LOCK] = lb
  wfp = dst / "workflow.yaml"
  _no_sym_under(dst, wfp) if (wfp.exists() or os.path.lexists(wfp)) else pl.setdefault("workflow.yaml", DEF_WF)
  pl.update(_sync_host_files(st, dst, hosts, sha, upg=a.upgrade, ro=False))
  _populate_cache(st, dst, sha, prune_others=a.upgrade)
  _mirror_global_cache(st, sha)
  for rel, ct in sorted(pl.items()):
   fp = dst / rel
   fp.parent.mkdir(parents=True, exist_ok=True)
   fp.write_bytes(ct)
  _jout({**_res_base(sha, inf), "installed_hosts": hosts, "updated_files": sorted(pl)})
  return 0

def cmd_restore(a):
 dst = _no_sym_root(a.target_root)
 src = _no_sym_root(a.source_root) if a.source_root is not None else None
 lp = dst / LOCK
 _req(lp.is_file(), "restore_failed:missing_workflow_lock")
 _no_sym_under(dst, lp)
 lk = parse_simple_yaml(lp.read_text("utf-8"))
 _req(lk.get("schema_version") == 1, "restore_blocked:invalid_lock_schema")
 pkg, sm = lk.get("package") or {}, lk.get("source") or {}
 sha, kd, loc, rev, lpv = pkg.get("sha256"), sm.get("kind"), sm.get("location"), sm.get("revision"), pkg.get("protocol_version")
 _req(type(lpv) is int and lpv == PROTOCOL_VERSION, "invalid_protocol_version")
 if kd == "git":
  _req(not _bad_loc(loc) and isinstance(rev, str) and bool(HEX40.fullmatch(rev)), "restore_blocked:requires_canonical_git_or_self_lock")
  inc = a.include_working_tree
 elif kd == "self":
  _req((src is None or src == dst) and loc == "." and rev == "self", "restore_blocked:invalid_self_lock")
  inc = True
 else:
  raise HelperError("restore_blocked:requires_canonical_git_or_self_lock")
 _req(isinstance(sha, str) and bool(HEX64.fullmatch(sha)), "restore_failed:invalid_lock_sha256")
 with tempfile.TemporaryDirectory() as tmp:
  tmp_root = Path(tmp).resolve()
  st = tmp_root / "pkg"
  inf, cache_source = None, None
  cands = [("local", dst / CREL / sha)]
  if mr := _find_worktree_main_root(dst):
   cands.append(("worktree_main", mr / CREL / sha))
  gr = _global_cache_root()
  if os.path.lexists(gr) and not stat.S_ISLNK(gr.lstat().st_mode) and gr.is_dir():
   cands.append(("global", gr.resolve() / sha))
  for label, cdir in cands:
   if _verify_cached_dir(cdir, sha) is not None:
    inf = _copy_verified_cache(cdir, st, sha)
    cache_source = label
    break
  if inf is None:
   cache_source = "source"
   if kd == "self":
    inf = stage_clean_package(src if src is not None else dst, st, include_working_tree=True)
   elif src is not None:
    inf = stage_clean_package(src, st, include_working_tree=inc)
   else:
    git_src = tmp_root / "git_src"
    _clone_git_source(loc, rev, git_src)
    inf = stage_clean_package(git_src, st, include_working_tree=False)
  fw = _read_fw(st)
  _req(inf["sha256"] == sha, "framework_integrity_mismatch:source_differs_from_lock")
  _req(lp.read_bytes().replace(b"\r\n", b"\n") == _fmt_lock(fw, sha, kd, loc, rev), "restore_failed:lock_metadata_modified")
  det = (["codex"] if ((dst / ".codex/config.toml").is_file() or (dst / ".codex/agents").is_dir()) else []) + [h for h, d in (("claude-code", ".claude/agents"), ("opencode", ".opencode/agents")) if (dst / d).is_dir()]
  _sync_host_files(st, dst, det, sha, upg=False, ro=True)
  restored = _populate_cache(st, dst, sha)
  _mirror_global_cache(st, sha)
  _jout({**_res_base(sha, inf), "restored": restored, "cache_source": cache_source})
  return 0

def main():
 p = argparse.ArgumentParser()
 sub = p.add_subparsers(dest="command", required=True)
 d = sub.add_parser("digest")
 dg = d.add_mutually_exclusive_group(required=True)
 dg.add_argument("--package-root", type=Path)
 dg.add_argument("--source-root", type=Path)
 d.add_argument("--include-working-tree", action="store_true")
 d.add_argument("--expected-sha256")
 i, r = sub.add_parser("install"), sub.add_parser("restore")
 i.add_argument("--source-root", required=True, type=Path)
 i.add_argument("--target-root", required=True, type=Path)
 i.add_argument("--include-working-tree", action="store_true")
 r.add_argument("--source-root", default=None, type=Path)
 r.add_argument("--target-root", default=Path("."), type=Path)
 r.add_argument("--include-working-tree", action="store_true")
 for fl in ("--hosts", "--source-kind", "--source-location"):
  i.add_argument(fl, required=True)
 i.add_argument("--source-revision")
 i.add_argument("--upgrade", action="store_true")
 try:
  a = p.parse_args()
  return {"digest": cmd_digest, "install": cmd_install, "restore": cmd_restore}[a.command](a)
 except (OSError, ValueError, subprocess.CalledProcessError) as exc:
  print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
  return 2

if __name__ == "__main__":
 sys.exit(main())
