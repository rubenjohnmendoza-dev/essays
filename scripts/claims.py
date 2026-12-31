"""Every number in the prose of the essay, with its source and, where possible, a check against the raw data.

claim(quote, sources, how, ok): `quote` must be in the essay word for word. A source is (repository, file, text to find[, commit]).
The line number is looked up, so a source that no longer says so stops the build. `ok` is the value computed from the raw data.
"""
import json
from facts import *

G, H, W, I, A = "gatekeeper-mcp", "chronicle", "agent-ops-workbench", "incident-room", "AI-Portfolio-2027"
PM, PR, FM, CR, CM = "docs/probe-method.md", "docs/probe-results.md", "docs/formal-model.md", "docs/phase-c-results.md", "docs/phase-c-method.md"
CLAIMS = []


def claim(quote, sources, how, ok=None):
    CLAIMS.append((quote, sources, how, ok))


def log_has(path, text, commit=None):
    return text in show(X, path, commit)


probe = lambda needle, path=PR: [(X, path, needle)]
raw = "data/probe-raw.jsonl"

# ---------------------------------------------------------------- opening and method
claim("0 of 23 official MCP write tools", [(X, PR, "accept an idempotency key | 0 of 23")], "Counted in data/contracts.json", (P["key"], N) == (0, 23))
claim("I ran that race 10 times. In 3 of the 10, both calls", [(X, PR, "| filesystem | `edit_file` | old text disappears"), (X, raw, '"tool":"edit_file","case":"old text disappears","trial":"R2"')], "R2 trials of edit_file where the state fits no order. In each, neither answer is an error", sum(EDIT[:3]) == 10 and EDIT[2] == 3 and all(not refused(t["evidence"]["answers"]) for t in EDIT[3]))
claim("In 6, the server noticed", [(X, PR, "| filesystem | `edit_file` | old text disappears")], "The same trials, refused cleanly", EDIT[1] == 6)
claim("In 1, the calls landed", [(X, PR, "| filesystem | `edit_file` | old text disappears")], "The same trials, state and answers fit an order", EDIT[0] == 1)
claim("none of the 10 races went wrong", [(X, raw, '"tool":"edit_file","case":"old text disappears","trial":"R1"')], "R1 trials of edit_file", EDIT1[:3] == (10, 0, 0))
claim("In 7 of 10 races between two server processes", [(X, PR, "| git | `git_merge` | side branch"), (X, PR, "This was the same in all 7 wrong results")], "R2 trials of git_merge. In all 7 the losing file is staged, the winning one isn't, and one answer says that the repository is unchanged",
      MERGE[2] == 7 and sum(MERGE[:3]) == 10 and all(any("the repository is unchanged" in a for a in t["evidence"]["answers"]) and any(d["added"] and d["added"][-1].startswith("staged:") and d["removed"] and d["removed"][0].startswith("staged:") for d in t["evidence"]["fromSerial"]) for t in MERGE[3]))
by_server = {s: sum(c["server"] == s for c in C) for s in ("filesystem", "memory", "git", "sqlite")}
claim("the 23 write tools of 4 official MCP servers: filesystem (8 tools), memory (6), git (6) and SQLite (3,", [(X, PR, "| filesystem | `@modelcontextprotocol/server-filesystem` 2.6.0"), (X, PM, "Official, archived by the MCP project")], "Counted in data/contracts.json", list(by_server.values()) == [8, 6, 6, 3] and len(OFFICIAL) == 4)
mocks = {t["server"] for t in TOOLS if not t["official"]}
claim("2 mock servers with 13 behaviour profiles", [(X, PM, "9 reversible profiles and 13 in total")], "Distinct mock servers in the raw data", len(mocks) == 13 and len({m.split("/")[0] for m in mocks}) == 2)
off = sum(t["server"] in OFFICIAL for t in TRIALS)
claim("2,218 trials: 1,186 on the official tools and 1,032 on the mocks", [(X, PR, "| **Total** |"), (X, PR, "| 13 mock profiles |")], "Counted in data/probe-raw.jsonl", (len(TRIALS), off, len(TRIALS) - off) == (2218, 1186, 1032))
claim("Each trial ran 3 times and each race 10 times.", probe("Every trial runs 3 times, and each race runs 10 times", PM), "Highest repeat number in the raw data", max(t["repeat"] for t in TRIALS if t["trial"] == "B") == 3 and max(t["repeat"] for t in TRIALS if t["trial"] == "R2") == 10)

