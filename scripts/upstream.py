"""python scripts/upstream.py [--check]

Checks the public pages that the essay cites, and writes sources/upstream.json. With --check it writes nothing.

Needs the network and `gh`, signed in or with GH_TOKEN. Only reads. build.py uses the saved record, so the build works offline.
Each entry says what must be on the page. The script fails if a page no longer says it.
"""
import datetime, json, subprocess, sys
from pathlib import Path

REPO = "modelcontextprotocol/servers"
WEB = f"https://github.com/{REPO}"
# page: (what must be true of its state, texts that must be on it)
ISSUES = {
    5856: ("completed", ["two concurrent `edit_file` calls on one file both return success", "macOS 26.6"]),
    5902: ("merged", ["queues calls per path", "losing call returned an error: 12; one edit lost, both succeeded: 8"]),
    5903: ("completed", ["one edit can still be lost", "No cross-process lock will be built."]),
    5920: ("merged", ["separate server processes do not coordinate their edits"]),
    5755: ("not_planned", ["does not defend against an untrusted process writing to the repository's working tree", "Closing as not planned under the git server's new threat model (#5839)"]),
    5839: ("completed", ["The repository is trusted the way git trusts it"]),
    3573: ("completed", ["`destructiveHint: false`, `idempotentHint: true`"]),
    3589: ("merged", ["All 12 git tool annotations are semantically correct"]),
    6061: ("merged", ["GitPython's `Commit.create_from_tree` still writes the commit and moves the branch"]),
    # None: the state may change, and the essay doesn't state it
    6065: (None, ["28 were fine, **8 lost a commit, 3 undid one**", "My control run with plain git lost none.", "| `v2/main` at ab11fd6 | Windows | 40 | 9 | 0 |"]),
    4797: ("completed", ["two server processes sharing MEMORY_FILE_PATH silently discard each other's writes"]),
}
RELEASES = {
    "v2.7.0": ["| `mcp-server-git` | `2026.12.5` | PyPI | **published** |"],
    "v2.8.0": ["The repository is now trusted, as Git trusts it", "| `@modelcontextprotocol/server-filesystem` | `2.4.3` | npm | **published** |", "/pull/5902"],
    "v2.10.0": ["| `@modelcontextprotocol/server-filesystem` | `2.6.0` | npm | **published** |", "| `mcp-server-git` | `2026.12.25` | PyPI | **published** |"],
}


def api(path, *more):
    return json.loads(subprocess.run(["gh", "api", f"repos/{REPO}/{path}", *more], capture_output=True, check=True).stdout.decode("utf8"))


def main():
    out = {}
    for n, (state, needles) in ISSUES.items():
        i = api(f"issues/{n}")
        pull = bool(i.get("pull_request"))
        found = "merged" if pull and i["pull_request"]["merged_at"] else i["state_reason"] or i["state"]
        text = "\n".join([i["title"], i["body"] or "", *[c["body"] for c in api(f"issues/{n}/comments?per_page=100")], *([r["body"] or "" for r in api(f"pulls/{n}/reviews")] if pull else [])])
        assert state in (None, found), f"#{n} is {found}, not {state}"
        for needle in needles:
            assert needle in text, f"#{n} doesn't say: {needle}"
        out[f"{WEB}/{'pull' if pull else 'issues'}/{n}"] = {"title": i["title"], "status": found, "date": (i["closed_at"] or i["created_at"])[:10], "says": needles}
    for tag, needles in RELEASES.items():
        r = api(f"releases/tags/{tag}")
        for needle in needles:
            assert needle in r["body"], f"{tag} doesn't say: {needle}"
        entry = out[f"{WEB}/releases/tag/{tag}"] = {"title": r["name"] or tag, "status": "released", "date": r["published_at"][:10], "says": needles}
        if tag == "v2.7.0":
            part = r["body"].split("### mcp-server-git 2026.12.5")[1].split("\n### ")[0]
            entry["git_advisories"] = part.count("\n| [GHSA-")
    if "--check" in sys.argv:
        saved = json.loads((Path(__file__).resolve().parents[1] / "sources/upstream.json").read_text(encoding="utf8"))["pages"]
        assert {u: p["says"] for u, p in saved.items()} == {u: p["says"] for u, p in out.items()}, "sources/upstream.json has other pages or texts"
        print(f"{len(out)} public pages still say what the essay needs")
        return
    path = Path(__file__).resolve().parents[1] / "sources/upstream.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"checked": datetime.date.today().isoformat(), "pages": out}, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    print(f"{len(out)} public pages say what the essay needs")


if __name__ == "__main__":
    main()
