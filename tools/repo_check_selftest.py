#!/usr/bin/env python3
"""Self-test for tools/repo_check.py.

Builds small throwaway git repositories in a temporary directory and checks
that repo_check.py passes where it should and fails where it should. Run it
whenever repo_check.py changes, and once per campaign as a sanity check:

    python3 tools/repo_check_selftest.py

It needs only python3 and git. Exit code 0 means every scenario behaved as
expected.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "repo_check.py")
AUTHOR = ["-c", "user.name=Humberto Brandão", "-c", "user.email=humberto.brandao@gmail.com"]

MINIMAL_README = "# opera-formulations\n\nExact decision methods for the third OPERA article.\n"
MINIMAL_LICENSE = "MIT License\n\nCopyright (c) 2026 Humberto Brandão\n"
MINIMAL_GITIGNORE = "data/raw/\nmodels/\nregisters/\n.env\n*.lic\n__pycache__/\n"
CAMPAIGN_MD = """# Campaign A: phase 0 measures of the counting-region bounds

## What this code does

Builds the B, P and R instances and measures the counting-region bounds.

## Hypotheses and studies

HP and HA1 on the development bases.

## How to run

    docker compose run campaign-a

## Conclusions

Pending: campaign not executed yet.
"""


def sh(cwd, *args):
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)


def git(cwd, *args, author=True):
    cmd = ["git"] + (AUTHOR if author else []) + list(args)
    r = sh(cwd, *cmd)
    if r.returncode != 0:
        raise RuntimeError(" ".join(cmd) + "\n" + r.stderr)
    return r.stdout


def write(root, rel, content):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def make_repo(tmp, name):
    root = os.path.join(tmp, name)
    os.makedirs(root)
    git(root, "init", "-q", "-b", "main")
    write(root, "README.md", MINIMAL_README)
    write(root, "LICENSE", MINIMAL_LICENSE)
    write(root, ".gitignore", MINIMAL_GITIGNORE)
    os.makedirs(os.path.join(root, "tools"))
    shutil.copy(CHECKER, os.path.join(root, "tools", "repo_check.py"))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "repo: add initial structure")
    return root


def run_checker(root, stage):
    r = sh(root, sys.executable, "tools/repo_check.py", "--stage", stage)
    return r.returncode, r.stdout


def expect(results, label, code, stdout, should_pass, must_contain=None):
    ok = (code == 0) == should_pass
    if must_contain and must_contain not in stdout:
        ok = False
    results.append((label, ok))
    print(("ok   " if ok else "BAD  ") + label)
    if not ok:
        print(stdout)


def add_results(root, run_id="run0001", good=True, conflict=False):
    """Write a minimal plan 009 registry: queries, runs and truth events."""
    queries = [
        {"query_id": "q%d" % k, "versao": 1, "hash_instancia": "a" * 64, "base": "german",
         "papel_base": "desenvolvimento", "semente_celula": 0, "representacao": "P", "D": 1000, "m": 20,
         "a": 5, "b": 1, "margem": "1/100", "K": 100 + k, "classe_inicial": "aberta"} for k in range(2)]
    write(root, "results/queries.jsonl", "".join(json.dumps(q) + "\n" for q in queries))
    qhash = hashlib.sha256(open(os.path.join(root, "results/queries.jsonl"), "rb").read()).hexdigest()
    commit = git(root, "rev-parse", "HEAD").strip()
    runs_path = os.path.join(root, "results/runs.jsonl")
    previous = open(runs_path).read() if os.path.exists(runs_path) else ""
    run = {"run_id": run_id, "query_id": "q0", "hash_consultas": qhash if good else "c" * 64,
           "metodo": "D-sub", "semente": 0, "veredito": "NO-GO", "garantia": "prova_conferida",
           "commit": commit, "imagem": {"name": "opera-formulations:highs", "digest": "sha256:" + "b" * 64}}
    write(root, "results/runs.jsonl", previous + json.dumps(run) + "\n")
    truth = [{"query_id": "q0", "evento": "GO" if conflict else "NO-GO", "origem": run_id}]
    write(root, "results/truth_events.jsonl", "".join(json.dumps(t) + "\n" for t in truth))


def main():
    results = []
    tmp = tempfile.mkdtemp(prefix="repo_check_selftest_")
    try:
        # 1. Clean repository passes stage repo.
        root = make_repo(tmp, "clean")
        code, out = run_checker(root, "repo")
        expect(results, "clean repo passes stage repo", code, out, True)

        # 2. Commit by another author fails.
        root = make_repo(tmp, "author")
        write(root, "note.md", "A note.\n")
        git(root, "add", "-A", author=False)
        r = sh(root, "git", "-c", "user.name=Someone", "-c", "user.email=someone@example.com",
               "commit", "-q", "-m", "docs: add note")
        assert r.returncode == 0, r.stderr
        code, out = run_checker(root, "repo")
        expect(results, "foreign author fails", code, out, False, "commit author not allowed")

        # 3. Commit subject without scope fails.
        root = make_repo(tmp, "subject")
        write(root, "note.md", "A note.\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "Added a note")
        code, out = run_checker(root, "repo")
        expect(results, "bad commit subject fails", code, out, False, "commit subject")

        # 4. AI assistant mentioned in a file fails.
        root = make_repo(tmp, "mention")
        write(root, "src/util.py", "# Written with help from Cla" + "ude.\nx = 1\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "src: add util")
        code, out = run_checker(root, "repo")
        expect(results, "AI mention in file fails", code, out, False, "AI assistant mentioned in file")

        # 5. AI assistant mentioned in a commit trailer fails.
        root = make_repo(tmp, "trailer")
        write(root, "note.md", "A note.\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "docs: add note\n\nCo-Authored" + "-By: Someone <x@y.z>")
        code, out = run_checker(root, "repo")
        expect(results, "AI trailer in commit fails", code, out, False, "AI assistant mentioned in commit")

        # 6. Portuguese text fails; the author's name with diacritics does not.
        root = make_repo(tmp, "portuguese")
        write(root, "src/a.py", "# Esta função calcula o limite.\nx = 1\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "src: add module")
        code, out = run_checker(root, "repo")
        expect(results, "Portuguese comment fails", code, out, False, "Portuguese text found")
        root = make_repo(tmp, "name-ok")
        write(root, "AUTHORS.md", "Humberto Brandão, Assucena Lopes and Ricardo Cerri.\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "docs: add authors")
        code, out = run_checker(root, "repo")
        expect(results, "author name with diacritics passes", code, out, True)

        # 7. Secret pattern fails.
        root = make_repo(tmp, "secret")
        write(root, ".env.example", "TOKEN=github" + "_pat_" + "A" * 30 + "\n")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "infra: add env example")
        code, out = run_checker(root, "repo")
        expect(results, "secret pattern fails", code, out, False, "secret pattern")

        # 8. Forbidden branch name fails; campaign branch passes.
        root = make_repo(tmp, "branch")
        git(root, "checkout", "-q", "-b", "feature/foo")
        code, out = run_checker(root, "repo")
        expect(results, "forbidden branch name fails", code, out, False, "branch name not allowed")
        git(root, "checkout", "-q", "-b", "campaign-a")
        code, out = run_checker(root, "repo")
        expect(results, "campaign branch name passes", code, out, True)

        # 9. Stage branch: missing CAMPAIGN.md fails; valid one passes.
        code, out = run_checker(root, "branch")
        expect(results, "missing CAMPAIGN.md fails", code, out, False, "CAMPAIGN.md missing")
        write(root, "CAMPAIGN.md", CAMPAIGN_MD)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "campaign-a: add campaign description")
        code, out = run_checker(root, "branch")
        expect(results, "valid CAMPAIGN.md passes stage branch", code, out, True)

        # 10. Article section reference fails; plan section reference passes.
        write(root, "CAMPAIGN.md", CAMPAIGN_MD.replace("development bases.", "development bases, see Section 4.2 of the article."))
        code, out = run_checker(root, "branch")
        expect(results, "article section reference fails", code, out, False, "article section number")
        write(root, "CAMPAIGN.md", CAMPAIGN_MD.replace("development bases.", "development bases, as in plan 009 Section 10.2."))
        code, out = run_checker(root, "branch")
        expect(results, "plan section reference passes", code, out, True)

        # 11. No hypothesis identifier fails.
        write(root, "CAMPAIGN.md", CAMPAIGN_MD.replace("HP and HA1 on the development bases.", "Several questions."))
        code, out = run_checker(root, "branch")
        expect(results, "no hypothesis identifier fails", code, out, False, "names no hypothesis")

        # 12. Stage results: placeholder still present fails.
        write(root, "CAMPAIGN.md", CAMPAIGN_MD)
        git(root, "add", "-A")
        git(root, "commit", "-q", "--allow-empty", "-m", "campaign-a: restore campaign description")
        add_results(root)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "campaign-a: add results of run0001")
        code, out = run_checker(root, "results")
        expect(results, "placeholder after execution fails", code, out, False, "still hold the placeholder")

        # 13. Written conclusions, manifest valid, committed, but not pushed fails.
        conclusions = " ".join(["word"] * 60)
        write(root, "CAMPAIGN.md", CAMPAIGN_MD.replace("Pending: campaign not executed yet.", conclusions))
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "campaign-a: write conclusions")
        code, out = run_checker(root, "results")
        expect(results, "unpushed branch fails", code, out, False, "no upstream")

        # 14. Pushed to a bare remote passes.
        remote = os.path.join(tmp, "remote.git")
        git(tmp, "init", "-q", "--bare", remote)
        git(root, "remote", "add", "origin", remote)
        git(root, "push", "-q", "-u", "origin", "campaign-a")
        code, out = run_checker(root, "results")
        expect(results, "complete results branch passes", code, out, True, "runs.jsonl verified")

        # 15. A run citing a query registry that does not exist fails.
        add_results(root, run_id="run0002", good=False)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "campaign-a: cite a missing registry on purpose")
        git(root, "push", "-q")
        code, out = run_checker(root, "results")
        expect(results, "run with unknown registry hash fails", code, out, False, "matches no queries file")

        # 16. A query with both GO and NO-GO fails (correctness gate).
        root2 = make_repo(tmp, "conflict")
        git(root2, "checkout", "-q", "-b", "campaign-b")
        write(root2, "CAMPAIGN.md", CAMPAIGN_MD.replace("Pending: campaign not executed yet.", " ".join(["word"] * 60)))
        add_results(root2, conflict=True)
        git(root2, "add", "-A")
        git(root2, "commit", "-q", "-m", "campaign-b: add conflicting results on purpose")
        code, out = run_checker(root2, "results")
        expect(results, "GO against NO-GO conflict fails", code, out, False, "conflict: query q0")

        # 17. Uncommitted results fail.
        add_results(root, run_id="run0003", good=True)
        code, out = run_checker(root, "results")
        expect(results, "uncommitted results fail", code, out, False, "uncommitted changes")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    bad = [l for l, ok in results if not ok]
    print("selftest: %d scenarios, %d failed" % (len(results), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
