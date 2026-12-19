# AGENTS.md

## Repo overview

`theai` holds AI-related projects, one per top-level folder. The first is `reviewer/`, a
multi-model PR reviewer that runs as a reusable GitHub Actions workflow
(`.github/workflows/pr-review.yml`, which GitHub requires to live at the repo root). Other repos
call it with `uses: thekyria/theai/.github/workflows/pr-review.yml@v1`. The repo is **public**.

## reviewer/

- Plain Python 3.12 with `asyncio`. No LangChain or agent frameworks: the pipeline is a small,
  fixed sequence, so keep it that way unless asked.
- `review.py`: entry point. Runs parallel reviews, groups findings by location (`Cluster`),
  then runs up to `debate_rounds` targeted rounds where models disagree.
- `consolidate.py`: judge call, with a deterministic fallback, and PR comment formatting.
- `llm.py`: Foundry clients. `api: responses` goes through `AIProjectClient.get_openai_client()`;
  `api: anthropic` goes through `AsyncAnthropicFoundry` on `https://<resource>.services.ai.azure.com/anthropic`.
- `github_api.py`: GitHub REST through `httpx`. One sticky comment, found by its HTML marker.
- `models.yaml`: default reviewers and judge. Deployment names are placeholders until the
  Foundry project exists.
- `infra/`: Terraform (`azurerm` + `azuread`) for Foundry, deployments and the OIDC identity.
  It is applied locally, never from CI. State is remote and must never be committed.

## Rules

- **Never commit secrets** or real Azure IDs. `*.tfvars`, `backend.hcl`, `.env` and Terraform
  state are git-ignored; keep it that way. gitleaks runs in CI and as a pre-commit hook. To
  bump it, change `GITLEAKS_VERSION` and `GITLEAKS_SHA256` (from the release's checksums file)
  in `.github/workflows/gitleaks.yml` together with the `rev` in `.pre-commit-config.yaml`.
- **Auth is OIDC only** (`DefaultAzureCredential`). Don't add API keys or client secrets.
- **Keep the comment trigger gated** on `author_association` in OWNER/MEMBER/COLLABORATOR, both
  in the caller example and in `pr-review.yml`.
- **Never check out or run PR code** in `pr-review.yml`. Read the diff through the API.
- Treat the diff, the PR text and model output as untrusted. Model text posted to GitHub goes
  through `_safe()` in `consolidate.py`.
- Pin actions to commit SHAs with a version comment. Dependabot updates them.
- Changes to `pr-review.yml` inputs or behaviour affect every caller: keep them compatible
  within `v1`, and update the caller example in `README.md`.
- No binary files in the repo (CI and pre-commit reject them).

## Checks

From the repo root:

```bash
pre-commit run --all-files
```

```bash
cd reviewer && python -m unittest discover tests
```

```bash
cd reviewer/infra && terraform init -backend=false && terraform validate
```

The tests use a fake model client and need no Azure access. CI (`.github/workflows/ci.yml`)
runs ruff, the tests, `terraform fmt`/`validate` and actionlint.

## Working style

- Don't commit or push unless asked.
- Prefer plain Python and small diffs over new tooling.
- This repo is partly for learning: point out trade-offs rather than treating earlier choices as fixed.
