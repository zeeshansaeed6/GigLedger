# Contributing

## Rules
- **Never push to `main`.** Every change, even a typo, goes through a branch and a pull request.
- Branch from the latest `main`: `<type>/<area>-<short-description>`, e.g. `feat/ai-screenshot-extraction`.
  - Types: feat, fix, chore, docs, test, refactor
  - Areas: core, mobile, ai, portal, db, ci, docs
- Commit messages use Conventional Commits: `feat(ai): add screenshot extraction endpoint`.
- Keep PRs small (about 400 changed lines or fewer, one purpose). Open a Draft PR early for big work.
- Fill the PR template and link the issue (`Closes #12`).
- CI must be green before review. Fix review comments with more commits on the same branch.
- Before opening a PR: `git fetch origin && git rebase origin/main`.
- Zeeshan merges with "Squash and merge"; the author then deletes the branch.

## Review checklist
Scope, contract (`docs/openapi.yaml` and DB views updated), safety (authorization, validation, no secrets or content in logs), tests, readability.

## Secrets
Commit only `.env.example`. If a secret is committed by mistake, tell Zeeshan at once and rotate it; deleting the commit is not enough.

## Database
Only the owner of a schema changes it. Need a change in someone else's schema? Open an issue labelled `schema-change`.