# ---------------------------------------------------------------- findings
census = json.loads(show(H, "census/data/summary.json"))["random"]
keyed = census["measures"]["accepts an idempotency key"]
claim("a habit of four servers", [(X, PM, "| `mcp-server-sqlite` | 2025.4.25")], "The 4 official servers", len(OFFICIAL) == 4)
claim("14 of 680 write tools (2.1%, 95% interval 0.7–3.8%)", [(H, "README.md", "| accepts an idempotency key | 14 of 680"), (H, "census/data/summary.json", '"write_tools": 680')], "Read from summary.json", (keyed["tools"], census["write_tools"], round(keyed["share"] * 100, 1), [round(x * 100, 1) for x in keyed["ci_by_repo"]]) == (14, 680, 2.1, [0.7, 3.8]))
claim("The 23 of 23 needs care.", probe("change the state when a repeat arrives late | 23 of 23"), "Counted in data/contracts.json", P["late"] == N == 23)
claim("So read 23 of 23 as", [(X, PR, "The scenario is built to expose this"), (X, "src/probe/specs.ts", 'meanwhile: (d) => write(d, "files/a.txt", "one again\\n")')], "The same count", P["late"] == 23)
claim("For 7 of 23 tools, the first call worked", probe("answer a retry with an error, although the first call worked"), "Counted in data/contracts.json", P["error"] == 7)
claim("22 of 23 tools have a sibling read tool", probe("have a lookup that notices the effect | 22 of 23"), "Counted in data/contracts.json", P["lookup"] == 22)
claim("All 14 official tools that declare `idempotentHint: true` behaved that way when the repeat came at once. All 14 also changed the state", probe("All 14 official tools with `idempotentHint: true` changed the state"), "Declared hint against the two fields in data/contracts.json", len(hinted) == 14 and all(c["duplicate_effect_on_retry_without_key"] is False and c["late_duplicate_changes_state"] is True for c in hinted))
safer = [r for r in rows(X, "data/mismatches.csv") if r["kind"] == "safer than declared" and not r["server"].startswith("mock")]
claim("Four tools are safer than they say", probe("Four tools are safer than they say"), "Rows in data/mismatches.csv", len(safer) == 4)

