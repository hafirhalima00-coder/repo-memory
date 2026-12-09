"""Cypher queries behind each command. Every query is bounded."""

from __future__ import annotations

import relate

# Files that import the target, directly or through other files
DEPENDENTS = """
MATCH (target:File {path: $path})
OPTIONAL MATCH p = (target)<-[:IMPORTS*1..6]-(dep:File)
WITH dep, min(length(p)) AS hops
WHERE dep IS NOT NULL
RETURN dep.path AS path, hops
ORDER BY hops, path
LIMIT 40
"""

# People who committed to the file most often
EXPERTS = """
MATCH (a:Author)-[:AUTHORED]->(c:Commit)-[:TOUCHED]->(f:File {path: $path})
RETURN a.name AS author, count(DISTINCT c) AS commits, max(c.date) AS last_commit
ORDER BY commits DESC, author
LIMIT 5
"""

# Recent commits that touched the file
RECENT_COMMITS = """
MATCH (c:Commit)-[:TOUCHED]->(:File {path: $path})
RETURN c.sha AS sha, c.date AS date, c.message AS message
ORDER BY c.date DESC
LIMIT 5
"""

# Issues connected to the file
ISSUES = """
MATCH (i:Issue)-[:MENTIONS]->(:File {path: $path})
OPTIONAL MATCH (i)-[:FIXED_IN]->(c:Commit)
RETURN i.id AS id, i.title AS title, i.state AS state, c.sha AS fixed_in
ORDER BY i.state, id
LIMIT 20
"""

# Modules that change in the same commits
CO_CHANGED = """
MATCH (:File {path: $path})-[r:CO_CHANGES_WITH]-(other:File)
RETURN other.path AS path, r.count AS shared_commits
ORDER BY shared_commits DESC, path
LIMIT 10
"""

FAN_IN = """
MATCH (a:File)-[:IMPORTS]->(f:File)
RETURN f.path AS path, count(a) AS importers
ORDER BY importers DESC, path
LIMIT 60
"""

FAN_OUT = """
MATCH (f:File)-[:IMPORTS]->(b:File)
RETURN f.path AS path, count(b) AS imports
LIMIT 200
"""

FILES = "MATCH (f:File) RETURN f.path AS path, f.module AS module, f.lines AS lines ORDER BY path"

LABELS = """
MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count ORDER BY count DESC
"""

REL_TYPES = """
MATCH ()-[r]->() RETURN type(r) AS type, count(r) AS count ORDER BY count DESC
"""

ALL_ISSUES = """
MATCH (i:Issue)
OPTIONAL MATCH (i)-[:MENTIONS]->(f:File)
OPTIONAL MATCH (i)-[:FIXED_IN]->(c:Commit)
RETURN i.id AS id, i.title AS title, i.state AS state,
       collect(DISTINCT f.path) AS files, c.sha AS fixed_in
ORDER BY i.state, id
LIMIT 50
"""

ISSUE_SEARCH = """
MATCH (i:Issue)
WHERE toLower(i.title) CONTAINS toLower($text)
   OR toLower(i.body) CONTAINS toLower($text)
OPTIONAL MATCH (i)-[:MENTIONS]->(f:File)
OPTIONAL MATCH (i)-[:FIXED_IN]->(c:Commit)
RETURN i.id AS id, i.title AS title, i.state AS state,
       collect(DISTINCT f.path) AS files, c.sha AS fixed_in
LIMIT 20
"""


IMPORTED_BY = """
MATCH (x:File)-[:IMPORTS]->(:File {path: $path})
RETURN x.path AS path ORDER BY path LIMIT 20
"""

IMPORTS_OF = """
MATCH (:File {path: $path})-[r:IMPORTS]->(b:File)
RETURN b.path AS path, r.names AS names ORDER BY path LIMIT 20
"""

TOUCH_COUNT = """
MATCH (c:Commit)-[:TOUCHED]->(f:File)
RETURN f.path AS path, count(DISTINCT c) AS commits
LIMIT 500
"""

OPEN_ISSUE_COUNT = """
MATCH (i:Issue {state: 'open'})-[:MENTIONS]->(f:File)
RETURN f.path AS path, count(DISTINCT i) AS open_issues
LIMIT 500
"""

# Full-text: the index ranks files, then the graph adds who imports them
FILE_SEARCH = """
MATCH (f:File)
SEARCH f IN (FULLTEXT INDEX file_search FOR $text LIMIT 6)
SCORE AS score
RETURN f.path AS path, f.module AS module, score
ORDER BY score DESC
"""

