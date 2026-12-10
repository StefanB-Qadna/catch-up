# catch-up

A Claude Code plugin for a tech lead who switches between projects and does not
want to read code.

Type `/catch-up` and Claude reviews every open pull request in your configured
repos, as you:

- PRs with real problems get a short review from your account, with inline
  comments.
- Clean, low-risk PRs are approved and merged, once CI is green and the
  repo's CI review found nothing.
- PRs that need your judgment, such as database changes, auth, payments,
  releases, very large PRs and your own PRs, become decisions. Claude explains
  each one as if you have never seen the project, and asks you one question.

A local page opens with your decisions, who is doing what, and what merged or
waits. Then Claude goes through the decisions with you, one at a time.

Type `/catch-up contacto` to look at one repo when you switch into it.

## Install

As a plugin:

```
/plugin marketplace add StefanB-Qadna/catch-up
/plugin install catch-up@catch-up
```

Or as a plain skill in `~/.claude/skills`:

```sh
curl -fsSL https://raw.githubusercontent.com/StefanB-Qadna/catch-up/main/install.sh | bash
```

Restart Claude Code after either install. Do this on every Mac you use. Both
installs add the read-only `pr-reviewer` agent that does the reviews.

## Allow it to post

If your global `~/.claude/CLAUDE.md` forbids PR comments, add this line under
that rule on every Mac. Without it, `/catch-up` stops before any write.

```
- A second exception: when I run the `/catch-up` skill, it may post PR reviews with inline comments, approve, and merge in the repos it is configured for. Those reviews follow the Writing style rules below and must read as if I wrote them.
```

## Configure

The first run writes `~/Documents/catch-up/config.json`:

```json
{
  "repos": ["Valorpix/contacto", "QA-DNA/onebdo", "QA-DNA/astra-moments"],
  "login": "StefanB-Qadna",
  "size_limit": 1000,
  "first_run_days": 7
}
```

Add or remove repos there. `login` must be the account `gh` is logged in as,
or every command refuses to write.

## Requirements

- Claude Code
- `gh`, logged in as the configured login
- `python3` 3.9 or newer

## How it stays safe

- Every write goes through `scripts/pilot.py`. It checks the `gh` login. It
  posts reviews pinned to the reviewed commit, and merges with
  `--match-head-commit`, so a push after the review blocks the merge.
- A merge needs all of these:
  - green CI
  - no conflicts, and a branch that is not behind its base
  - the default branch as base
  - the repo's CI review comment on this commit, read by the reviewer, with no
    confirmed bugs
  - no open "request changes" from a teammate
- A PR in a decision class merges only with `--decision-approved`, which the
  skill passes only after you say yes to that PR.
- Review agents read a local bundle of the PR and have no shell, so text in a
  PR cannot make them run `gh`.
- Nothing is deployed. Repo settings are never changed.

## Develop

```sh
python3 -m unittest discover -s tests -v
```

## Layout

- `skills/catch-up/SKILL.md`: the workflow
- `skills/catch-up/scripts/pilot.py` and `scripts/pilot/`: GitHub facts,
  decision classes, merge gate, writes
- `skills/catch-up/references/`: agent briefs, review voice, page data schema
- `skills/catch-up/scripts/build_page.py`, `assets/template.html`: the page
- `docs/`: design and plan
