"""python scripts/plain_git_merge.py

Shows what plain Git leaves behind when a fast-forward merge fails at its last step, moving the branch.
There is no MCP server here. A lock file on the branch makes that step fail every time, so no race is needed.
Exits with an error if Git behaves differently from what the essay says.
"""
import os, subprocess, tempfile
from pathlib import Path

WHO = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "t"), ("EMAIL", "t@example.invalid"))}
ENV = {**os.environ, **WHO, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C"}


def main():
    with tempfile.TemporaryDirectory() as folder:
        repo = Path(folder)

        def git(*args, ok=True):
            p = subprocess.run(["git", *args], cwd=repo, env=ENV, capture_output=True, text=True)
            assert not ok or p.returncode == 0, p.stderr
            return p

        git("init", "-q", "-b", "main")
        (repo / "a.txt").write_text("one\n")
        git("add", "."); git("commit", "-qm", "start")
        git("checkout", "-qb", "side")
        (repo / "side.txt").write_text("side\n")
        git("add", "."); git("commit", "-qm", "work on side")
        git("checkout", "-q", "main")
        before = git("rev-parse", "main").stdout
        lock = repo / ".git/refs/heads/main.lock"
        lock.touch()
        merge = git("merge", "side", ok=False)
        lock.unlink()
        status = git("status", "--short").stdout.strip()
        print(git("--version").stdout.strip())
        print(f"git merge: exit code {merge.returncode}: {(merge.stderr.strip() or merge.stdout.strip()).splitlines()[0].split(': Unable')[0]}")
        print(f"branch moved: {git('rev-parse', 'main').stdout != before}\nleft behind: {status}")
        assert merge.returncode != 0 and git("rev-parse", "main").stdout == before
        assert status == "A  side.txt", status
        assert "unchanged" not in merge.stdout + merge.stderr


if __name__ == "__main__":
    main()
