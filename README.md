# repo-memory

A codebase graph in one Relate file, so a coding agent can answer "what breaks if I change this?".

Relate by Neo4j hackathon entry — theme: **Context, Connected**.

```bash
pip install -r requirements.txt
python -m repo_memory index --history demo/history.json --issues demo/issues.json
python -m repo_memory context app/pricing.py
```

```text
CONTEXT  app/pricing.py
  module          app.pricing  (36 lines)
  symbols         COUPONS, coupon_discount, taxable_amount, tax, total
  uses            app/models.py, app/settings.py
  breaks          app/api.py, app/cart.py, tests/test_cart.py, app/main.py
  ask             Chen Li (2 commits), Ana Ruiz (1 commit)
  changes with    tests/test_cart.py (3), app/cart.py (1)
  issues          #41 closed, #47 open
  2026-12-01      Fix tax on discounted carts
  2026-11-28      Add the SAVE5 coupon
  2026-11-07      Move price rules out of the cart into pricing
```

## Screenshots

![context app/pricing.py](docs/screenshot-context.png)

![impact app/cart.py](docs/screenshot-impact.png)

![risks](docs/screenshot-risks.png)

## Use case

A coding agent opens one file and knows one file. It does not know that
`app/api.py` calls this function, that `tests/test_cart.py` breaks with it, that
issue #41 was fixed here last week, or that Chen is the person to ask.

So the agent guesses, or it reads the whole repository and fills its context
window with noise.

`repo-memory` reads a Python repository and builds a graph of how the code
connects. It then answers the five questions an agent needs *before* it edits:

| Question | Command |
| --- | --- |
| What do I need to know about this file? | `context app/pricing.py` |
| What breaks if I change it? | `impact app/pricing.py` |
| Who knows this code? | `owners app/pricing.py` |
| Where do I find the code for "cart total"? | `search "cart total"` |
| What is risky to touch? | `risks` |

The user is a developer or a coding agent that must decide *where to look next*.
Text search returns lines. This graph returns the neighbourhood: the files that
depend on it, the people who wrote it, the issues that explain it, and the
commits that changed it.

## How it uses Relate

- **Mode: single file** — `demo/memory.rl` (64 KB).
- **Why this mode:** judges inspect it with one `relate` command, a coding agent
  opens it read-only, and it fits in git next to the code. There is no server,
  no signup and no network call: the engine runs as a Python extension
  (`relate-db`) inside the process that asks.
- **What the graph models:**

```mermaid
graph LR
  A[Author] -->|AUTHORED| C[Commit]
  C -->|TOUCHED| F[File]
  F -->|IMPORTS| G[File]
  F -->|DEFINES| S[Symbol]
  F -->|CO_CHANGES_WITH| G
  I[Issue] -->|MENTIONS| F
  I -->|FIXED_IN| C
  I -->|LABELED| L[Label]
```

| Node | Properties |
| --- | --- |
| `File` | `path`, `module`, `name`, `lines` |
| `Symbol` | `name`, `kind` (function, class, constant), `line` |
| `Commit` | `sha`, `message`, `date` |
| `Author` | `name`, `email` |
| `Issue` | `id`, `title`, `state`, `body`, `url` |
| `Label` | `name` |

| Relationship | From → To | Meaning |
| --- | --- | --- |
| `IMPORTS` | `File` → `File` | this module imports that one (`names` holds the imported names) |
| `DEFINES` | `File` → `Symbol` | this file declares that function or class |
| `AUTHORED` | `Author` → `Commit` | who wrote the commit |
| `TOUCHED` | `Commit` → `File` | which files the commit changed |
| `CO_CHANGES_WITH` | `File` → `File` | the same commit changed both (`count` = how often) |
| `MENTIONS` | `Issue` → `File` | the issue text names this file |
| `FIXED_IN` | `Issue` → `Commit` | the commit that closed the issue |
| `LABELED` | `Issue` → `Label` | the issue labels |

The graph holds 11 files, 36 symbols, 12 commits, 3 authors and 5 issues, in
8 relationship types, plus 3 full-text indexes (files, symbols, issues).

### Where the relationships do the work

One statement finds the files that break two or three hops away, and ranks them:

