"""python scripts/build.py [--check]

Fills the tables of the essay from the raw data, checks every number in the text against scripts/claims.py,
and writes the fact check, the pages and the list of essays in index.html. With --check it writes nothing and fails if anything is out of date.
"""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from claims import CLAIMS, PLAIN, STATEMENTS
from facts import GITHUB, PIN, TABLES, X, line_of
from page import landing, page

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "01-probing-mcp-write-tools"
ESSAY = FOLDER / "source.md"
UPSTREAM = json.loads((ROOT / "sources/upstream.json").read_text(encoding="utf8"))
WORDS = "three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen"
problems = []


def fill(text):
    for name, table in TABLES.items():
        text, n = re.subn(rf"(<!-- table:{name} -->\n).*?(<!-- /table:{name} -->)", lambda m: f"{m[1]}\n{table}\n\n{m[2]}", text, flags=re.S)
        if n != 1:
            problems.append(f"The essay has {n} places for table {name}")
    return text


def prose(text):
    """The text with everything blanked out that isn't a claim in words: code, tables, link targets, issue numbers, list numbers."""
    blank = lambda m: re.sub(r"[^\n]", " ", m[0])
    for pattern in (r"```.*?```", r"<!-- table:.*?<!-- /table:\w+ -->", r"\]\([^)]*\)"):
        text = re.sub(pattern, blank, text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", blank, text)
    text = re.sub(r"\[#\d+", blank, text)
    return re.sub(r"^\d+\. ", blank, text, flags=re.M)


def spans(text, quote):
    found = [(m.start(), m.end()) for m in re.finditer(re.escape(quote), text)]
    if not found:
        problems.append(f"Not in the essay: {quote}")
    return found


def coverage(text):
    covered = [s for q, *_ in CLAIMS for s in spans(text, q)] + [s for q, _ in PLAIN for s in spans(text, q)]
    seen = prose(text)
    n = 0
    for m in re.finditer(rf"\d[\d,.]*\d|\d|\b(?:{WORDS})\b", seen, flags=re.I):
        n += 1
        if not any(a <= m.start() and m.end() <= b for a, b in covered):
            problems.append(f"No source for {m[0]!r}: ...{text[max(0, m.start() - 50):m.end() + 40]!r}")
    return n


def link(source):
    if source[0] == "url" and not source[2]:
        return f"[{source[1].split('/main/')[1]}]({source[1]})"
    if source[0] == "url":
        page = UPSTREAM["pages"].get(source[1])
        if not page or source[2] not in page["says"]:
            raise SystemExit(f"Not in sources/upstream.json: {source[1:]}")
        return f"**Public URL:** [{source[1].split('github.com/')[1]}]({source[1]}) ({page['status'].replace('_', ' ')} {page['date']})"
    repo, path, needle, *commit = source
    commit = commit[0] if commit else PIN[repo]
    n = line_of(repo, path, needle, commit)
    return f"[{repo}/{path}:{n}]({GITHUB}/{repo}/blob/{commit}/{path}{'?plain=1' if path.endswith('.md') else ''}#L{n}) @ `{commit}`"


cell = lambda s: s.replace("|", "\\|").replace("\n", " ")
TABLE_SOURCES = [
    ("totals", "Counted from the 23 official rows", [(X, "data/contracts.json", '"accepts_idempotency_key"'), (X, "docs/probe-results.md", "<!-- totals -->")]),
    ("mismatches", "The official rows, grouped", [(X, "data/mismatches.csv", "move_file"), (X, "docs/probe-results.md", "<!-- mismatches -->")]),
    ("safe", "The four entries under `safe`", [(X, "formal/results.json", '"safe-1-faults"'), (X, "docs/formal-model.md", "<!-- safe -->")]),
    ("heldout", "Summed from 360 runs. A workflow counts only if `right` is true in all three runs. Wilson interval", [(X, "data/bench-heldout.jsonl", '"scenario":"h01"'), (X, "docs/phase-c-results.md", "<!-- summary_heldout -->")]),
    ("finished", "**New, not in the repository.** `right` is true and `status` is what `expected` calls for, in all three runs", [(X, "data/bench-heldout.jsonl", '"scenario":"h01"'), (X, "data/bench-heldout2.jsonl", '"scenario":"k01"')]),
    ("latency", "Medians (`p50`) of 15 runs", [(X, "data/latency.json", '"p50"'), (X, "docs/phase-c-results.md", "<!-- latency -->")]),
    ("heldout2", "Summed from 144 runs, as above", [(X, "data/bench-heldout2.jsonl", '"scenario":"k01"'), (X, "docs/phase-c-results.md", "<!-- summary_heldout2 -->")]),
]


def fact_check(numbers):
    out = ["# Fact check", "", "Made by `python scripts/build.py`. Don't edit by hand.", "",
           f"The prose of the essay has {numbers} numbers, counting the words *three* to *thirteen*. Each one is inside a quote below, or the build fails. Code, link targets, issue numbers, list numbers and identifiers such as `h19` aren't counted.", "",
           "**Computed** means that the script worked the value out again from raw data at that commit and compared it. **Read** means that the source line says it, and the script only checked that the line is there.", "",
           f"Each source is a file, line and commit. The links go to GitHub. Sources marked **Public URL** belong to the upstream project and aren't pinned to a commit. `scripts/upstream.py` read them on {UPSTREAM['checked']}, checked that they say what is claimed, and saved the result in `sources/upstream.json`.", "",
           "## Numbers in the text", "", "| # | In the essay | Source | How it was checked | |", "|---|---|---|---|---|"]
    for n, (quote, sources, how, ok) in enumerate(CLAIMS, 1):
        if ok is False:
            problems.append(f"The raw data doesn't support: {quote}")
        out.append(f"| {n} | {cell(quote.strip('#* '))} | {'<br>'.join(map(link, sources))} | {cell(how)} | {'Read' if ok is None else 'Computed'} |")
    out += ["", "## Tables", "", "All of these are filled in by the script, never by hand.", "", "| Table | How | Raw data and published version |", "|---|---|---|"]
    out += [f"| `{name}` | {how} | {'<br>'.join(map(link, sources))} |" for name, how, sources in TABLE_SOURCES]
    out += ["", "## Statements without a number", "", "| Statement | Source | Note |", "|---|---|---|"]
    out += [f"| {cell(s)} | {'<br>'.join(map(link, src))} | {cell(note)} |" for s, src, note in STATEMENTS]
    out += ["", "## Numbers that aren't measurements", "", "| In the essay | Why |", "|---|---|", *[f"| {q.strip('*')} | {why} |" for q, why in PLAIN]]
    out += ["", "## New in this essay", "", "These don't appear in any of the repositories. They were computed from the published raw data for this essay, by `scripts/facts.py`:", "",
            "1. Workflows that were harm-free *and* finished without a person: the `finished` table, and the 20 to 20 tie",
            "2. The sign test, p = 0.25", "3. The 9 tools that the first probe run would have flagged in races between two processes", "",
            "## Claims that couldn't be traced", "", "| Claim | What happened to it |", "|---|---|",
            "| The loose liveness figure from the progress report | Left out. It was in a chat report and never in a file. The essay says that it existed, that it had no source, and what the log says instead |",
            "| \"Most agent frameworks have no way to say that no safe plan exists\" | Removed. No survey behind it |",
            "| The `git_merge` message hasn't been reported by the author | Kept as a statement about what the author hasn't done. Confirmed by the author on 31 December 2026 |",
            "| The `git_merge` race is known upstream | Not written that way. #5755 is about an untrusted process that changes the working tree. It doesn't mention two merges or the message |", "",
            "## Upstream pages", "", "| Page | Status | What was checked on it |", "|---|---|---|"]
    out += [f"| [{url.split('servers/')[1]}]({url}): {cell(p['title'])} | {p['status'].replace('_', ' ')} {p['date']} | {'<br>'.join(cell(s) for s in p['says'])} |" for url, p in UPSTREAM["pages"].items()] + [""]
    return "\n".join(out)


def upstream_links(text):
    """Every link to the upstream project must be a page that scripts/upstream.py has checked, with a matching label."""
    for label, url in re.findall(r"\[([^\]]+)\]\((https://github\.com/modelcontextprotocol/[^)]+)\)", text):
        if url not in UPSTREAM["pages"] or (label.startswith("#") and not url.endswith("/" + label[1:])):
            problems.append(f"Not checked upstream: {label} {url}")


def words(text):
    text = re.sub(r"```.*?```|<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    return len([w for w in re.split(r"\s+", re.sub(r"[|*`#\[\]>]", " ", text)) if re.search(r"\w", w)])


def main():
    check = "--check" in sys.argv
    essay = fill(ESSAY.read_text(encoding="utf8"))
    numbers = coverage(essay)
    upstream_links(essay)
    facts = fact_check(numbers)
    files = {ESSAY: essay, FOLDER / "fact-check.md": facts, FOLDER / "index.html": page(essay, "essay"),
             FOLDER / "fact-check.html": page(facts, "facts"), ROOT / "index.html": landing(essay, words(essay))}
    if problems:
        print("\n".join(problems))
        raise SystemExit(f"{len(problems)} problems. Nothing was written.")
    for path, text in files.items():
        if check and (not path.exists() or path.read_text(encoding="utf8") != text):
            raise SystemExit(f"{path.name} is out of date")
        if not check:
            path.write_text(text, encoding="utf8", newline="\n")
    only_prose = re.sub(r"<!-- table:.*?<!-- /table:\w+ -->", " ", essay, flags=re.S)
    print(f"{len(CLAIMS)} claims cover {numbers} numbers. {sum(c[3] is True for c in CLAIMS)} computed again from raw data. {words(essay):,} words with tables, {words(only_prose):,} without. Code isn't counted.")


if __name__ == "__main__":
    main()
