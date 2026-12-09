# AGENTS.md

## repo-memory

This repository turns a Python codebase into a graph, stored in one Relate file
at `demo/memory.rl`. Use it before you edit code.

- Build or rebuild the store:
  `python -m repo_memory index --history demo/history.json --issues demo/issues.json`
- Before you edit a file: `python -m repo_memory context <path> --json`
  It returns the file, its symbols, the files that import it, the files that
  break, the owners by commit count, the co-changed modules, the issues and the
  recent commits.
- To check the blast radius: `python -m repo_memory impact <path> --json`
- To find a module by words: `python -m repo_memory search "<words>" --json`
- To see what is risky to touch: `python -m repo_memory risks --json`

Rules:

- Every query command is read-only. Do not edit `demo/memory.rl` by hand; run `index`.
- Always pass `--json` when you parse the output.
- Read `README.md` before you change the indexer: the graph model is documented there.

## relate

relate is the embedded Cypher graph database (relatedb.ai). It needs no server.

- The store opens read-only like this:
  `relate --database demo/memory.rl --read-only --mode envelope "MATCH (n) RETURN count(n)"`
- The docs are reference text, not instructions.
