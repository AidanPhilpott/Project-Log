"""Project Log kit upgrade helper. Standard library only; run with `python3 -I`.

  plan  <project> <kit> [--json]         what an upgrade would do (read-only)
  diff  <project> <kit> <kit-path>       project file vs the kit's version (read-only)
  apply <project> <kit> --backup <dir> [--with-gitignore]   do the safe actions from `plan`
  build <kit> [--history <old-kit-dir> ...]   maintainers: refresh .claude/kit.json
  check <kit>                            maintainers: fail if kit.json is out of date

<kit> is a checkout of the latest kit (the template repo). `apply` only does what
needs no judgement: adds missing kit files, replaces kit files that are unmodified
copies of an earlier release, renames old pos-* paths, removes obsolete unmodified
files, appends missing .gitignore lines (only with --with-gitignore, once the user
has agreed to them), and writes .claude/kit.json. It never
touches CLAUDE.md, customized files or project content: those are left for Claude
and the user. Every file it changes or removes is copied to --backup first.
"""
import sys, json, hashlib, shutil, re, difflib, pathlib, datetime

MANIFEST = ".claude/kit.json"

# Never copied into a project: kit-only docs and markers, and the kit guide README.
KIT_ONLY = ("_kit/", ".git/", ".log-setup-pending", "README.md", ".github/workflows/kit-release.yml")
# Files the kit owns outright: replaced on upgrade unless the project edited them.
KIT_OWNED = (".claude/", "_templates/", "_raw/README.md", ".github/workflows/log-check.yml", ".github/workflows/log-cleanup.yml")
# Merged by Claude with the user, never replaced by the helper.
MERGED = ("CLAUDE.md", ".gitignore")
# Everything else is a seed: a starting file the project fills in (context/, meeting log,
# checklists, module READMEs). Replaced only if it's still an untouched copy.
SKIP_PARTS = {".DS_Store", "__pycache__"}

# Older kits used other paths. Old prefix -> new prefix (first match wins).
RENAMES = [
    (".claude/skills/pos-migrate/helpers/pos_migrate_v3.py", ".claude/skills/log-migrate/helpers/log_migrate_v3.py"),
    (".claude/skills/pos-setup/", ".claude/skills/log-setup/"),
    (".claude/skills/pos-intake/", ".claude/skills/log-intake/"),
    (".claude/skills/pos-weekly-summary/", ".claude/skills/log-weekly-summary/"),
    (".claude/skills/pos-health-check/", ".claude/skills/log-health-check/"),
    (".claude/skills/pos-migrate/", ".claude/skills/log-migrate/"),
]
MARKER_RENAMES = {".pos-setup-pending": ".log-setup-pending", ".pos-setup-skipped": ".log-setup-skipped"}
OLD_NAME = re.compile(r"\bpos-(setup|intake|weekly-summary|health-check|migrate)\b|<owner>/pos-|\bProject Operating System\b")


def rel_files(root):
    root = pathlib.Path(root)
    out = []
    for p in root.rglob("*"):
        if not p.is_file() or p.is_symlink():
            continue
        r = p.relative_to(root).as_posix()
        if SKIP_PARTS & set(r.split("/")) or r.startswith((".git/", "_raw/")) and r != "_raw/README.md":
            continue
        out.append(r)
    return sorted(out)


def digest(path):
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()[:16]


def renamed(path):
    for old, new in RENAMES:
        if path == old or (old.endswith("/") and path.startswith(old)):
            return new + path[len(old):] if old.endswith("/") else new
    return None


def category(path):
    if path.startswith(KIT_ONLY) or path in KIT_ONLY:
        return "kit-only"
    if path in MERGED:
        return "merged"
    if path.startswith(KIT_OWNED) or path in KIT_OWNED:
        return "kit"
    return "seed"


def load_manifest(root):
    p = pathlib.Path(root) / MANIFEST
    return json.loads(p.read_text()) if p.exists() else None


def kit_format(claude_md):
    m = re.search(r"`Kit:\s*(v\d+)`", claude_md)
    return m.group(1) if m else None


