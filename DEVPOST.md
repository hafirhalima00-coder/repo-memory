# Devpost submission text

Paste these fields into the Devpost form.

## Project name

repo-memory

## Tagline (one line)

A codebase graph in one Relate file, so a coding agent knows what breaks before it edits.

## Repository

https://github.com/hafirhalima00-coder/repo-memory

Topics set on the repo: `relate`, `relate-neo4j-hackathon`.

## Relate mode

Single file: `demo/memory.rl`. The file is committed, so judges open it with one
command and no setup. An agent opens it read-only. There is no server and no
network call: the engine runs as a library inside the Python process.

## Inspiration

A coding agent can read a file, but it cannot see what that file connects to. It
does not know which module calls this function, which test breaks with it, who
fixed this code last, or which issue explains it. So it guesses, or it reads the
whole repository and fills its context window with noise. Search returns lines.
We wanted the neighbourhood.

## What it does

`repo-memory` reads a Python repository and builds a graph of how the code
connects: files, symbols, commits, authors and issues, joined by imports,
co-change, authorship and fixes. Then it answers the questions a developer or an
agent has *before* an edit:

- `context <file>` — one compact briefing for an agent: symbols, what it uses,
  what breaks, who to ask, what changes with it, issues and recent commits.
- `impact <file>` — direct and indirect dependents through `IMPORTS`.
- `owners <file>` — the authors by commit count on that file.
- `search "<words>"` — full-text search inside the store, then the graph adds the
  importers and the issues to each hit.
- `risks` — a ranked list of the modules where a change costs the most.

Every command has `--json`, so an agent parses it. The whole graph is one Relate
file, `demo/memory.rl`, and any Cypher tool opens it read-only.

## How we built it

A Python indexer reads each file with `ast` to find imports and top-level
symbols, resolves the imports inside the repository, and writes one `IMPORTS`
relationship per module. It reads `git log --no-merges --name-only` (or a
recorded JSON history for the demo) to get commits, authors and co-change pairs:
two files touched by the same commit get `CO_CHANGES_WITH`. Issues from JSON link
to files by path, dotted module name or file name, and to a commit by `fixed_in`.

All of it is written in one transaction with `MERGE` and uniqueness constraints,
so a rebuild is idempotent. The same file then gets three full-text indexes:
files, symbols and issues. The CLI is `argparse` with a shared option parent, so
`--json` and `--db` work before or after the command.

The hard part was the queries, not the parsing. `impact` uses a variable-length
pattern, `(target)<-[:IMPORTS*1..6]-(dep:File)`, and keeps the smallest path
length per file, so one result row means one distance. `risks` needs three
relationships at once: importers, commits and open issues.

## Relate features we used

- Relationship types with uniqueness constraints and `MERGE` in one transaction.
- Variable-length traversal for indirect dependents.
- Aggregation with `count(DISTINCT …)` and `ORDER BY` across three hops.
- `CREATE FULLTEXT INDEX` and the `SEARCH` clause, then a graph expansion of the hits.
- `relate serve --mcp stdio --read-only` for agents that speak MCP.
- A single `.rl` file, committed, so the demo is identical on every machine.

## Challenges

The demo must be the same for every judge, so we recorded a JSON history and a
JSON issue list instead of depending on a local git clone. The store then
rebuilds to the same counts everywhere.

A false link taught us the second lesson: matching a bare package name (`app`)
in issue text linked every issue to every package `__init__.py`. The matcher now
requires a dotted module name or a file name.

## What we learned

A graph is the right shape for a codebase because the useful questions are about
distance: one hop is "it breaks", two hops is "it breaks later", and the author
on the same commit is "ask this person". Those questions do not fit a text index.

## What's next

- Languages beyond Python (the parser is one module).
- A pull-request mode that diffs two stores and lists the affected modules.
- Optional embeddings for natural-language search over issues and docstrings.

## Built with

Python, Relate (`relate-db`), Cypher, `ast`, `git`, `argparse`, `mermaid`.

## Video

Add the 1–2 minute video link here.

Before you record, open PowerShell in the project folder:

```powershell
cd "C:\Users\hp\Desktop\hachathon neon"
```

Then run these commands, one at a time:

```powershell
python -m repo_memory stats
python -m repo_memory context app/pricing.py
python -m repo_memory impact app/cart.py
python -m repo_memory search "cart total"
python -m repo_memory risks
relate --database demo/memory.rl "MATCH (f:File)<-[:IMPORTS]-(d:File) RETURN f.path AS module, count(d) AS importers ORDER BY importers DESC"
```
