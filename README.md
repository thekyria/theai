# theai

AI-related projects. Each lives in its own folder.

| Folder | What it is |
| --- | --- |
| [`reviewer/`](reviewer/) | Multi-model PR reviewer, run as a reusable GitHub Actions workflow |

---

## reviewer: multi-model PR review

Sends a pull request's diff to several models in Microsoft Foundry, lets them
settle disagreements, and posts one merged review comment on the PR. Later runs
update that same comment.

### How it works

1. **Independent review.** Each model in [`reviewer/models.yaml`](reviewer/models.yaml)
   reviews the diff on its own, in parallel, and returns JSON findings
   (file, line, severity, description).
2. **Targeted second round.** Findings at the same place are grouped. Where
   models disagree (one did not raise it, or the severities differ), those models
   see the others' reasoning and answer once: agree or disagree, with a reason.
   `debate_rounds` caps this at 0, 1 or 2 rounds.
3. **Consolidation.** A judge model (Claude by default) merges the results,
   shows how many models backed each finding, and lists disagreements it could not
   settle. If the judge fails, a plain merge is used and the comment says so.

Models are called through Foundry with `DefaultAzureCredential`: the Responses
API (`azure-ai-projects`, `project.get_openai_client()`) for most models, and
the Anthropic Messages endpoint for Claude. There are no API keys.

The PR's code is never checked out or run. The workflow reads the diff through
the GitHub API and checks out only this repo's reviewer code.

### When it runs

- On `pull_request` (`opened`, `synchronize`), unless the PR has the `skip-review` label.
- When an owner, member or collaborator comments `@pr-reviewer` on a PR. This also
  works on a PR that has the skip label.
- Fork PRs are skipped on push, because GitHub gives them no secrets or OIDC token.
  A maintainer can still review one by commenting `@pr-reviewer`, because the
  comment trigger runs in the base repo.

### Use it from another repo

Add `.github/workflows/pr-review.yml` to the calling repo:

```yaml
name: pr-review

on:
  pull_request:
    types: [opened, synchronize]
  issue_comment:
    types: [created]

permissions:
  contents: read
  pull-requests: write
  id-token: write   # needed for the Azure OIDC login

jobs:
  review:
    if: >
      github.event_name == 'pull_request' ||
      (github.event.issue.pull_request &&
       contains(github.event.comment.body, '@pr-reviewer') &&
       contains(fromJSON('["OWNER","MEMBER","COLLABORATOR"]'), github.event.comment.author_association))
    uses: thekyria/theai/.github/workflows/pr-review.yml@v1
    with:
      reviewer-ref: v1              # keep equal to the tag above
      # models-config: .github/pr-reviewer-models.yaml   # optional, same shape as reviewer/models.yaml
      # ignore-paths: "*.lock,docs/**"                    # optional, replaces the default list
      # skip-label: skip-review                           # optional
    secrets: inherit
```

The `author_association` check must stay: a comment trigger runs with the repo's
secrets. The reusable workflow checks it again.

Inputs:

| Input | Default | Meaning |
| --- | --- | --- |
| `reviewer-ref` | `v1` | Ref of this repo to run the reviewer code from |
| `models-config` | none | Path in the calling repo to a replacement `models.yaml`. Read from the PR's base branch, so a PR cannot change it for itself |
| `ignore-paths` | lockfiles, `*.min.js`, `*.svg`, `*.snap` | Comma-separated globs left out of the review |
| `skip-label` | `skip-review` | Label that skips the automatic review |

### Setup checklist

None of this exists yet. Steps 1 and 2 can be done with the Terraform in
[`reviewer/infra/`](reviewer/infra/), which also prints the commands for step 3.
The manual steps are below for reference. The workflow only references the results.

**1. Foundry project and deployments**

- [ ] Create a Foundry resource and project. Note the project endpoint:
      `https://<resource>.services.ai.azure.com/api/projects/<project>`.
- [ ] Deploy each model in `reviewer/models.yaml` and set its `deployment` to the
      deployment name you chose. The names in the file are placeholders.
- [ ] Set `api: anthropic` for Claude deployments, `api: responses` for the others.
      The API type for Astra 6.3 and Neon still needs confirming.

**2. Identity for GitHub Actions (OIDC, no secrets)**

- [ ] Create an Entra app registration (or a user-assigned managed identity).
- [ ] Give it the **Azure AI User** role on the Foundry project (or resource).
- [ ] Add federated credentials (issuer `https://token.actions.githubusercontent.com`,
      audience `api://AzureADTokenExchange`) for **each calling repo**. The token's
      `sub` claim describes the caller's run, not this repo, so the subjects are:
  - `repo:<owner>/<repo>:pull_request` for the PR trigger
  - `repo:<owner>/<repo>:ref:refs/heads/<default-branch>` for the comment trigger,
    which runs on the default branch

  If a login fails, the `azure/login` error shows the exact subject it received.
  Add that one.

**3. GitHub secrets, in each calling repo or its organization**

- [ ] `AZURE_CLIENT_ID`: client ID of the app registration or managed identity
- [ ] `AZURE_TENANT_ID`
- [ ] `FOUNDRY_PROJECT_ENDPOINT`

None of these is a key, but keeping them in secrets keeps them out of this public repo.

**4. Release**

- [ ] Tag this repo `v1` once it works, and move the tag for compatible fixes.

### Run it locally

```bash
cd reviewer && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
```

```bash
az login && export FOUNDRY_PROJECT_ENDPOINT=https://<resource>.services.ai.azure.com/api/projects/<project>
```

```bash
git diff main > /tmp/pr.diff && python review.py --diff-file /tmp/pr.diff --print
```

Repo checks (gitleaks, ruff, terraform fmt, actionlint, codespell), once per clone:

```bash
pip install pre-commit && pre-commit install
```

Offline tests (no Azure needed):

```bash
cd reviewer && python -m unittest discover tests
```

### Files

- `reviewer/review.py`: entry point, parallel reviews, disagreement rounds
- `reviewer/consolidate.py`: judge step and comment formatting
- `reviewer/llm.py`: Foundry clients (Responses API and Claude)
- `reviewer/github_api.py`: PR files and the sticky comment
- `reviewer/models.yaml`: default models and limits
- `reviewer/infra/`: Terraform for the Foundry resource, deployments and OIDC identity
- `.github/workflows/pr-review.yml`: the reusable workflow

## Development

See [`AGENTS.md`](AGENTS.md) for conventions and [`SECURITY.md`](SECURITY.md) for reporting issues.
Contribution guidelines come from [thekyria/.github](https://github.com/thekyria/.github).

## License

[MIT](LICENSE)