SYMBOL_SEARCH = """
MATCH (s:Symbol)
SEARCH s IN (FULLTEXT INDEX symbol_search FOR $text LIMIT 6)
SCORE AS score
MATCH (f:File)-[:DEFINES]->(s)
RETURN f.path AS path, s.name AS name, s.kind AS kind, score
ORDER BY score DESC
"""

ISSUE_SEARCH_FULLTEXT = """
MATCH (i:Issue)
SEARCH i IN (FULLTEXT INDEX issue_search FOR $text LIMIT 6)
SCORE AS score
OPTIONAL MATCH (i)-[:MENTIONS]->(f:File)
OPTIONAL MATCH (i)-[:FIXED_IN]->(c:Commit)
RETURN i.id AS id, i.title AS title, i.state AS state, score,
       collect(DISTINCT f.path) AS files, c.sha AS fixed_in
ORDER BY score DESC
"""


class Memory:
    """Read-only access to a store for query commands."""

    def __init__(self, db_path: str):
        self.conn = relate.connect(db_path, read_only=True)

    def close(self) -> None:
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def _rows(self, query: str, params: dict | None = None) -> list[dict]:
        return [dict(row) for row in self.conn.execute(query, params or {})]

    def resolve_file(self, given: str) -> str | None:
        given = given.replace("\\", "/").lstrip("./")
        paths = [row["path"] for row in self._rows(FILES)]
        if given in paths:
            return given
        matches = [p for p in paths if p.endswith("/" + given)]
        if matches:
            return sorted(matches, key=len)[0]
        stems = [p for p in paths if p.rsplit("/", 1)[-1] == given]
        return stems[0] if len(stems) == 1 else None

    def file_info(self, path: str) -> dict:
        row = self._rows(
            "MATCH (f:File {path: $path}) "
            "RETURN f.path AS path, f.module AS module, f.lines AS lines, f.name AS name",
            {"path": path},
        )
        return row[0] if row else {}

    def dependents(self, path: str) -> list[dict]:
        return self._rows(DEPENDENTS, {"path": path})

    def experts(self, path: str) -> list[dict]:
        return self._rows(EXPERTS, {"path": path})

    def recent_commits(self, path: str) -> list[dict]:
        return self._rows(RECENT_COMMITS, {"path": path})

    def issues(self, path: str) -> list[dict]:
        return self._rows(ISSUES, {"path": path})

    def co_changed(self, path: str) -> list[dict]:
        return self._rows(CO_CHANGED, {"path": path})

    def file_list(self) -> list[dict]:
        fan_in = {r["path"]: r["importers"] for r in self._rows(FAN_IN)}
        fan_out = {r["path"]: r["imports"] for r in self._rows(FAN_OUT)}
        rows = self._rows(FILES)
        for row in rows:
            row["importers"] = fan_in.get(row["path"], 0)
            row["imports"] = fan_out.get(row["path"], 0)
        rows.sort(key=lambda r: (-r["importers"], r["path"]))
        return rows

    def labels(self) -> list[dict]:
        return self._rows(LABELS)

    def relationship_types(self) -> list[dict]:
        return self._rows(REL_TYPES)

    def search_issues(self, text: str) -> list[dict]:
        return self._rows(ISSUE_SEARCH, {"text": text})

    def all_issues(self) -> list[dict]:
        return self._rows(ALL_ISSUES)

    def imported_by(self, path: str) -> list[dict]:
        return self._rows(IMPORTED_BY, {"path": path})

    def imports_of(self, path: str) -> list[dict]:
        return self._rows(IMPORTS_OF, {"path": path})

    def touch_counts(self) -> dict[str, int]:
        return {r["path"]: r["commits"] for r in self._rows(TOUCH_COUNT)}

    def open_issue_counts(self) -> dict[str, int]:
        return {r["path"]: r["open_issues"] for r in self._rows(OPEN_ISSUE_COUNT)}

    def search(self, text: str) -> dict:
        return {
            "files": self._rows(FILE_SEARCH, {"text": text}),
            "symbols": self._rows(SYMBOL_SEARCH, {"text": text}),
            "issues": self._rows(ISSUE_SEARCH_FULLTEXT, {"text": text}),
        }

    def symbols(self, path: str) -> list[dict]:
        return self._rows(
            "MATCH (:File {path: $path})-[:DEFINES]->(s:Symbol) "
            "RETURN s.name AS name, s.kind AS kind ORDER BY s.line LIMIT 30",
            {"path": path},
        )