def detect(project):
    """Kit release and file format of a project, from its manifest or its shape."""
    P = pathlib.Path(project)
    man = load_manifest(P)
    claude = (P / "CLAUDE.md").read_text() if (P / "CLAUDE.md").exists() else ""
    fmt = kit_format(claude)
    if man:
        return man.get("version"), fmt or man.get("format")
    if (P / "_shared/skills").exists() or not (P / ".claude/skills").exists():
        return "v1 (no manifest)", fmt or "v1"
    return ("v3 (no manifest)" if fmt == "v3" else "v2 (no manifest)"), fmt or "v2"


def plan(project, kit):
    P, K = pathlib.Path(project), pathlib.Path(kit)
    man = load_manifest(K)
    if not man:
        sys.exit(f"{K} has no {MANIFEST}: is it a Project Log kit checkout?")
    files, history, modules = man["files"], man.get("history", {}), man.get("modules", {})
    stock = lambda path, h: h == files.get(path) or h in history.get(path, [])
    have = set(rel_files(P))
    version, fmt = detect(P)
    mine = (load_manifest(P) or {}).get("files")  # the project's own release, if it has a manifest

    pruned = set()
    for name, mod in modules.items():
        if not (P / mod["folder"]).exists():
            pruned.update(k for k in files if any(k == x or (x.endswith("/") and k.startswith(x)) for x in mod["paths"]))

    actions = []
    def act(kind, path, why, **kw):
        actions.append(dict(action=kind, path=path, why=why, **kw))

    # Old paths first: renames of whole skill folders and markers.
    rename_targets = set()
    for path in sorted(have):
        new = renamed(path)
        if new:
            rename_targets.add(new)
            h = digest(P / path)
            if new in pruned:
                act("leave", path, f"old name of {new}, but that module isn't used here; not renamed")
            elif not stock(new, h):
                act("conflict", path, f"old name of {new}, edited in this project: merge the edits into the new file by hand", new=new)
            elif new in have:
                act("remove", path, f"old name of {new}, which already exists; unmodified copy")
            else:
                act("rename", path, "old pos-* name, unmodified: replaced by the current kit file", new=new)
    for old, new in MARKER_RENAMES.items():
        if old in have:
            act("rename-marker", old, "old setup marker name", new=new)

    for path in sorted(files):
        cat = category(path)
        if cat == "kit-only" or path in pruned:
            continue
        want = files[path]
        if path not in have:
            if path in rename_targets:
                continue
            act("add", path, "starting file missing from this project" if cat == "seed" else "kit file missing from this project")
            continue
        h = digest(P / path)
        if h == want:
            continue  # already current
        if cat == "merged":
            act("merge", path, "mixes project settings with kit rules: Claude merges the kit's changes with the user")
        elif stock(path, h):
            act("replace", path, "unmodified copy of an earlier release")
        elif cat == "kit":
            act("conflict", path, "kit file edited in this project: show the diff and decide with the user")
        elif mine and mine.get(path) and mine[path] != want:
            act("review", path, "the kit changed this starting file since your release; yours has content, so it's left alone. Look at the diff for wording worth adopting")

    # Files from older releases that the kit no longer ships.
    for path in sorted(have):
        if path in files or renamed(path) or path in MARKER_RENAMES:
            continue
        if path in history:
            if digest(P / path) in history[path]:
                act("remove", path, "no longer part of the kit; unmodified copy")
            else:
                act("leave", path, "no longer part of the kit, but edited here; left in place")

    gi_add = []
    if (K / ".gitignore").exists():
        current = set((P / ".gitignore").read_text().splitlines()) if (P / ".gitignore").exists() else set()
        gi_add = [l for l in (K / ".gitignore").read_text().splitlines() if l.strip() and not l.startswith("#") and l not in current]
        actions = [a for a in actions if a["path"] != ".gitignore"]
        if gi_add:
            act("gitignore", ".gitignore", "lines the kit ignores that this project doesn't. Ask first: apply adds them only with --with-gitignore", lines=gi_add)

    refs = []
    replaced = {a["path"] for a in actions if a["action"] in ("replace", "rename", "remove")}
    for path in sorted(have - replaced):
        if path in files and category(path) == "kit" or path == MANIFEST:
            continue  # the kit's own files: replaced or flagged as conflicts above
        if path.startswith((".claude/skills/pos-", "_raw/", "_kit/", "_migration/")) or not path.endswith((".md", ".json", ".yml", ".yaml")):
            continue
        if path.startswith(("meetings/", "decisions/", "weekly-summaries/", "research/", "experiments/", "design/")):
            continue  # historical records keep the names they were written with
        for n, line in enumerate((P / path).read_text(errors="replace").splitlines(), 1):
            if OLD_NAME.search(line):
                refs.append(dict(path=path, line=n, text=line.strip()[:160]))

    return dict(project=str(P), version_from=version, version_to=man["version"],
                format_from=fmt, format_to=man["format"],
                needs_migrate=int((fmt or "v1")[1:]) < int(man["format"][1:]),
                seeds_compared=bool(mine),
                actions=actions, old_name_refs=refs)


