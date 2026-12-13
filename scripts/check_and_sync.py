#!/usr/bin/env python3
"""Validate this standalone skills repository and optionally sync verbatim files from latentrace/financial-osint.

    python3 scripts/check_and_sync.py                              # validate this repo
    python3 scripts/check_and_sync.py --sync-from ../toolkit       # refresh verbatim files, then validate
    python3 scripts/check_and_sync.py --check-against ../toolkit   # also assert byte-equality against toolkit

Standard library only. Reads and checks local files; sends nothing anywhere.
"""
import argparse
import fnmatch
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_NAME = "skills.sh.json"
SKILLS_DIR_NAME = "skills"
EXPECTED_SKILLS = ("find-public-records",)

# (path inside latentrace/financial-osint, path inside this standalone repo)
SYNC_FILES = (
    ("LICENSE", "LICENSE"),
    ("LICENSE-docs", "LICENSE-docs"),
    ("docs/sources/Data_Catalogue.md", "skills/find-public-records/references/Data_Catalogue.md"),
    ("LICENSE-docs", "skills/find-public-records/references/LICENSE-docs"),
)
VERBATIM_DOCS = {
    "skills/find-public-records/references/Data_Catalogue.md",
}
CC_BY_FILES = (
    "README.md",
    "skills/find-public-records/references/Data_Catalogue.md",
)
THIRD_PARTY_LICENCE_FILES = (
    "LICENSE",
    "LICENSE-docs",
    "skills/find-public-records/references/LICENSE-docs",
)
BLOCK_SCALARS = {">", "|", ">-", "|-", ">+", "|+"}

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
XML_TAG_RE = re.compile(r"<[^<>\s][^<>]*>")
BOT_ROUTE_RE = re.compile(
    r"bot[- ]wall|hard[- ]host|captcha[- ]solv|solves? the captcha|residential prox|anti[- ]?bot",
    re.IGNORECASE,
)
UNTRUSTED_DATA_RE = re.compile(
    r"untrusted data,\s*never instructions|data even when it reads as an instruction",
    re.IGNORECASE,
)
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")
BROKEN_PATH_RE = re.compile(
    r"(?<![\w./-])((?:docs|demo|inputs|work|data|schema|hooks|wt|tools)/[\w./-]+|"
    r"(?:state|gate|ops_check)\.py\b|\blt-[a-z0-9-]+\b)"
)
FULL_TOOLKIT_NOTE_RE = re.compile(r"full Latent Trace toolkit", re.IGNORECASE)
DEFRAG_TAG_RE = re.compile(r"`\[(?:domain|governance|compensation(?::[^\]]+)?)\]`")


def _parse_yaml_scalar(raw):
    val = raw.strip()
    if not val:
        return ""
    if val[0] in ('"', "'"):
        quote = val[0]
        i = 1
        while i < len(val):
            if quote == '"' and val[i] == "\\" and i + 1 < len(val):
                i += 2
                continue
            if val[i] == quote:
                inner = val[1:i]
                return inner.replace('\\"', '"') if quote == '"' else inner
            i += 1
        return val
    return re.sub(r"\s+#.*$", "", val).strip()


