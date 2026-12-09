# Demo video script (2 minutes)

Record the terminal at a large font size. Type the commands, do not paste them.

| Time | Screen | Say |
| --- | --- | --- |
| 0:00 | `README.md` | "A coding agent can read one file, but it cannot see what connects to that file. `repo-memory` turns a Python repository into a graph inside one Relate file, so the connections become a query." |
| 0:15 | `python -m repo_memory stats` | "Eleven files, 36 symbols, 12 commits, three authors, five issues. Eight relationship types, and three full-text indexes. All of it in `demo/memory.rl`." |
| 0:30 | `python -m repo_memory context app/pricing.py` | "One command gives an agent its briefing. Price rules live here. Two modules use them, a test breaks with them, and the graph reaches `main.py` two hops away." |
| 0:50 | same screen | "It names the owners by commit count, the test that changes with this file, two issues, and the last three commits. That is context an agent would otherwise guess." |
| 1:05 | `python -m repo_memory impact app/cart.py` | "`impact` walks `IMPORTS` backwards to find everything that breaks, direct and indirect. No text search can do this, because two hops are invisible to it." |
| 1:20 | `python -m repo_memory search "cart total"` | "Full-text search runs inside the store. Then the graph adds the importers and the issues to every hit." |
| 1:32 | `python -m repo_memory risks` | "`risks` ranks modules by how many files import them, how often they change, and how many issues are open. Three relationships, one score." |
| 1:45 | `relate --database demo/memory.rl "MATCH (f:File)<-[:IMPORTS]-(d:File) RETURN f.path AS module, count(d) AS importers ORDER BY importers DESC"` | "The store is a normal Relate file. Any Cypher tool opens it read-only, and `relate serve --mcp` gives an agent the same graph with no extra code." |
| 1:55 | close | "Clone it, run one index command, and the graph is yours." |