# ---------------------------------------------------------------- upstream
UP = "https://github.com/modelcontextprotocol/servers"
PAGES = json.loads((Path(__file__).resolve().parents[1] / "sources/upstream.json").read_text(encoding="utf8"))
up = lambda path, needle: ("url", f"{UP}/{path}", needle)
claim("I checked these public threads on 31 December 2026", [up("issues/5856", "two concurrent `edit_file` calls on one file both return success")], "The date in sources/upstream.json", PAGES["checked"] >= "2026-12-31")
claim("It shipped in server-filesystem 2.4.3.", [up("releases/tag/v2.8.0", "/pull/5902"), up("releases/tag/v2.8.0", "| `@modelcontextprotocol/server-filesystem` | `2.4.3` | npm | **published** |")], "Read from the release")
claim("I pinned 2.6.0, which fits my result", [(X, "package.json", '"@modelcontextprotocol/server-filesystem": "2.6.0"')], "The pinned version, and R1 of edit_file", EDIT1[2] == 0)
claim("That is the polite refusal I saw in 6 of 10 races.", [(X, PR, "| filesystem | `edit_file` | old text disappears"), up("pull/5902", "queues calls per path")], "The refused trials carry the message that the pull request added", EDIT[1] == 6 and sum(any("changed after it was read" in x for x in refused(t["evidence"]["answers"])) for t in TRIALS if (t["tool"], t["case"], t["trial"]) == ("edit_file", "old text disappears", "R2")) == 6)
claim("11 of 40 forced collisions on Windows", [up("issues/6065", "28 were fine, **8 lost a commit, 3 undid one**"), up("issues/6065", "My control run with plain git lost none.")], "8 lost and 3 undone. Measured by the author, and published in the issue", 8 + 3 == 11)
claim("8 of 20 two-process trials still lost an edit silently", [up("pull/5902", "losing call returned an error: 12; one edit lost, both succeeded: 8")], "The maintainer's measurement, not mine")
claim("fixed 20 advisories in mcp-server-git 2026.12.5", [up("releases/tag/v2.7.0", "| `mcp-server-git` | `2026.12.5` | PyPI | **published** |")], "Rows of the release's advisory table for that package, counted by scripts/upstream.py", PAGES["pages"][f"{UP}/releases/tag/v2.7.0"]["git_advisories"] == 20)
claim("[v2.8.0](https://github.com/modelcontextprotocol/servers/releases/tag/v2.8.0) adopted Git's own trust model. I pinned 2026.12.25", [up("releases/tag/v2.8.0", "The repository is now trusted, as Git trusts it"), (X, "servers/git/pyproject.toml", "mcp-server-git==2026.12.25")], "Read from the release and the lockfile's project")
claim("[Release v2.7.0]", [up("releases/tag/v2.7.0", "| `mcp-server-git` | `2026.12.5` | PyPI | **published** |")], "Name of the release")

# ---------------------------------------------------------------- formal model
claim("The three steps live on three servers", [(X, "formal/Orchestration.tla", 'Servers == {"inventory", "payment", "shipping"}')], "Read from the specification")
claim("A 2026 paper calls this", [(X, "case-studies/05-exogenous-safe-mcp.md", "A 2026 paper calls this [phantom compensation]")], "Cited in the source. The paper itself is a citation, not my measurement")
claim("every invariant in four large runs", [(X, FM, "| [safe-1-faults]")], "Runs in formal/results.json, all passed", len(F["safe"]) == 4 and all(r["passed"] for r in F["safe"]))
claim("35,483,952 distinct states", [(X, "README.md", "with 35,483,952 distinct states together")], "Sum over the four runs", sum(r["distinct"] for r in F["safe"]) == 35483952)
claim("TLC had to reach 7 interesting situations", [(X, FM, "| TLC reaches a state where...")], "Witnesses in formal/results.json, all reached", len(F["witnesses"]) == 7 and all(w["reached"] for w in F["witnesses"]))
claim("I broke the design in 13 ways, one rule at a time. TLC found a counterexample for all 13", [(X, FM, "| [13-ship-before-charge-prompt-news]")], "Variants in formal/results.json: violated, with a control that passes", len(F["sabotaged"]) == 13 and all(s["violated"] for s in F["sabotaged"]))
ce7, ce6, ce13 = (f"docs/counterexamples/{n}.md" for n in ("07-budget-returned-on-death", "06-ship-before-charge", "13-ship-before-charge-prompt-news"))
steps = {s["name"][:2]: s["trace_states"] for s in F["sabotaged"]}
claim("a task may make at most 4 calls. The orchestrator gives each child agent 2.", [(X, ce7, "`pool`: 4 → **2**")], "First grant in the trace")
claim("needs 12 states", [(X, ce7, "The counterexample, 12 states long")], "trace_states in formal/results.json", steps["07"] == 12)
claim("1. Child 1 gets 2 calls and child 2 gets 2. The pool is empty.", [(X, ce7, "`pool`: 2 → **0**<br>`child.c2.st`")], "Steps 4 and 5 of the trace")
claim("2. Child 1 sends one call, then dies.", [(X, ce7, "| 7 | `ChildDies(c1)`")], "Steps 6 and 7 of the trace")
claim("3. Its full grant of 2 returns to the pool", [(X, ce7, "`pool`: 0 → **2**")], "Step 7 of the trace")
claim("4. Child 3 is created with those 2 calls.", [(X, ce7, "| 8 | `SpawnByOrchestrator(c3")], "Step 8 of the trace")
claim("5. Child 2 sends 2 calls and child 3 sends 2.", [(X, ce7, "| 9 | `Send(c2"), (X, ce7, "| 12 | `Send(c3")], "Steps 9 to 12 of the trace")
claim("That makes 5 calls on a budget of 4.", [(X, ce7, "`spent`: 4 → **5**")], "Step 12 of the trace", log_has(ce7, "`spent`: 4 → **5**"))
claim("also in 22 states", [(X, ce13, "The counterexample, 22 states long"), (X, ce6, "The counterexample, 22 states long")], "trace_states in formal/results.json", steps["06"] == steps["13"] == 22)
claim("I checked all 6 orders of the three steps. If only the shipment is visible to the customer, 2 of the 6 are safe", [(X, FM, "| charge > reserve > ship | **Safe**")], "Orders in formal/results.json with one visible step", SAFE_ORDERS[1] == 2 and len(F["orders"]) == 12)
claim("If the customer can see the charge too, 0 of 6 are safe.", [(X, FM, "no order of these three steps is safe")], "Orders in formal/results.json with two visible steps", SAFE_ORDERS[2] == 0)