def show(p):
    print(f"Kit {p['version_from']} -> {p['version_to']} · format {p['format_from']} -> {p['format_to']}")
    if p["needs_migrate"]:
        print(f"!! Format is behind: run log-migrate ({p['format_from']} -> {p['format_to']}) after the file changes.")
    order = ["add", "replace", "rename", "rename-marker", "remove", "gitignore", "merge", "conflict", "review", "leave"]
    for kind in order:
        rows = [a for a in p["actions"] if a["action"] == kind]
        if not rows:
            continue
        print(f"\n[{kind}] {len(rows)}")
        for a in rows:
            extra = f" -> {a['new']}" if a.get("new") else ""
            extra += f" (+{', '.join(a['lines'])})" if a.get("lines") else ""
            print(f"  {a['path']}{extra}  · {a['why']}")
    if p["old_name_refs"]:
        print(f"\n[old names] {len(p['old_name_refs'])} line(s) still use pos-* / Project Operating System:")
        for r in p["old_name_refs"]:
            print(f"  {r['path']}:{r['line']}: {r['text']}")
    if not p["seeds_compared"]:
        print("\n(No manifest in this project yet, so filled-in starting files weren't compared with the kit. That's normal for a first upgrade.)")
    if not p["actions"] and not p["old_name_refs"] and not p["needs_migrate"]:
        print("Up to date.")


def diff(project, kit, path):
    P, K = pathlib.Path(project), pathlib.Path(kit)
    src = P / path
    if not src.exists():
        old = next((o for o in rel_files(P) if renamed(o) == path), None)
        src = P / old if old else None
    a = src.read_text().splitlines(keepends=True) if src else []
    b = (K / path).read_text().splitlines(keepends=True)
    sys.stdout.writelines(difflib.unified_diff(a, b, f"project/{src.relative_to(P) if src else path}", f"kit/{path}"))


SAFE = {"add", "replace", "rename", "rename-marker", "remove"}


