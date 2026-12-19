# Security Policy

theai is a public repo. Its main project, the PR reviewer, runs as a reusable GitHub Actions
workflow in other repos, with those repos' secrets and an Azure identity. Most of the risk is
in how that workflow is triggered and what it can reach.

## Supported versions

Only the latest `v1` tag and `main` get security fixes.

## Reporting a vulnerability

Please **don't** open a public issue. Report it privately through
[GitHub Security Advisories](https://github.com/thekyria/theai/security/advisories/new).
Examples: a way to trigger the reviewer from an untrusted comment or fork, to make it run PR
code, or to leak a token or Azure access. Include steps to reproduce and the impact you
expect. This is a one-person project, so a reply can take a couple of weeks.

## Security measures

- **No keys.** Azure access is OIDC only (federated credentials, `DefaultAzureCredential`).
  Foundry API keys are turned off in Terraform (`local_auth_enabled = false`).
- **Trigger gating.** A `@pr-reviewer` comment only runs the review when its author is an
  owner, member or collaborator. The calling workflow checks this, and `pr-review.yml` checks it again.
- **PR code is never run.** The workflow reads the diff through the GitHub API and checks out
  only this repo's reviewer code. A caller's `models-config` is read from the PR's base branch.
- **Least privilege.** The workflow token has `contents: read`, `pull-requests: write` and
  `id-token: write`. Actions are pinned to commit SHAs and updated by Dependabot.
- **Untrusted model input and output.** Prompts tell models to treat the diff as data. Model
  output is escaped before posting, so it can't @-mention anyone or re-trigger the reviewer.
- **Secrets stay out of the repo.** `.env`, `*.tfvars`, `backend.hcl` and Terraform state are
  git-ignored. [gitleaks](https://github.com/gitleaks/gitleaks) scans in CI every commit that a
  push to `main` or a pull request against `main` adds (each merge commit's diff against every
  parent included) and, weekly, the full history, and also runs locally as a pre-commit hook.
  Findings from pull request and full-history scans appear, redacted, in the Security tab.
- CI rejects tracked binary files.