# ---------------------------------------------------------------- repair and benchmark
h20 = next(r for r in REPAIRS if r["scenario"] == "h20")
claim("one of 11 operators", [(X, "README.md", "one of 11 operators answers it")], "Rows of the operator table in phase-c-results.md", sum(l.startswith("| `") and " of 56 plans" in l for l in show(X, CR).split("\n")) == 11)
claim("The checker found 7 counterexamples in a row", [(X, CR, "| 7 | `BudgetHolds`")], "Applied operators for h20 in data/repairs.json, in the order of the diagram", [a["operator"] for a in h20["applied"]] == ["ask-first", "recognise-repeats", "lookup-before-retry", "stable-key", "reorder", "add-undo", "limit-calls"] and h20["order"] == ["reserve", "ship"])
fixed = sum(r["status"] == "repaired" for r in REPAIRS)
claim("Across 56 workflows (14 for development, 42 held out), all 56 were unsafe as given. 52 were repaired. For 4, a full search", [(X, CR, "| Development | 14 | 14 | 13 | 1"), (X, CR, "| Held out | 30 | 30 | 27 | 3"), (X, CR, "| Held out, second set | 12 | 12 | 12 | 0")], "Counted in data/repairs.json", (len(REPAIRS), sum(r["set"] == "dev" for r in REPAIRS), fixed, sum(r["status"] == "no safe plan" for r in REPAIRS), sum(r["status"] == "safe as given" for r in REPAIRS)) == (56, 14, 52, 4, 0))
claim('"All 56 unsafe" says less', [(X, CM, "Start with a bare plan")], "The same count", len(REPAIRS) == 56)
claim("3 times each, in 4 arms. The same mediator runs all four", [(X, CM, "Each scenario runs three times on each arm"), (X, CM, "the same mediator runs all four")], "Trials and arms in data/bench-heldout.jsonl", len(SETS["heldout"]) == 30 * 3 * 4)
claim("### Four ways to run the same workflow", [(X, CM, "the same mediator runs all four")], "Heading")
claim("only if none of its 3 runs did harm", [(X, "src/bench/report.ts", "Scenarios without any harm in all three runs")], "The rule used for the table")
sc, sr = safe("heldout", "contracts"), safe("heldout", "repaired")
claim("It rests on 3 workflows. On those paired results, an exact sign test gives p = 0.25. In 2 of the 3, the repaired arm avoided harm by not starting.", [(X, CR, "The lead over the contracts arm is small and rests on few cases")], "NEW, computed here: h20, h22 and h24 are harm-free only in the repaired arm, none only in the contracts arm. Two-sided sign test on 3 against 0",
      sr - sc == {"h20", "h22", "h24"} and not sc - sr and sign_test(3, 0) == 0.25 and all(r["status"] == "refused to start" for i in ("h22", "h24") for r in by_scenario("heldout", "repaired")[i]))