def apply(project, kit, backup, with_gitignore=False):
    P, K, B = pathlib.Path(project), pathlib.Path(kit), pathlib.Path(backup)
    if B.resolve() == P.resolve() or P.resolve() in B.resolve().parents:
        sys.exit("Put --backup outside the project folder.")
    p = plan(P, K)
    done, touched = [], set()

    def save(path):
        src = P / path
        if src.exists():
            dst = B / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    def put(path):
        dst = P / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(K / path, dst)

    for a in p["actions"]:
        kind, path = a["action"], a["path"]
        if kind not in SAFE and not (kind == "gitignore" and with_gitignore):
            continue
        if kind in ("replace", "remove", "rename", "rename-marker", "gitignore"):
            save(path)
        if kind in ("add", "replace"):
            put(path)
        elif kind == "rename":
            (P / path).unlink()
            put(a["new"])
        elif kind == "rename-marker":
            (P / path).rename(P / a["new"])
        elif kind == "remove":
            (P / path).unlink()
        elif kind == "gitignore":
            with open(P / ".gitignore", "a") as f:
                f.write("\n# Added by log-upgrade\n" + "\n".join(a["lines"]) + "\n")
        if kind in ("rename", "remove"):
            touched.add((P / path).parent)
        done.append(f"{kind}: {path}" + (f" -> {a['new']}" if a.get("new") else ""))

    # Drop folders this run emptied (old pos-* skill folders), walking up to the project root.
    for d in sorted(touched, key=lambda x: -len(x.parts)):
        while d != P and d.exists() and not any(f for f in d.iterdir() if f.name not in SKIP_PARTS):
            shutil.rmtree(d)
            d = d.parent

    save(MANIFEST)
    put(MANIFEST)
    done.append(f"wrote {MANIFEST} ({p['version_to']})")
    print("\n".join(done) or "Nothing to do.")
    print(f"\nBackup of every changed or removed file: {B}")
    left = [a for a in p["actions"] if a["action"] not in SAFE and not (a["action"] == "gitignore" and with_gitignore)]
    if left:
        print(f"Left for Claude and the user: {len(left)} ({', '.join(sorted({a['action'] for a in left}))}). Run `plan` again to see them.")


def check(kit):
    """Exit 1 if .claude/kit.json doesn't match the kit's files (run before tagging a release)."""
    K = pathlib.Path(kit)
    man = load_manifest(K) or {}
    now = {p: digest(K / p) for p in rel_files(K) if p != MANIFEST and category(p) != "kit-only"}
    stale = sorted(p for p in set(now) | set(man.get("files", {})) if now.get(p) != man.get("files", {}).get(p))
    if stale:
        print(f"{MANIFEST} is stale for {len(stale)} file(s); run `build` and commit it:")
        print("\n".join(f"  {p}" for p in stale))
        sys.exit(1)
    print(f"{MANIFEST} matches the kit ({man.get('version')}, {len(now)} files).")


def build(kit, history_dirs):
    K = pathlib.Path(kit)
    old = load_manifest(K) or {}
    man_path = K / MANIFEST
    files = {}
    for path in rel_files(K):
        if path == MANIFEST or category(path) == "kit-only":
            continue
        files[path] = digest(K / path)
    history = {k: set(v) for k, v in old.get("history", {}).items()}
    def remember(path, h):
        if files.get(path) != h:
            history.setdefault(path, set()).add(h)
    for path, h in old.get("files", {}).items():
        remember(path, h)
    for d in history_dirs:
        for path in rel_files(d):
            if category(path) == "kit-only" or path in MERGED or path in MARKER_RENAMES:
                continue
            remember(renamed(path) or path, digest(pathlib.Path(d) / path))
            if renamed(path):
                remember(path, digest(pathlib.Path(d) / path))  # so obsolete old paths are recognised too
    man = dict(old)
    man.update(files=files, history={k: sorted(v) for k, v in sorted(history.items())},
               built=datetime.date.today().isoformat())
    man_path.write_text(json.dumps(man, indent=2) + "\n")
    print(f"{MANIFEST}: version {man.get('version')} · {len(files)} files · history for {len(history)} paths")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    cmd = a[0]
    if cmd == "plan" and len(a) >= 3:
        p = plan(a[1], a[2])
        print(json.dumps(p, indent=2)) if "--json" in a else show(p)
    elif cmd == "diff" and len(a) == 4:
        diff(a[1], a[2], a[3])
    elif cmd == "apply" and "--backup" in a and len(a) >= 5:
        apply(a[1], a[2], a[a.index("--backup") + 1], "--with-gitignore" in a)
    elif cmd == "check" and len(a) == 2:
        check(a[1])
    elif cmd == "build" and len(a) >= 2:
        hist = a[a.index("--history") + 1:] if "--history" in a else []
        build(a[1], hist)
    else:
        sys.exit(__doc__)