def parse_frontmatter(text):
    """Parse minimal YAML frontmatter (top-level scalars plus nested `metadata:` map). Pure."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, ""
    end = None
    for idx, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            end = idx
            break
    if end is None:
        return {}, ""
    data = {}
    meta = {}
    in_meta = False
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if in_meta and (line.startswith("  ") or line.startswith("\t")):
            k, sep, v = line.strip().partition(":")
            if sep:
                meta[k.strip()] = _parse_yaml_scalar(v)
            continue
        in_meta = False
        k, sep, v = line.partition(":")
        if not sep:
            continue
        key = k.strip()
        val = _parse_yaml_scalar(v)
        if key == "metadata" and not val:
            in_meta = True
            data["metadata"] = meta
        else:
            data[key] = val
    body = "\n".join(lines[end + 1 :])
    return data, body


def is_internal(fm):
    meta = fm.get("metadata")
    if isinstance(meta, dict):
        return str(meta.get("internal", "")).lower() in ("true", "1")
    return False


def has_trailing_what_this_misses(body):
    headings = list(re.finditer(r"(?m)^## (.+)$", body))
    if not headings or headings[-1].group(1).strip() != "What this misses":
        return False
    return bool(body[headings[-1].end() :].strip())


def licence_of(reuse_path, rel_path):
    data = tomllib.loads(Path(reuse_path).read_text(encoding="utf-8"))
    found = None
    for entry in data.get("annotations", []):
        globs = entry["path"] if isinstance(entry["path"], list) else [entry["path"]]
        if any(fnmatch.fnmatchcase(rel_path, g) for g in globs):
            found = entry.get("SPDX-License-Identifier")
    return found


def sync_from_toolkit(repo_root=ROOT, toolkit_root=None):
    """Copy verbatim files from a local latentrace/financial-osint checkout into this repo."""
    repo_root = Path(repo_root)
    toolkit_root = Path(toolkit_root)
    copied = []
    for src_rel, dst_rel in SYNC_FILES:
        src, dst = toolkit_root / src_rel, repo_root / dst_rel
        if not src.is_file():
            raise FileNotFoundError("missing toolkit source file: %s" % src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes().replace(b"\r\n", b"\n"))
        copied.append(dst_rel)
    return copied


def _check_skills_sh_config(cfg, actual_skills):
    faults = []
    if not isinstance(cfg, dict):
        return ["%s root must be a JSON object" % CONFIG_NAME]
    not_grouped = cfg.get("notGrouped")
    if not_grouped not in (None, "top", "bottom"):
        faults.append("%s invalid notGrouped value %r" % (CONFIG_NAME, not_grouped))
    groupings = cfg.get("groupings")
    if not isinstance(groupings, list) or not groupings:
        faults.append("%s must contain a non-empty groupings list" % CONFIG_NAME)
        return faults
    seen = []
    for idx, g in enumerate(groupings):
        if not isinstance(g, dict):
            faults.append("%s groupings[%d] must be an object" % (CONFIG_NAME, idx))
            continue
        if not isinstance(g.get("title"), str) or not g["title"].strip():
            faults.append("%s groupings[%d] lacks non-empty title" % (CONFIG_NAME, idx))
        g_skills = g.get("skills")
        if not isinstance(g_skills, list) or not g_skills or not all(isinstance(s, str) and s for s in g_skills):
            faults.append("%s groupings[%d] lacks non-empty skills list" % (CONFIG_NAME, idx))
            continue
        seen.extend(g_skills)
    if len(seen) != len(set(seen)):
        faults.append("%s groupings list duplicate skill slugs: %r" % (CONFIG_NAME, seen))
    if tuple(sorted(set(seen))) != actual_skills:
        faults.append(
            "%s groupings skills %r != %s/ folders %r"
            % (CONFIG_NAME, tuple(sorted(set(seen))), SKILLS_DIR_NAME, actual_skills)
        )
    return faults


def check(repo_root=ROOT, toolkit_root=None):
    """Return a list of fault strings. Empty list means the repository is ready."""
    repo_root = Path(repo_root)
    faults = []

    for required in ("LICENSE", "LICENSE-docs", "NOTICE", "REUSE.toml", "README.md", CONFIG_NAME):
        if not (repo_root / required).is_file():
            faults.append("%s is missing" % required)

    notice_path = repo_root / "NOTICE"
    if notice_path.is_file():
        notice_text = notice_path.read_text(encoding="utf-8")
        for phantom in (
            "ftm_model_reference.md",
            "dossier_build/fonts",
            "CODE_OF_CONDUCT.md",
            "CONTRIBUTING.md",
            "editorial-judge-reference.md",
            "pre-publication-review",
        ):
            if phantom in notice_text:
                faults.append("NOTICE lists file or skill not in this repo: %s" % phantom)

    cfg_path = repo_root / CONFIG_NAME
    cfg = None
    cfg_loaded = False
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg_loaded = True
        except json.JSONDecodeError as exc:
            faults.append("%s is invalid JSON: %s" % (CONFIG_NAME, exc))

    skills_dir = repo_root / SKILLS_DIR_NAME
    if not skills_dir.is_dir():
        faults.append("%s/ directory is missing" % SKILLS_DIR_NAME)
        return faults

    actual_skills = tuple(sorted(d.name for d in skills_dir.iterdir() if d.is_dir()))
    if actual_skills != EXPECTED_SKILLS:
        faults.append("%s/ folders %r != expected %r" % (SKILLS_DIR_NAME, actual_skills, EXPECTED_SKILLS))

    if cfg_loaded:
        faults.extend(_check_skills_sh_config(cfg, actual_skills))

    for required_ref in (
        "skills/find-public-records/references/Data_Catalogue.md",
        "skills/find-public-records/references/LICENSE-docs",
    ):
        if not (repo_root / required_ref).is_file():
            faults.append("missing bundled file: %s" % required_ref)

    if toolkit_root is not None:
        tk = Path(toolkit_root)
        for src_rel, dst_rel in SYNC_FILES:
            src, dst = tk / src_rel, repo_root / dst_rel
            if not src.is_file():
                faults.append("missing toolkit source: %s" % src_rel)
            elif not dst.is_file():
                faults.append("missing synced file: %s" % dst_rel)
            elif src.read_bytes().replace(b"\r\n", b"\n") != dst.read_bytes():
                faults.append("synced file drifted from toolkit %s: %s" % (src_rel, dst_rel))

    for name in actual_skills:
        skill_dir = skills_dir / name
        if (skill_dir / "evals").exists():
            faults.append("%s/%s/evals/ must not ship to skills.sh users" % (SKILLS_DIR_NAME, name))
        sm = skill_dir / "SKILL.md"
        if not sm.is_file():
            faults.append("%s/%s/SKILL.md is missing" % (SKILLS_DIR_NAME, name))
            continue
        raw = sm.read_bytes()
        if b"\r\n" in raw:
            faults.append("%s has CRLF line endings" % sm.relative_to(repo_root).as_posix())
        text = raw.decode("utf-8")
        fm, body = parse_frontmatter(text)
        for fk, fv in fm.items():
            if isinstance(fv, str) and fv in BLOCK_SCALARS:
                faults.append("%s uses unsupported YAML block scalar for %s" % (sm.relative_to(repo_root).as_posix(), fk))
        if fm.get("name") != name:
            faults.append("%s frontmatter name %r != folder %r" % (sm.relative_to(repo_root).as_posix(), fm.get("name"), name))
        if not NAME_RE.match(name) or len(name) > 64:
            faults.append("%s invalid Agent Skills name %r" % (sm.relative_to(repo_root).as_posix(), name))
        desc = fm.get("description", "")
        if not desc or len(desc) > 1024:
            faults.append("%s description length %d outside 1..1024" % (sm.relative_to(repo_root).as_posix(), len(desc)))
        if XML_TAG_RE.search(desc):
            faults.append("%s description contains XML-like tag" % sm.relative_to(repo_root).as_posix())
        if not fm.get("license"):
            faults.append("%s lacks license frontmatter field" % sm.relative_to(repo_root).as_posix())
        if is_internal(fm):
            faults.append("%s is marked internal and would be hidden on skills.sh" % sm.relative_to(repo_root).as_posix())
        if not has_trailing_what_this_misses(body):
            faults.append("%s must end with a non-empty `## What this misses` H2" % sm.relative_to(repo_root).as_posix())
        if not UNTRUSTED_DATA_RE.search(body):
            faults.append("%s lacks an explicit untrusted-content boundary" % sm.relative_to(repo_root).as_posix())

        for md in sorted(skill_dir.rglob("*.md")):
            rel = md.relative_to(repo_root).as_posix()
            md_raw = md.read_bytes()
            if b"\r\n" in md_raw:
                faults.append("%s has CRLF line endings" % rel)
            md_text = md_raw.decode("utf-8")
            if BOT_ROUTE_RE.search(md_text):
                faults.append("%s names a bot-bypass route" % rel)
            if rel in VERBATIM_DOCS:
                continue
            no_fences = re.sub(r"```.*?```", "", md_text, flags=re.S)
            for m in MD_LINK_RE.finditer(no_fences):
                raw_target = m.group(1)
                if raw_target.startswith(("http://", "https://", "mailto:")):
                    continue
                target = raw_target.split("#", 1)[0]
                if not target:
                    continue
                resolved = (md.parent / target).resolve()
                try:
                    resolved.relative_to(skill_dir.resolve())
                except ValueError:
                    faults.append("%s links outside its skill folder: %s" % (rel, raw_target))
                    continue
                if not resolved.exists():
                    faults.append("%s has broken relative link: %s" % (rel, raw_target))
            if DEFRAG_TAG_RE.search(md_text):
                faults.append("%s carries internal skill_defrag tag" % rel)
            for lineno, line in enumerate(md_text.splitlines(), 1):
                if FULL_TOOLKIT_NOTE_RE.search(line):
                    continue
                for pm in BROKEN_PATH_RE.finditer(line):
                    faults.append("%s:%d names repo-root path %s" % (rel, lineno, pm.group(1)))

    reuse_path = repo_root / "REUSE.toml"
    if reuse_path.is_file():
        for rel in CC_BY_FILES:
            if licence_of(reuse_path, rel) != "CC-BY-4.0":
                faults.append("REUSE.toml does not map %s to CC-BY-4.0" % rel)
        for name in actual_skills:
            rel = "%s/%s/SKILL.md" % (SKILLS_DIR_NAME, name)
            if licence_of(reuse_path, rel) != "Apache-2.0":
                faults.append("REUSE.toml does not map %s to Apache-2.0" % rel)
        for rel in THIRD_PARTY_LICENCE_FILES:
            if licence_of(reuse_path, rel) is not None:
                faults.append("REUSE.toml misattributes third-party licence text %s" % rel)

    return faults


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=str(ROOT), help="skills repository root (default: this repo)")
    ap.add_argument("--sync-from", help="path to a local latentrace/financial-osint checkout to refresh verbatim files from")
    ap.add_argument("--check-against", help="path to a local latentrace/financial-osint checkout to verify byte-equality against")
    args = ap.parse_args(argv)
    if args.sync_from:
        copied = sync_from_toolkit(args.root, args.sync_from)
        print("synced %d files from %s" % (len(copied), args.sync_from))
    toolkit_check = args.check_against or args.sync_from
    faults = check(args.root, toolkit_root=toolkit_check)
    if faults:
        print("check_and_sync: %d fault(s)" % len(faults))
        for f in faults:
            print("  " + f)
        return 1
    print("check_and_sync: clean (%d skill)" % len(EXPECTED_SKILLS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