```cypher
MATCH (target:File {path: $path})
OPTIONAL MATCH p = (target)<-[:IMPORTS*1..6]-(dep:File)
WITH dep, min(length(p)) AS hops
WHERE dep IS NOT NULL
RETURN dep.path AS path, hops
ORDER BY hops, path
LIMIT 40
```

A second statement turns that list into a person to ask:

```cypher
MATCH (a:Author)-[:AUTHORED]->(c:Commit)-[:TOUCHED]->(f:File {path: $path})
RETURN a.name AS author, count(DISTINCT c) AS commits, max(c.date) AS last
ORDER BY commits DESC LIMIT 5
```

`search` combines a full-text index with the graph: the index finds the words,
then each hit is enriched with its importers and its issues.

`risks` scores every module as `importers x 3 + commits + open issues x 2`.
Plain text search cannot produce that ranking, because it needs three
relationships at once.

## Setup and run

Needs Python 3.9 or later.

```bash
pip install -r requirements.txt          # relate-db: the embedded engine, no server
python -m repo_memory index --history demo/history.json --issues demo/issues.json
python -m repo_memory context app/pricing.py
```

The `index` command prints what it wrote:

```text
files            11
symbols          36
imports          22
commits          12
authors          3
issues           5
co_change_pairs  11
database         demo/memory.rl
```

All commands:

```bash
python -m repo_memory context app/cart.py    # briefing for one file
python -m repo_memory impact app/cart.py     # dependents, owners, issues, changes
python -m repo_memory owners app/cart.py     # owners, co-changed modules, symbols
python -m repo_memory search "cart total"    # full-text over files, symbols, issues
python -m repo_memory risks                  # risky modules, ranked
python -m repo_memory files                  # modules, most imported first
python -m repo_memory issues "coupon"        # issues by text, with their files
python -m repo_memory stats                  # nodes, relationships and counts
```

Every command takes `--json` for an agent, and `--db <path>` for another store.
The flags work before or after the command name.

Example (`impact app/cart.py`):

```text
Impact of a change to app/cart.py
=================================
  module       app.cart
  lines        33
  dependents   3 files (2 direct, 1 indirect)

Direct dependents (they import this file)
  file                hops
  app/api.py          1
  tests/test_cart.py  1

Indirect dependents (reached through other files)
  file         hops
  app/main.py  2

Ask these people first (commits touching this file)
  author      commits  last commit
  Ben Okafor  3        2026-11-24T09:40:00+00:00
  Ana Ruiz    2        2026-11-21T14:12:00+01:00
  Chen Li     1        2026-11-07T12:20:00+01:00
```

### Index your own repository

`--history` is optional. Without it, `repo-memory` reads `git log`:

```bash
python -m repo_memory index --repo /path/to/your/repo --db myrepo.rl
python -m repo_memory --db myrepo.rl context src/app.py
```

`--issues` is optional too; it takes a JSON file with an `issues` list.

### Inspect the store yourself

```bash
relate --database demo/memory.rl "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n"
relate --database demo/memory.rl "MATCH (f:File)<-[:IMPORTS]-(d:File) RETURN f.path AS module, count(d) AS importers ORDER BY importers DESC"
relate serve --mcp stdio --database demo/memory.rl --read-only   # MCP, read-only
```

The third line gives an agent MCP access to the same graph, with no extra code.

## For a coding agent

This repository has an `AGENTS.md`. The line that matters:

```text
Before you edit a file, run: python -m repo_memory context <path> --json
```

The JSON holds the file, its symbols, the files that import it, the files that
break, the owners, the co-changed modules, the issues and the recent commits.
That is a small, exact context block instead of a whole repository.

## Where the data lives

`demo/memory.rl` — one Relate file, in this repository, ready to open.
It holds the graph for `demo/sample_repo/`. Rebuild it at any time with the
`index` command above; the recorded history and issues are in
`demo/history.json` and `demo/issues.json`, so the demo is the same on every
machine.

## Limits

- Python files only. The parser reads `import` and `from ... import` with `ast`.
- Relative imports resolve inside the repository; imports of outside packages are skipped.
- Issue links come from file names and dotted module names in the issue text, or
  from a `fixed_in` field in the JSON.
- The demo history is recorded JSON, not a live git history.

## License

MIT. See `LICENSE`.
