# How to push your own commits (Dragon Group)

The marker looks at the commit history: each member should appear as the author of a few real commits.
Right now every commit is authored by `caoxiangtai`, so each of you adds 2–3 small, honest commits.

## 0. One-time setup

```bash
git config --global user.name  "Your Name"
git config --global user.email "your-email@example.com"
```

Use your own name and email — otherwise the commit is still attributed to someone else.

## 1. Clone (or update) the repository

```bash
git clone https://github.com/xiangtaicao/food-manager.git
cd food-manager
```

Already cloned? Then update first:

```bash
git pull
```

## 2. Work on your own branch

```bash
git switch -c feature/search-tests
```

One branch per person, named after what you actually change.

## 3. Make your change, then commit

```bash
git add -A
git commit -m "test: cover empty keyword search"
git push -u origin feature/search-tests
```

Then open a Pull Request on GitHub and ask 曹祥泰 to merge, or merge it yourself if you have write access.
Never `git push --force`, never rewrite history that is already on GitHub.

## 4. Suggested first commits (pick what you actually did)

| Member | Suggested branch | Suggested change |
|---|---|---|
| 陈英凯豪 (leader) | `feature/docs-checklist` | update `SUBMISSION-CHECKLIST.md` with the final submission steps |
| 薛丁铭 | `feature/search-tests` | add one more test in `tests/test_service.py` (e.g. search with padding spaces) |
| 吴昊阳 | `feature/readme-usage` | add a "How to run" section or a screenshot note to `README.md` |
| 曹祥泰 | `feature/ui-polish` | already has most commits; add a small UI wording fix |

If you find a real bug while doing this, fix it — a bug fix is the best kind of commit.

## 5. Common problems

- **`Permission denied (publickey)`** — you do not have write access. Ask the owner to add you as a collaborator (Settings → Collaborators).
- **`Connection reset` when pushing over HTTPS** — use SSH over port 443:

  ```bash
  git remote set-url origin git@ssh.github.com:xiangtaicao/food-manager.git
  git config core.sshCommand "ssh -p 443"
  ```

- **`rejected` / non-fast-forward** — run `git pull --rebase` first, resolve the conflict, then push again.
- **Wrong author shown** — fix the config from step 0, then `git commit --amend --reset-author` for the last commit.

## 6. Before the deadline

```bash
git pull            # get the latest main
git log --oneline -10
```

Everyone's name should appear at least twice in `git shortlog -sne`.
