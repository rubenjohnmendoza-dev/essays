"""Reads the source repositories at fixed commits, and computes the tables and values that the essay uses.

Nothing here writes to a source repository: every file is read with `git show <commit>:<path>`.
Set SOURCES to the folder that holds the repositories, if it isn't the parent of this one.
"""
import collections, csv, functools, io, json, os, subprocess
from math import comb, sqrt
from pathlib import Path

HOME = Path(os.environ.get("SOURCES", Path(__file__).resolve().parents[2]))
GITHUB = "https://github.com/rubenjohnmendoza-dev"
PIN = {
    "exogenous-mcp": "eecd014", "chronicle": "2b7911c", "gatekeeper-mcp": "3aa83af",
    "agent-ops-workbench": "b7efa9b", "incident-room": "d35ffb9", "AI-Portfolio-2027": "40475d4",
}
X = "exogenous-mcp"


@functools.cache
def show(repo, path, commit=None):
    done = subprocess.run(["git", "-C", str(HOME / repo), "show", f"{commit or PIN[repo]}:{path}"], capture_output=True, check=True)
    return done.stdout.decode("utf8").replace("\r\n", "\n")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(HOME / repo), *args], capture_output=True, check=True).stdout.decode("utf8").strip()


def line_of(repo, path, needle, commit=None):
    """The number of the first line that contains the text. Fails if there is none."""
    for n, line in enumerate(show(repo, path, commit).split("\n"), 1):
        if needle in line:
            return n
    raise SystemExit(f"NOT FOUND in {repo}/{path}: {needle}")


def jsonl(repo, path, commit=None):
    return [json.loads(l) for l in show(repo, path, commit).strip().split("\n")]


def rows(repo, path):
    return list(csv.DictReader(io.StringIO(show(repo, path))))


