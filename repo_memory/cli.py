"""Command line interface: repo-memory <command> [options]."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import indexer, queries

DEFAULT_DB = "demo/memory.rl"


def _table(headers: list[str], rows: list[list], indent: str = "  ") -> str:
    if not rows:
        return f"{indent}(none)"
    cells = [[str(c) for c in row] for row in rows]
    widths = [len(h) for h in headers]
    for row in cells:
        for i, value in enumerate(row):
            widths[i] = max(widths[i], len(value))
    line = indent + "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)).rstrip()
    out = [line, indent + "  ".join("-" * w for w in widths)]
    for row in cells:
        out.append(indent + "  ".join(v.ljust(widths[i]) for i, v in enumerate(row)).rstrip())
    return "\n".join(out)


def _commits(count: int) -> str:
    return f"{count} commit" + ("" if count == 1 else "s")


def _section(title: str) -> str:
    return f"\n{title}\n" + "=" * len(title)


def cmd_index(args) -> int:
    stats = indexer.build(
        repo=Path(args.repo),
        db_path=args.db,
        history=Path(args.history) if args.history else None,
        issues=Path(args.issues) if args.issues else None,
        limit=args.limit,
    )
    if args.json:
        print(json.dumps(stats, indent=2))
        return 0
    print(_section("Indexed"))
    for key, value in stats.items():
        print(f"  {key:<16} {value}")
    print(f"\nStore written. Inspect it with:  relate --database {args.db} --mode table "
          f"\"MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n\"")
    return 0


def cmd_impact(args) -> int:
    with queries.Memory(args.db) as mem:
        path = mem.resolve_file(args.file)
        if path is None:
            print(f"No file matches '{args.file}'. Run the files command to list them.")
            return 2
        info = mem.file_info(path)
        dependents = mem.dependents(path)
        experts = mem.experts(path)
        issues = mem.issues(path)
        commits = mem.recent_commits(path)

        if args.json:
            print(json.dumps(
                {"file": info, "dependents": dependents, "experts": experts,
                 "issues": issues, "recent_commits": commits}, indent=2))
            return 0

        direct = [d for d in dependents if d["hops"] == 1]
        indirect = [d for d in dependents if d["hops"] > 1]
        print(_section(f"Impact of a change to {path}"))
        print(f"  module       {info.get('module')}")
        print(f"  lines        {info.get('lines')}")
        print(f"  dependents   {len(dependents)} files ({len(direct)} direct, {len(indirect)} indirect)")

        print(_section("Direct dependents (they import this file)"))
        print(_table(["file", "hops"], [[d["path"], d["hops"]] for d in direct]))
        print(_section("Indirect dependents (reached through other files)"))
        print(_table(["file", "hops"], [[d["path"], d["hops"]] for d in indirect]))

        print(_section("Ask these people first (commits touching this file)"))
        print(_table(["author", "commits", "last commit"],
                     [[e["author"], e["commits"], e["last_commit"]] for e in experts]))
        print(_section("Connected issues"))
        print(_table(["id", "state", "title", "fixed in"],
                     [[i["id"], i["state"], i["title"], i["fixed_in"] or "-"] for i in issues]))
        print(_section("Recent changes"))
        print(_table(["date", "sha", "message"],
                     [[c["date"], c["sha"][:8], c["message"]] for c in commits]))
    return 0


def cmd_owners(args) -> int:
    with queries.Memory(args.db) as mem:
        path = mem.resolve_file(args.file)
        if path is None:
            print(f"No file matches '{args.file}'.")
            return 2
        experts = mem.experts(path)
        co_changed = mem.co_changed(path)
        symbols = mem.symbols(path)

        if args.json:
            print(json.dumps({"file": path, "owners": experts,
                              "co_changed": co_changed, "symbols": symbols}, indent=2))
            return 0

        print(_section(f"Who owns {path}"))
        print(_table(["author", "commits", "last commit"],
                     [[e["author"], e["commits"], e["last_commit"]] for e in experts]))
        print(_section("Changed together with this file (same commit)"))
        print(_table(["module", "shared commits"],
                     [[c["path"], c["shared_commits"]] for c in co_changed]))
        print(_section("Symbols defined here"))
        print(_table(["symbol", "kind"], [[s["name"], s["kind"]] for s in symbols]))
    return 0


def cmd_context(args) -> int:
    """One compact briefing about a file, for a coding agent."""
    with queries.Memory(args.db) as mem:
        path = mem.resolve_file(args.file)
        if path is None:
            print(f"No file matches '{args.file}'. Run the files command to list them.")
            return 2
        info = mem.file_info(path)
        dependents = mem.dependents(path)
        direct = [d["path"] for d in dependents if d["hops"] == 1]
        indirect = [d["path"] for d in dependents if d["hops"] > 1]
        data = {
            "file": info,
            "symbols": mem.symbols(path),
            "imported_by": [r["path"] for r in mem.imported_by(path)],
            "imports": [r["path"] for r in mem.imports_of(path)],
            "breaks_if_changed": {"direct": direct, "indirect": indirect},
            "ask": mem.experts(path)[:2],
            "changes_with": mem.co_changed(path)[:3],
            "issues": mem.issues(path),
            "recent_commits": mem.recent_commits(path)[:3],
        }
        if args.json:
            print(json.dumps(data, indent=2))
            return 0

        print(f"CONTEXT  {path}")
        print(f"  module          {info.get('module')}  ({info.get('lines')} lines)")
        print(f"  symbols         {', '.join(s['name'] for s in data['symbols'][:6]) or '-'}")
        print(f"  uses            {', '.join(data['imports']) or '-'}")
        print(f"  breaks          {', '.join(direct + indirect) or 'nothing'}")
        print(f"  ask             " + ", ".join(
            f"{e['author']} ({_commits(e['commits'])})" for e in data["ask"]) or "-")
        print(f"  changes with    " + ", ".join(
            f"{c['path']} ({c['shared_commits']})" for c in data["changes_with"]) or "-")
        print(f"  issues          " + ", ".join(
            f"#{i['id']} {i['state']}" for i in data["issues"]) or "none")
        for commit in data["recent_commits"]:
            print(f"  {commit['date'][:10]}     {commit['message']}")
    return 0


def cmd_search(args) -> int:
    with queries.Memory(args.db) as mem:
        found = mem.search(args.text)
        for row in found["files"]:
            row["importers"] = len(mem.imported_by(row["path"]))
            row["issues"] = len(mem.issues(row["path"]))
        if args.json:
            print(json.dumps(found, indent=2))
            return 0
        print(_section(f'Files that match "{args.text}"'))
        print(_table(["module", "imported by", "issues"],
                     [[r["path"], r["importers"], r["issues"]] for r in found["files"]]))
        print(_section("Symbols"))
        print(_table(["symbol", "kind", "file"],
                     [[r["name"], r["kind"], r["path"]] for r in found["symbols"]]))
        print(_section("Issues"))
        print(_table(["id", "state", "title", "files"],
                     [[r["id"], r["state"], r["title"],
                       ", ".join(r["files"]) or "-"] for r in found["issues"]]))
        if not (found["files"] or found["symbols"] or found["issues"]):
            print("  No match. The full-text index splits the text into words.")
    return 0


def cmd_risks(args) -> int:
    """Wide reach plus recent change plus open issues: where a change costs most."""
    with queries.Memory(args.db) as mem:
        touched = mem.touch_counts()
        open_issues = mem.open_issue_counts()
        rows = []
        for row in mem.file_list():
            path = row["path"]
            commits = touched.get(path, 0)
            issues = open_issues.get(path, 0)
            score = row["importers"] * 3 + commits + issues * 2
            rows.append({
                "path": path, "score": score, "importers": row["importers"],
                "commits": commits, "open_issues": issues,
            })
        rows.sort(key=lambda r: (-r["score"], r["path"]))
        rows = rows[:args.limit]
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        print(_section("Risky modules (importers x3 + commits + open issues x2)"))
        print(_table(["module", "score", "importers", "commits", "open issues"],
                     [[r["path"], r["score"], r["importers"], r["commits"],
                       r["open_issues"]] for r in rows]))
    return 0


def cmd_files(args) -> int:
    with queries.Memory(args.db) as mem:
        rows = mem.file_list()
        if not args.all:
            rows = rows[:25]
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        print(_section("Modules, most imported first"))
        print(_table(["module", "lines", "imported by", "imports"],
                     [[r["path"], r["lines"], str(r["importers"]).rjust(2), r["imports"]]
                      for r in rows]))
    return 0


def cmd_issues(args) -> int:
    with queries.Memory(args.db) as mem:
        rows = mem.search_issues(args.text) if args.text else mem.all_issues()
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        print(_section("Issues"))
        print(_table(["id", "state", "title", "files", "fixed in"],
                     [[r["id"], r["state"], r["title"], ", ".join(r["files"]) or "-",
                       r["fixed_in"] or "-"] for r in rows]))
    return 0


def cmd_stats(args) -> int:
    with queries.Memory(args.db) as mem:
        labels = mem.labels()
        rels = mem.relationship_types()
        if args.json:
            print(json.dumps({"nodes": labels, "relationships": rels}, indent=2))
            return 0
        print(_section("Graph"))
        print(_table(["node label", "count"], [[r["label"], r["count"]] for r in labels]))
        print(_section("Relationships"))
        print(_table(["type", "count"], [[r["type"], r["count"]] for r in rels]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    # The same flags work before or after the command.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default=argparse.SUPPRESS,
                        help=f"store path (default {DEFAULT_DB})")
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="agent-friendly JSON output")

    parser = argparse.ArgumentParser(
        prog="repo-memory",
        description="A codebase graph for coding agents, stored in one Relate file.",
    )
    parser.add_argument("--db", default=DEFAULT_DB, help=f"store path (default {DEFAULT_DB})")
    parser.add_argument("--json", action="store_true", help="agent-friendly JSON output")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("index", parents=[common],
                       help="read a repository and write the graph store")
    p.add_argument("--repo", default="demo/sample_repo")
    p.add_argument("--history", help="JSON file with commits (default: git log)")
    p.add_argument("--issues", help="JSON file with issues")
    p.add_argument("--limit", type=int, default=400, help="max commits from git log")
    p.set_defaults(func=cmd_index)

    for name, func, text in (
        ("impact", cmd_impact, "what breaks if this file changes"),
        ("owners", cmd_owners, "who knows this file, and what changes with it"),
    ):
        p = sub.add_parser(name, parents=[common], help=text)
        p.add_argument("file")
        p.set_defaults(func=func)

    p = sub.add_parser("context", parents=[common],
                       help="one compact briefing about a file, for an agent")
    p.add_argument("file")
    p.set_defaults(func=cmd_context)

    p = sub.add_parser("search", parents=[common],
                       help="full-text search over files, symbols and issues")
    p.add_argument("text")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("risks", parents=[common],
                       help="modules where a change costs the most")
    p.add_argument("--limit", type=int, default=8)
    p.set_defaults(func=cmd_risks)

    p = sub.add_parser("files", parents=[common],
                       help="list modules by how many files import them")
    p.add_argument("--all", action="store_true")
    p.set_defaults(func=cmd_files)

    p = sub.add_parser("issues", parents=[common],
                       help="find issues by text, with the files they touch")
    p.add_argument("text", nargs="?", default="")
    p.set_defaults(func=cmd_issues)

    p = sub.add_parser("stats", parents=[common], help="node and relationship counts")
    p.set_defaults(func=cmd_stats)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"error: {exc}")
        return 2
    except Exception as exc:  # relate.Error and store errors
        print(f"error: {exc}\nBuild the store first: python -m repo_memory index")
        return 1


if __name__ == "__main__":
    sys.exit(main())
