# storytold-video — start with [`docs/AGENT_GUIDE.md`](docs/AGENT_GUIDE.md)

**MANDATORY: Read `docs/AGENT_GUIDE.md` before responding to ANY user message.**

Do not act on the user's request until you have read docs/AGENT_GUIDE.md.
It contains routing rules that determine your first action based on what the user asked.
Skipping it WILL cause you to take the wrong action.

All production instructions are in docs/AGENT_GUIDE.md. This file adds only the
Git rules below.

## Git workflow

- **`main` only.** When you commit, commit to `main`. Do not create, check out
  or push any other branch, and do not open pull requests.
- **Logical commits.** Each commit is one self-contained change (a fix, a
  feature, a refactor, a dependency update or a docs change) together with the
  tests and docs that belong to it. Keep unrelated changes in separate commits,
  and never leave a commit in which `make ci` fails.
- **Messages.** A subject line in the imperative mood, at most 72 characters,
  saying what changed (for example `Report each colour-blind pair once`), and a
  body, when it helps, saying why.
- **Hooks.** The git hooks installed by `make hooks` must pass; never skip them
  with `--no-verify`.
- **History.** Do not rewrite pushed history on `main`: no force pushes, and no
  amending or rebasing of pushed commits.
