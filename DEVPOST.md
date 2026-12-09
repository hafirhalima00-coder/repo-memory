# repo-memory — Devpost copy

Paste the story below into **Project Story**. Form fields are at the end.

---

## Inspiration

A coding agent can read one file, but it cannot see what connects to that file.
It does not know which module calls the function it is about to change, which
test breaks with it, who wrote that code, or which issue explains it.

So it guesses. Or it reads the whole repository and fills its context window
with noise. Text search answers "where is this word". It cannot answer "what
breaks", because a text index has no edges.

A codebase is a graph already: modules import modules, commits touch files,
authors write commits, issues describe files. I wanted that graph in one file
that an agent can open and query, with no server and no setup.

## What it does

`repo-memory` reads a Python repository and writes its codebase graph into a
single Relate file. Then it answers the questions a developer or an agent has
before an edit.

- `context <file>` — one compact briefing: symbols, what the file uses, what
  breaks, who to ask, what changes with it, related issues, recent commits.
- `impact <file>` — direct and indirect dependents, followed through `IMPORTS`.
- `owners <file>` — the authors by commit count on that file.
- `search "<words>"` — full-text search inside the store, then the graph adds
  the importers and the issues to each hit.
- `risks` — modules ranked by `importers x 3 + commits + open issues x 2`.

The demo graph: 11 files, 36 symbols, 12 commits, 3 authors, 5 issues, 8
relationship types, and 3 full-text indexes, all inside `demo/memory.rl`.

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
```

One line of output replaces six separate greps and two guesses.

## How I built it

A Python indexer reads each file with `ast` and takes two things: the imports,
and the top-level symbols. It resolves the imports inside the repository, so an
import of `app.pricing` points at the real file.

History comes from `git log --no-merges --name-only`, or from a recorded JSON
history for the demo, so every judge sees the same result. Each commit becomes a
node, joined to its author and to every file it touched. Two files touched by
the same commit get `CO_CHANGES_WITH`, with a count.

Issues come from JSON. An issue links to a file by path, by dotted module name,
or by file name, and to its commit by `fixed_in`.

All of it goes into one transaction with `MERGE` and uniqueness constraints, so
a rebuild is idempotent. Then three full-text indexes are created: files,
symbols and issues.

The CLI is `argparse` with a shared option parent, so `--json` and `--db` work
before or after the command name.

**Why this Relate mode.** Single file: `demo/memory.rl`, 68 KB, committed. A
judge opens it with one command, an agent opens it read-only, and it travels
with the code in git. No server to run, no network call, no account.

```bash
relate --database demo/memory.rl \
  "MATCH (f:File)<-[:IMPORTS]-(d:File) RETURN f.path AS module, count(d) AS importers ORDER BY importers DESC"
relate serve --mcp stdio --database demo/memory.rl --read-only
```

The second command gives any agent MCP access to the same graph, with no extra
code.

## The graph

```text
(Author) --AUTHORED--> (Commit) --TOUCHED--> (File) --IMPORTS--> (File)
                                                |
                                             DEFINES
                                                v
                                            (Symbol)

(File)  <--CO_CHANGES_WITH-->  (File)
(Issue) --MENTIONS--> (File)
(Issue) --FIXED_IN--> (Commit)
(Issue) --LABELED-->  (Label)
```

The query that does the most work is a variable-length traversal, with the
smallest distance kept per file:

```cypher
MATCH (target:File {path: $path})
OPTIONAL MATCH p = (target)<-[:IMPORTS*1..6]-(dep:File)
WITH dep, min(length(p)) AS hops
WHERE dep IS NOT NULL
RETURN dep.path AS path, hops
ORDER BY hops, path
LIMIT 40
```

Plain search cannot produce this list, because the useful answer is a distance.

## Challenges

**The demo must be identical for every judge.** A live `git log` depends on the
clone. I recorded a JSON history and a JSON issue list, and the store rebuilds to
the same counts on any machine.

**Bare package names over-match.** The issue linker first matched a module name
anywhere in the issue text. The package name `app` matched every issue, so every
`__init__.py` collected false links. The matcher now needs a dotted module name
or a file name.

**Small details cost real time.** `argparse` subparsers each need the shared
options, or `--json` fails after the command name. The fix is a parent parser
with `argparse.SUPPRESS` defaults.

## What I learned

Distance is the useful unit in a codebase. One hop means "it breaks". Two hops
means "it breaks later". The author on the same commits means "ask this person".
Those answers need edges, so a graph fits better than a text index.

I also learned that a graph is only as good as its model. The first model had
files and symbols. The moment commits and issues joined it, the same file
started to answer questions about people and history.

## What's next

- Languages beyond Python. The parser is one module.
- A pull-request mode that diffs two stores and lists the affected modules.
- Optional embeddings, to search issues and docstrings by meaning.

## Try it out

```bash
git clone https://github.com/hafirhalima00-coder/repo-memory
cd repo-memory
pip install -r requirements.txt
python -m repo_memory context app/pricing.py
```

The store is already in the repo, so no index run is needed for the demo.

---

## Form fields

**Built with (tags, max 25):** Python, Relate, Cypher, Neo4j, graph database,
AST, git, CLI, coding agents, MCP

**"Try it out" link:** https://github.com/hafirhalima00-coder/repo-memory

**Video:** add the 1–2 minute demo link.

**Project media:** the five screenshots are in `docs/`, 1800x1200 (3:2):
`screenshot-context.png`, `screenshot-impact.png`, `screenshot-risks.png`,
`screenshot-search.png`, `screenshot-stats.png`. Upload the first three at least.
They come from real command output, rendered by `tools/make_screenshots.py`.
