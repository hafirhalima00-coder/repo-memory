"""Build a Relate graph from a Python repository.

Nodes: File, Symbol, Commit, Author, Issue, Label
Relationships: IMPORTS, DEFINES, TOUCHED, AUTHORED, MENTIONS, FIXED_IN, LABELED, CO_CHANGES_WITH
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import relate

SKIP_DIRS = {
    ".git", ".hg", ".venv", "venv", "env", "node_modules", "__pycache__",
    "build", "dist", ".mypy_cache", ".pytest_cache", ".freebuff", "site-packages",
}
MAX_SYMBOLS_PER_FILE = 60


@dataclass
class ParsedFile:
    path: str
    module: str
    lines: int
    symbols: list[tuple[str, str, int]] = field(default_factory=list)
    # (imported name, level, imported symbols, resolved path or None)
    imports: list[tuple[str, int, list[str], str | None]] = field(default_factory=list)


def _module_name(rel_path: str) -> str:
    parts = rel_path[:-3].split("/")
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(p for p in parts if p) or "__root__"


def _parse(root: Path, path: Path) -> ParsedFile | None:
    rel = path.relative_to(root).as_posix()
    try:
        source = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None

    parsed = ParsedFile(path=rel, module=_module_name(rel), lines=source.count("\n") + 1)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            parsed.symbols.append((node.name, "function", node.lineno))
        elif isinstance(node, ast.ClassDef):
            parsed.symbols.append((node.name, "class", node.lineno))
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper():
                    parsed.symbols.append((target.id, "constant", node.lineno))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parsed.imports.append((alias.name, 0, [], None))
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            parsed.imports.append((base, node.level, [a.name for a in node.names], None))

    return parsed


def _resolve(name: str, level: int, pkg_parts: tuple[str, ...], modules: dict[str, str]) -> str | None:
    if level:
        keep = len(pkg_parts) - (level - 1)
        if keep < 0:
            return None
        base = list(pkg_parts[:keep])
        name = ".".join([*base, name]) if name else ".".join(base)
    if not name:
        return None
    if name in modules:
        return modules[name]
    parts = name.split(".")
    for size in range(len(parts), 0, -1):
        candidate = ".".join(parts[:size])
        if candidate in modules:
            return modules[candidate]
    return None


def scan_repo(root: Path) -> list[ParsedFile]:
    parsed: list[ParsedFile] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for filename in sorted(filenames):
            if filename.endswith(".py"):
                item = _parse(root, Path(dirpath) / filename)
                if item is not None:
                    parsed.append(item)

    modules = {item.module: item.path for item in parsed}
    for item in parsed:
        pkg_parts = tuple(Path(item.path).parent.parts)
        resolved: list[tuple[str, int, list[str], str | None]] = []
        for name, level, symbols, _ in item.imports:
            target = _resolve(name, level, pkg_parts, modules)
            resolved.append((name, level, symbols, target))
            if symbols:
                for symbol in symbols:
                    joined = f"{name}.{symbol}" if name else symbol
                    sub = _resolve(joined, level, pkg_parts, modules)
                    if sub:
                        resolved.append((joined, 0, [], sub))
        item.imports = resolved
        item.imports = [i for i in item.imports if i[3] and i[3] != item.path]
    return parsed


def git_commits(repo: Path, limit: int) -> list[dict]:
    try:
        result = subprocess.run(
            [
                "git", "-C", str(repo), "log", "--no-merges", f"--max-count={limit}",
                "--pretty=format:__C__%H\x1f%an\x1f%ae\x1f%aI\x1f%s", "--name-only",
            ],
            capture_output=True, text=True, check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []

    commits: list[dict] = []
    for line in result.stdout.splitlines():
        if line.startswith("__C__"):
            sha, author, email, date, message = line[5:].split("\x1f")
            commits.append(
                {"sha": sha, "author": author, "email": email, "date": date,
                 "message": message, "files": []}
            )
        elif line.strip() and commits:
            commits[-1]["files"].append(line.strip())
    return commits


def load_json(path: Path | None) -> dict:
    if path is None or not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _co_change_pairs(commits: list[dict], known: set[str]) -> list[tuple[str, str, int]]:
    pairs: dict[tuple[str, str], int] = {}
    for commit in commits:
        files = sorted({f for f in commit["files"] if f in known})
        for i, left in enumerate(files):
            for right in files[i + 1:]:
                pairs[(left, right)] = pairs.get((left, right), 0) + 1
    return [(a, b, n) for (a, b), n in pairs.items() if n >= 1]


def _mentions(text: str, item: ParsedFile) -> bool:
    """A file is mentioned by its path, its dotted module, or its file name."""
    stem = Path(item.path).stem
    if item.path in text:
        return True
    # A bare package name such as "app" matches too much, so ask for a dotted module.
    if "." in item.module and item.module in text:
        return True
    return stem != "__init__" and f"{stem}.py" in text


def build(repo: Path, db_path: str, history: Path | None, issues: Path | None,
          limit: int = 400, log=print) -> dict:
    repo = Path(repo).resolve()
    files = scan_repo(repo)
    known = {f.path for f in files}

    history_data = load_json(history)
    commits = history_data.get("commits") if history_data else None
    if not commits:
        commits = git_commits(repo, limit)
        source = "git log" if commits else "none"
    else:
        source = str(history)
    commits = [c for c in commits if any(f in known for f in c["files"])]

    issue_list = load_json(issues).get("issues", [])
    co_changes = _co_change_pairs(commits, known)

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    if Path(db_path).exists():
        Path(db_path).unlink()

    conn = relate.connect(db_path)
    conn.autocommit = False
    try:
        log(f"repo      {repo}")
        log(f"files     {len(files)}")
        log(f"history   {len(commits)} commits ({source})")
        log(f"issues    {len(issue_list)}")

        # Files and their symbols
        for item in files:
            conn.execute(
                "CREATE (f:File {path: $path, module: $module, lines: $lines, name: $name})",
                {"path": item.path, "module": item.module, "lines": item.lines,
                 "name": Path(item.path).name},
            )
            for name, kind, line in item.symbols[:MAX_SYMBOLS_PER_FILE]:
                conn.execute(
                    "MATCH (f:File {path: $path}) "
                    "CREATE (f)-[:DEFINES]->(:Symbol {name: $name, kind: $kind, line: $line})",
                    {"path": item.path, "name": name, "kind": kind, "line": line},
                )

        # Import edges, deduplicated per pair with the imported names
        edges: dict[tuple[str, str], set[str]] = {}
        for item in files:
            for name, _level, _symbols, target in item.imports:
                edges.setdefault((item.path, target), set()).add(name or ".")
        for (source_path, target_path), names in edges.items():
            conn.execute(
                "MATCH (a:File {path: $from}), (b:File {path: $to}) "
                "CREATE (a)-[:IMPORTS {names: $names}]->(b)",
                {"from": source_path, "to": target_path,
                 "names": ", ".join(sorted(n for n in names if n))[:300]},
            )

        # Commits and authors
        for commit in commits:
            conn.execute(
                "MERGE (a:Author {email: $email}) "
                "ON CREATE SET a.name = $author "
                "CREATE (c:Commit {sha: $sha, message: $message, date: $date}) "
                "CREATE (a)-[:AUTHORED]->(c)",
                {"email": commit["email"], "author": commit["author"],
                 "sha": commit["sha"], "message": commit["message"][:200],
                 "date": commit["date"]},
            )
            for path in sorted({f for f in commit["files"] if f in known}):
                conn.execute(
                    "MATCH (c:Commit {sha: $sha}), (f:File {path: $path}) "
                    "CREATE (c)-[:TOUCHED]->(f)",
                    {"sha": commit["sha"], "path": path},
                )

        for left, right, count in co_changes:
            conn.execute(
                "MATCH (a:File {path: $left}), (b:File {path: $right}) "
                "CREATE (a)-[:CO_CHANGES_WITH {count: $count}]->(b)",
                {"left": left, "right": right, "count": count},
            )

        # Issues: what they mention, and the commit that fixed them
        for issue in issue_list:
            text = f"{issue.get('title', '')}\n{issue.get('body', '')}"
            conn.execute(
                "CREATE (i:Issue {id: $id, title: $title, state: $state, "
                "body: $body, url: $url})",
                {"id": issue.get("id"), "title": issue.get("title", ""),
                 "state": issue.get("state", "open"), "body": issue.get("body", "")[:600],
                 "url": issue.get("url", "")},
            )
            for label in issue.get("labels", []):
                conn.execute(
                    "MATCH (i:Issue {id: $id}) MERGE (l:Label {name: $name}) "
                    "CREATE (i)-[:LABELED]->(l)",
                    {"id": issue.get("id"), "name": label},
                )
            for item in files:
                if _mentions(text, item):
                    conn.execute(
                        "MATCH (i:Issue {id: $id}), (f:File {path: $path}) "
                        "CREATE (i)-[:MENTIONS]->(f)",
                        {"id": issue.get("id"), "path": item.path},
                    )
            if issue.get("fixed_in"):
                conn.execute(
                    "MATCH (i:Issue {id: $id}), (c:Commit {sha: $sha}) "
                    "CREATE (i)-[:FIXED_IN]->(c)",
                    {"id": issue.get("id"), "sha": issue["fixed_in"]},
                )

        conn.commit()

        # Full-text indexes: search names in the store, with no server and no extra service.
        conn.autocommit = True
        for statement in (
            "CREATE FULLTEXT INDEX file_search IF NOT EXISTS "
            "FOR (f:File) ON EACH [f.path, f.module]",
            "CREATE FULLTEXT INDEX symbol_search IF NOT EXISTS "
            "FOR (s:Symbol) ON EACH [s.name]",
            "CREATE FULLTEXT INDEX issue_search IF NOT EXISTS "
            "FOR (i:Issue) ON EACH [i.title, i.body]",
        ):
            conn.execute(statement)

        stats = {
            "files": len(files),
            "symbols": sum(min(len(f.symbols), MAX_SYMBOLS_PER_FILE) for f in files),
            "imports": len(edges),
            "commits": len(commits),
            "authors": len({c["email"] for c in commits}),
            "issues": len(issue_list),
            "co_change_pairs": len(co_changes),
            "database": db_path,
        }
    finally:
        conn.close()
    return stats
