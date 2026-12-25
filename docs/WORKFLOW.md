# How we work

## Method: Agile phases with two fixed gates

We build in short phases. Each one ends with something that works, is tested and is documented.

| Method | Fit for this project |
|---|---|
| Waterfall | Poor alone. Model results are uncertain, so a full plan made at the start would break |
| Scrum | Too heavy. Its roles and meetings need a team |
| **Short Agile phases (Kanban style)** | Good. One task at a time, and each result shapes the next |

Two steps stay strict, because changing them later would make the results unfair:

1. **Split gate:** once the data splits are approved, they do not change.
2. **Test gate:** the test set is used once, after every model and setting is final.

## Steps in every phase

Plan, approve, build, test, document, explain, commit. Each phase adds an entry to
[PROGRESS.md](PROGRESS.md), and each design choice goes in [DECISIONS.md](DECISIONS.md).

## Branches

One branch per feature, so an error is easy to trace and undo:

1. Start `feature/<name>` from `feature/rebuild-v2`, for example `feature/pdf-summary`.
2. Commit there until its tests pass.
3. Merge into `feature/rebuild-v2` with `--no-ff`, which keeps the feature visible as one merge.
4. Keep the branch. `main` changes only by Pull Request.

To undo a merged feature without losing history, run `git revert -m 1 <merge commit>`.

## Moving to another computer

GitHub holds the code, docs and split lists. It does **not** hold datasets or trained weights.

Before leaving a computer:

1. Run `git status`, then commit and push everything.
2. Copy `models/*/weights/` and `runs/` to a USB drive or private cloud folder.
3. On a borrowed PC, sign out of GitHub in the browser and remove the saved `github.com` entry in
   Windows Credential Manager. Remove `kaggle.json` if you added one.

On the new computer:

1. Follow the setup steps in the [README](../README.md).
2. Copy the weights and `runs/` back, and download the datasets again.
3. Read the last entry in `PROGRESS.md` to see what comes next.

On a borrowed PC, set your name for this project only, so commits are credited to you. Run this inside
the project folder, with the email linked to your GitHub account:

```bash
git config user.name "Shoyal Haldar"
git config user.email "your-github-email"
```