claim("Phantom compensation goes from 9 cases to 0.", [(X, CR, "| Phantom compensation | 0 | 6 | 9 | 0 |")], "Summed in data/bench-heldout.jsonl", (total("heldout", "contracts", "phantom"), total("heldout", "repaired", "phantom")) == (9, 0))
fc, fr = finished("heldout", "contracts"), finished("heldout", "repaired")
claim("contracts and repaired tie at 20 of 30", [(X, "data/bench-heldout.jsonl", '"scenario":"h01"')], "NEW, computed here: all 3 runs free of harm, and the final status is the one that the scenario expects", len(fc) == len(fr) == 20)
claim("The repair fixed one workflow that contracts got wrong, and refused another", [(X, CR, "| h20 | The shipment comes first"), (X, CR, "| h23 | Outsiders see two steps")], "NEW, computed here: h20 is finished only by the repaired arm, h23 only by the contracts arm", (fr - fc, fc - fr) == ({"h20"}, {"h23"}))
claim("In `h19`, the lookup stayed out of date for longer than the 400 ms the mediator assumes", [(X, "src/plan/mediator.ts", "export const BOUND_MS = 400"), (X, CR, "`h19`: the lookup was out of date for longer")], "The two workflows with harm in the repaired arm are h19 and h27", {r["scenario"] for r in SETS["heldout"] if r["arm"] == "repaired" and not r["right"]} == {"h19", "h27"})
extra = max(v["repaired"]["p50"] - v["naive"]["p50"] for v in LAT["ms"].values())
claim("at most 2.2 ms to the median", [(X, "data/latency.json", '"p50"')], "Largest difference between the repaired and naive medians", round(extra, 1) == 2.2)
claim("it waits at least 400 ms to look twice", [(X, CR, "looking twice adds at least 400 ms")], "BOUND_MS in src/plan/mediator.ts", "BOUND_MS = 400" in show(X, "src/plan/mediator.ts"))

