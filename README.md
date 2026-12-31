# Essays

Long-form technical writing about AI agents and MCP tools. Read it at **https://rubenjohnmendoza-dev.github.io/essays/**.

| Essay | Read | Evidence |
|---|---|---|
| 0 of 23 official MCP write tools accept an idempotency key: a probe, a model checker, and what I got wrong | [Page](https://rubenjohnmendoza-dev.github.io/essays/01-probing-mcp-write-tools/), [Markdown](01-probing-mcp-write-tools/source.md) | [Fact check](01-probing-mcp-write-tools/fact-check.md) |

## How the numbers are checked

- **Every number in the prose needs a source.** `scripts/claims.py` lists each one with a file, a line to find and a commit. The build fails if a number has no entry, or if the source line is gone.
- **Many are computed again.** Where raw data exists, the script works the value out and compares it.
- **Tables are never typed.** They are filled in from the raw data.
- **Upstream pages are read again.** `scripts/upstream.py` checks that each cited issue, pull request and release still says what the essay needs.

GitHub runs all of this on Linux for every push. A failure can also mean that somebody edited an upstream page.

**What this doesn't check:** whether an argument is right, or whether a source is right. It only shows that the essay says what its sources say. The author of the essay also wrote the checks.

## Run it

Needs Python 3.12 or later, Git, and the [GitHub CLI](https://cli.github.com/) for the upstream check. No packages to install.

```sh
mkdir work && cd work
for r in essays exogenous-mcp chronicle gatekeeper-mcp agent-ops-workbench incident-room AI-Portfolio-2027; do
  git clone https://github.com/rubenjohnmendoza-dev/$r
done
cd essays
python scripts/build.py --check      # numbers, tables and pages
python scripts/upstream.py --check   # cited upstream pages, needs `gh auth login`
python scripts/plain_git_merge.py    # what plain Git leaves behind after a failed merge
```

To change the essay, edit `source.md` and run `python scripts/build.py`. The pages are made from it. They use no scripts, trackers or outside requests.

I built this with Claude Code. I directed the work, set the limits and approved each step.