def md(head, body):
    return "\n".join("| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in [head, ["---"] * len(head), *body])


def wilson(k, n):
    z = 1.959964
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return f"{round(max(0, (c - h) / d) * 100)}–{round(min(1, (c + h) / d) * 100)}%"


# ---------------------------------------------------------------- probe
RAW = jsonl(X, "data/probe-raw.jsonl")
TRIALS = [r for r in RAW if r["kind"] == "trial"]
TOOLS = [r for r in RAW if r["kind"] == "tool"]
OFFICIAL = {r["server"] for r in TOOLS if r["official"]}
C = [c for c in json.loads(show(X, "data/contracts.json")) if c["official"]]
N = len(C)
count = lambda f: sum(1 for c in C if f(c))
lost = [t for t in TRIALS if t["server"] in OFFICIAL and t["trial"] == "T"]
hinted = [c for c in C if (c["declared"] or {}).get("idempotentHint") is True]
P = {
    "key": count(lambda c: c["accepts_idempotency_key"] is True),
    "lookup": count(lambda c: c["has_outcome_lookup"] is True),
    "undo": count(lambda c: c["has_compensation_or_undo"] is True),
    "prompt": count(lambda c: c["duplicate_effect_on_retry_without_key"] is True),
    "late": count(lambda c: c["late_duplicate_changes_state"] is True),
    "error": count(lambda c: "error" in str(c["retry_answer"])),
    "race1": count(lambda c: c["serializable_under_concurrency"] is False),
    "race2": count(lambda c: c["serializable_across_processes"] is False),
    "partial2": count(lambda c: c["serializable_across_processes"] == "partial"),
}


def race(tool, case, trial="R2"):
    """(as if one after the other, refused cleanly, wrong)"""
    t = [x for x in TRIALS if (x["tool"], x["case"], x["trial"]) == (tool, case, trial)]
    wrong = [x for x in t if not x["facts"]["stateFits"] and not x["facts"]["refusedCleanly"]]
    serial = [x for x in t if x["facts"]["stateFits"] and x["facts"]["answersFit"]]
    return len(serial), len(t) - len(serial) - len(wrong), len(wrong), wrong


def refused(answers):
    return [a for a in answers if a.startswith("ERROR")]


EDIT, EDIT1, MERGE = race("edit_file", "old text disappears"), race("edit_file", "old text disappears", "R1"), race("git_merge", "side branch")

# ---------------------------------------------------------------- formal
F = json.loads(show(X, "formal/results.json"))
SAFE_ORDERS = {n: sum(o["safe"] for o in F["orders"] if len(o["visible"]) == n) for n in (1, 2)}
LIVE = {r["name"]: r for r in F["liveness"]}

# ---------------------------------------------------------------- benchmark
ARMS = ["naive", "annotations", "contracts", "repaired"]
HEAD = ["Naive", "Annotations", "Contracts", "**Repaired**"]
SETS = {s: jsonl(X, f"data/bench-{s}.jsonl") for s in ("dev", "heldout", "heldout2")}
REPAIRS = json.loads(show(X, "data/repairs.json"))
TLC = json.loads(show(X, "data/plans-tlc.json"))
LAT = json.loads(show(X, "data/latency.json"))


def by_scenario(s, arm):
    out = collections.defaultdict(list)
    for r in SETS[s]:
        if r["arm"] == arm:
            out[r["scenario"]].append(r)
    return out


def safe(s, arm):
    return {i for i, rs in by_scenario(s, arm).items() if all(r["right"] for r in rs)}


def finished(s, arm):
    """No harm in any run, and every run ended by itself in the state that the scenario calls for."""
    end = {"complete": "completed", "undone": "undone"}
    return {i for i, rs in by_scenario(s, arm).items() if all(r["right"] and r["status"] == end[r["expected"]] for r in rs)}


def total(s, arm, k):
    v = [r.get(k) for r in SETS[s] if r["arm"] == arm]
    return "not measured" if None in v else sum(int(x) for x in v)


def sign_test(better, worse):
    n, k = better + worse, min(better, worse)
    return min(1, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def bench(s, restored=False):
    n = len(by_scenario(s, "naive"))
    measures = [("Duplicate effects", "duplicates"), ("Lost effects", "lost"), ("Phantom compensation", "phantom"), ("Effects left behind", "leftover"), ("Done without approval", "unapproved"), ("Wrong race results", "wrongRace")]
    measures += [("Not restored", "notRestored")] if restored else []
    measures += [("*False blocks*", "falseBlock"), ("*Unknown outcomes for a person*", "unknown"), ("*Approvals asked*", "approvalsAsked")]
    return md(["", *HEAD], [
        ["**Harm-free workflows**", *[f"**{len(safe(s, a))} of {n}**" for a in ARMS]],
        ["95% interval", *[wilson(len(safe(s, a)), n) for a in ARMS]],
        *[[name, *[total(s, a, k) for a in ARMS]] for name, k in measures],
    ])


# ---------------------------------------------------------------- first probe run, with its own rules
# From src/probe/infer.ts at 8d56a42: "true" if state and answers fit in every race, "partial" if only the state does, otherwise "false".
RUN1 = [r for r in jsonl(X, "data/probe-raw.jsonl", "8f13369") if r["kind"] == "trial"]


def run1_flagged():
    out = {}
    for t in RUN1:
        if t["server"] in OFFICIAL and t["trial"] == "R2":
            bad = out.setdefault((t["server"], t["tool"]), False)
            out[t["server"], t["tool"]] = bad or not (t["facts"]["stateFits"] and t["facts"]["answersFit"])
    return sorted(k[1] for k, bad in out.items() if bad)


# ---------------------------------------------------------------- tables
def runs_table():
    names = {"safe-1-faults": "1 order, 2 children, explicit message loss", "safe-2-delegation": "1 order, 3 children", "safe-3-contention": "2 orders for the last unit, no partition", "safe-4-refund-without-key": "Refunds that can't be deduplicated"}
    return md(["Run", "States generated", "Distinct states", "Depth", "Time"], [[names[r["name"]], f"{r['generated']:,}", f"{r['distinct']:,}", r["depth"], f"{r['seconds']:.0f} s"] for r in F["safe"]])


def mismatch_table():
    out = collections.defaultdict(list)
    for r in rows(X, "data/mismatches.csv"):
        if not r["server"].startswith("mock"):
            out[(r["hint"], r["declared"], r["kind"])].append(f"`{r['tool']}`")
    say = {"safer than declared": "No repeat had an extra effect: safer than declared", "contradicted": "Replaces a version that was already staged: contradicted"}
    return md(["Tool", "Declares", "What it did"], [[", ".join(t), f"`{h}: {d.lower()}`", say[k]] for (h, d, k), t in sorted(out.items(), key=lambda x: x[0], reverse=True)])


LATENCY_NAMES = {"d01": "Reserve, book, ship", "h01": "Note, edit, branch", "h02": "Reserve, book, send, confirm"}
TABLES = {
    "totals": md(["Official write tools that...", "Count"], [
        ["accept an idempotency key", f"**{P['key']} of {N}**"],
        ["have a lookup that notices the effect", f"{P['lookup']} of {N}"],
        ["can be undone exactly, in every case tried", f"{P['undo']} of {N}"],
        ["have an extra effect when a call is repeated at once", f"{P['prompt']} of {N}"],
        ["change the state when a repeat arrives late", f"**{P['late']} of {N}**"],
        ["answer a retry with an error although the first call worked, in at least one case", f"{P['error']} of {N}"],
        ["gave a wrong result in a race inside one server process", f"{P['race1']} of {N}"],
        ["gave a wrong result in a race between two processes (`append_insight` can't be tested)", f"{P['race2']} of {N}"],
    ]),
    "mismatches": mismatch_table(),
    "safe": runs_table(),
    "heldout": bench("heldout"),
    "heldout2": bench("heldout2", True),
    "finished": md(["Harm-free, and finished as intended without a person", *HEAD], [
        ["30 held-out workflows", *[len(finished("heldout", a)) for a in ARMS]],
        ["12 more, in the second set", *[len(finished("heldout2", a)) for a in ARMS]],
    ]),
    "latency": md(["Median time for a whole workflow, no faults", *HEAD], [[LATENCY_NAMES[w], *[f"{v[a]['p50']:.1f} ms" for a in ARMS]] for w, v in LAT["ms"].items()]),
    "sources": md(["Part of the essay", "Repository and commit", "Raw data", "Write-up"], [
        ["Probe", "exogenous-mcp `eecd014`", "`data/probe-raw.jsonl`, `contracts.json`, `mismatches.csv`", "`docs/probe-method.md`, `docs/probe-results.md`"],
        ["Formal model", "the same", "`formal/results.json`, `formal/logs`", "`docs/formal-model.md`, `docs/counterexamples`"],
        ["Repair and benchmark", "the same", "`data/bench-*.jsonl`, `repairs.json`, `plans-tlc.json`, `latency.json`", "`docs/phase-c-method.md`, `docs/phase-c-results.md`"],
        ["Census, model test", "chronicle `2b7911c`", "`census/data`, `bench/results`", "`README.md`"],
        ["Broken controls", "gatekeeper-mcp `3aa83af`, incident-room `d35ffb9`, agent-ops-workbench `b7efa9b`", "each project's sabotage script", "each postmortem. Gatekeeper's is in AI-Portfolio-2027 `40475d4`"],
        ["False blocks", "agent-ops-workbench `b7efa9b`", "`results/redteam.json`", "`README.md`"],
    ]),
}