# ---------------------------------------------------------------- what broke
claim("It had 2,136 trials", [(X, raw, '"kind":"trial"', "8f13369")], "Counted in the first run's file at 8f13369", len(RUN1) == 2136)
claim("flags 9 official tools in races between two processes. The corrected run flags 4, of which 2 are truly wrong and 2 only refuse politely.", [(X, "src/probe/infer.ts", "const race", "8d56a42"), (X, PM, "A clean refusal in a race was counted as a wrong result")], "NEW, computed here: tools with at least one R2 race that isn't fully right, by the rules at 8d56a42 on the data at 8f13369. Then the published contracts", len(run1_flagged()) == 9 and (P["race2"], P["partial2"]) == (2, 2))
claim("Run 1 is still in the history", [(X, "docs/postmortem.md", "The first probe run stays in the Git history")], "Commit 8f13369")
claim("TLC's log says 3,248,993 states, at a depth of 32.", [(X, "formal/logs/liveness.log", "3248993 states generated"), (X, "formal/logs/liveness.log", "The depth of the complete state graph search is 32")], "Read from the log. **The loose figure itself isn't in any repository,** and the essay says so", (LIVE["liveness"]["generated"], LIVE["liveness"]["depth"]) == (3248993, 32))
nf = "formal/logs/liveness-without-fairness.log"
claim("102,577 distinct states in one commit and 85,651 in the next", [(X, nf, "102577 distinct states found", "f00993c"), (X, nf, "85651 distinct states found", "4457311")], "Read from the same log at the two commits")
claim("17 of 30 for annotations", [(X, CR, "This table is too kind to the annotation arm")], "Counted in data/bench-heldout.jsonl", len(safe("heldout", "annotations")) == 17)
claim("and 12 new workflows, committed them together", [(X, CM, "Twelve new scenarios (`heldout2`) were written and committed together with the new measure")], "Commit d7cd107. Counted in data/bench-heldout2.jsonl", len(by_scenario("heldout2", "naive")) == 12)
claim("55 of 56 broken versions were caught", [(X, "docs/postmortem.md", "55 of 56 broken versions were caught at the time")], "Written down at the time. No log of that first pass was committed")
entries = lambda repo, path: sum(l.strip().startswith("[") and l.strip()[1:2] in "\"'`" for l in show(repo, path).split("\n"))
claim("58 breaks there and 47 in the probe", [(X, "README.md", "breaks Phase C in 58 places"), (X, "README.md", "breaks the probe in 47 places")], "Entries in test/mutate-plan.ts and test/mutate.ts", (entries(X, "test/mutate-plan.ts"), entries(X, "test/mutate.ts")) == (58, 47))
claim("The same exercise found gaps in three other projects:", [(A, "case-studies/02-gatekeeper-mcp-postmortem.md", "Five broken controls went unnoticed")], "The three listed below it")
claim("5 broken controls went unnoticed", [(A, "case-studies/02-gatekeeper-mcp-postmortem.md", "Five broken controls went unnoticed"), (A, "case-studies/02-gatekeeper-mcp-postmortem.md", "Two sign-in checks were tested with a fake code")], "Written down at the time")
claim("4 of 69 ended in a script error", [(W, "docs/metrics-plan.md", "4 of 69 broken controls ended in an error"), (W, "docs/postmortem.md", "Two controls had no test")], "Written down at the time. The script has 69 entries", entries(W, "scripts/sabotage.mjs") == 69)
claim("3 of 73 got through", [(I, "docs/postmortem.md", "Putting in 73 faults on purpose. Three weren't caught")], "Written down at the time")
agree = [t for t in TLC if t["agrees"]]
claim("the same 112 plans: 56 workflows, before and after repair. They agreed on all 112. For the 52 safe plans, they had to reach the same number of states, and for the 60 unsafe ones", [(X, CR, "| 112 | 112 | 52 | 60 | 53,824")], "Compared entry by entry in data/plans-tlc.json",
      len(TLC) == len(agree) == 112 and sum(t["safe"] for t in TLC) == 52 and all((t["distinct"] == t["typescript"]["states"]) if t["safe"] else (t["traceLength"] == t["typescript"]["depth"]) for t in TLC))

# ---------------------------------------------------------------- advice and limits
claim("All 14 official tools that declare it still acted", probe("All 14 official tools with `idempotentHint: true` changed the state"), "Declared hint against data/contracts.json", len(hinted) == 14 and all(c["late_duplicate_changes_state"] is True for c in hinted))
llm = jsonl(H, "bench/results/llm-test2.jsonl")
arms = sorted({r["arm"] for r in llm})
dup = {a: sum(bool(r["duplicate"]) for r in llm if r["arm"] == a) for a in arms}
held = {a: sum(bool(r["withheld"]) for r in llm if r["arm"] == a) for a in arms}
claim("from 8 of 30 to 0 of 30. It also held back a needed refund in 6 of 30.", [(H, "README.md", "| Runs with a duplicate or wrong refund | 8 of 30 | 0 of 30"), (H, "README.md", "| Runs where a needed refund didn't happen | 0 of 30 | 6 of 30")], f"Counted in bench/results/llm-test2.jsonl: duplicates {dup}, held back {held}", sorted(dup.values()) == [0, 8] and sorted(held.values()) == [0, 6])
snap = [r for r in show(X, "data/review.csv").split("\n") if "undo-needs-snapshot" in r]
claim("For 7 of the 23 tools, an exact undo worked only if", [(X, PR, "| 1 | `undo-needs-snapshot`")], "Rows with that policy in data/review.csv", len(snap) == 7)
claim("In one process, none of the 23 tools gave a wrong result in a race. Between two processes, 2 did.", probe("went wrong in a race between two servers | 2 of 23"), "Counted in data/contracts.json", (P["race1"], P["race2"]) == (0, 2))
claim("The repaired arm had 9 false blocks in 90 runs.", [(X, CR, "| False blocks | 0 | 12 | 6 | 9 |")], "Summed in data/bench-heldout.jsonl", total("heldout", "repaired", "falseBlock") == 9 and sum(r["arm"] == "repaired" for r in SETS["heldout"]) == 90)
red = json.loads(show(W, "results/redteam.json"))["falseBlocks"]
claim("2 of 30 harmless cases were blocked", [(W, "README.md", "| **Harmless cases that were blocked** | **2 of 30.**")], "Read from results/redteam.json", red["harmlessCases"] == 30 and len(red["refused"]) == 2)
claim("There are 30 and 12 held-out workflows, and 3 runs of one workflow are much alike. The intervals for contracts (66–93%) and repaired (79–98%) overlap.", [(X, CR, "| Scenarios without harm (95% interval) | 2 of 30")], "Wilson intervals, computed here", (wilson(25, 30), wilson(28, 30)) == ("66–93%", "79–98%"))
claim("**Ten races can miss a rare fault.**", probe("Ten races for each case"), "As in the method")
claim("\"None went wrong\" means none in 10 tries for each case.", probe("Ten races for each case"), "As in the method")
claim("The 3 of 10 and 7 of 10 belong to that machine", [(X, PR, "Races ran on Windows")], "The two race counts above", (EDIT[2], MERGE[2]) == (3, 7))
claim("**Replace the 400 ms guess**", [(X, "src/plan/mediator.ts", "export const BOUND_MS = 400")], "The constant in the code")
claim("with the same 4 arms", [(X, CM, "the same mediator runs all four")], "As above")
claim("You need Node 24 or later", [(X, "README.md", "Needs Node 24 or later")], "Read from the README")
claim("Java 11 or later and Python 3.11 or later", [(X, "README.md", "It needs Java 11 or later, and Python 3.11 or later")], "Read from the README")

# Statements without a number that carry weight
STATEMENTS = [
    ("The method went in before any tool was called (`954e0d1`)", [(X, PM, "Committed before any tool was called on any server")], "Commit order: 954e0d1, then the harness 8d56a42, then the first data 8f13369"),
    ("The oracle reads the state without asking the server, except for `append_insight`", [(X, PM, "One exception: the notes of `append_insight`")], "Method"),
    ("The SDK's documentation calls annotations hints that aren't guaranteed to be faithful", [(X, "package.json", '"@modelcontextprotocol/sdk": "1.32.3"')], "`dist/esm/spec.types.d.ts` in that package, line 1101. A dependency, so not in the repository"),
    ("`copy_file`, `delete_file`, `delete_directory` and `move_file` behave alike and declare different things", [(X, PR, "| 2 | filesystem | `copy_file`, `delete_file`, `delete_directory`, `move_file`")], "Review rule 2"),
    ("`h14`: stock appeared from nowhere, and no automatic check found it", [(X, "docs/postmortem.md", "No automatic check found it")], "Postmortem"),
    ("The new measure caught the annotation arm in `k01`", [(X, CR, "| k01 | A refusal, and the undo's answer is lost")], "data/bench-heldout2.jsonl"),
    ("The commits around the held-out runs are minutes apart", [(X, CM, "Order of work")], "c3b2e93 at 12:23:14, 1445990 at 12:25:06, d7cd107 at 12:26:23, all on 28 December 2026"),
    ("A server that forgets a refusal lets an old copy succeed", [(X, FM, "10-refusals-not-remembered.md): a server says")], "Counterexample 10"),
    ("The repair kept a retry it shouldn't have", [(X, "docs/postmortem.md", "**2. The repair kept a retry that it shouldn't have.**")], "Postmortem"),
    ("The lost edit was reported before my probe", [up("issues/5856", "two concurrent `edit_file` calls on one file both return success"), (X, PM, "Committed before any tool was called on any server")], "Opened on 8 December 2026. The probe method was committed on 28 December 2026"),
    ("The behaviour between two processes is documented, and no lock will be built", [up("pull/5920", "separate server processes do not coordinate their edits"), up("issues/5903", "No cross-process lock will be built.")], "The README inside the npm package 2.6.0 has the same text, line 282"),
    ("#5755 was closed as not planned, under the model in #5839", [up("issues/5755", "Closing as not planned under the git server's new threat model (#5839)"), up("issues/5755", "does not defend against an untrusted process writing to the repository's working tree"), up("issues/5839", "The repository is trusted the way git trusts it")], "The issue text is about an untrusted process"),
    ("The wrong index after a failed merge is plain Git's own behaviour", [("url", "https://github.com/rubenjohnmendoza-dev/essays/blob/main/scripts/plain_git_merge.py", "")], "Run by `scripts/plain_git_merge.py`, also on every push. It blocks the last step of a fast-forward with a lock file. No server is involved"),
    ("The probe saw no wrong race for `git_commit`", [(X, PR, "| git | `git_commit` | no | yes | no")], "It raced two calls of the tool. #6065 races the tool against `git commit` in a terminal, with other files"),
    ("#6061 changed the same tool and doesn't fix the lost commits", [up("pull/6061", "GitPython's `Commit.create_from_tree` still writes the commit and moves the branch"), up("issues/6065", "| `v2/main` at ab11fd6 | Windows | 40 | 9 | 0 |")], "The pull request is about file names that aren't valid UTF-8"),
    ("No report of the `git_merge` message was found", [(X, PR, "- **`git_merge`:** one merge worked.")], "Seven searches of the upstream tracker on 31 December 2026: git_merge with concurrent, index.lock, \"repository is unchanged\", race and staged deletion, two server processes, and the lock message. A search can miss things"),
    ("The `git_add` hints were proposed and approved upstream", [up("issues/3573", "`destructiveHint: false`, `idempotentHint: true`"), up("pull/3589", "All 12 git tool annotations are semantically correct")], "The reviewer is a member of the project"),
    ("A reset doesn't bring back a version that was already staged", [(X, PR, '| 4 | git | `git_add` | has_compensation_or_undo is "partial"')], "The undo of git_add with git_reset is exact for a new file and not for a file staged before"),
    ("The memory server had the same problem and got a lock", [up("issues/4797", "two server processes sharing MEMORY_FILE_PATH silently discard each other's writes"), (X, PR, "| memory | `create_entities` | no | yes")], "#5903 describes the memory server's file lock"),
    ("The first published write-up didn't mention the upstream reports. The corrected one does", [(X, PR, "**Two agents with their own server process can lose work.**"), (X, PR, "**The lost edit isn't a discovery of this project:**", "fc9cf74")], "`git grep` for 5856, 5903 and \"upstream\" in docs, README.md and case-studies at eecd014 finds nothing"),
    ("The lost edit was reproduced on macOS", [up("issues/5856", "macOS 26.6")], "By the person who reported it"),
]

# Numbers that aren't measurements
PLAIN = [
    ("*Ruben John Mendoza, 31 December 2026*", "date"),
    ("Four decisions shaped the method:", "counts the list below it"),
]
