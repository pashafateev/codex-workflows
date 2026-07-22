# Codex workflows

Reusable GitHub Actions workflows for automatic Codex pull-request reviews.

## Available workflows

- `codex-review.yml` reviews non-draft, same-repository pull requests and trusted `/codex review` commands. It uploads the final message as a short-lived artifact.
- `codex-review-feedback.yml` runs after the review workflow and posts that artifact as a pull-request comment.

The split keeps the review job read-only while granting write access only to the feedback job that runs from the caller repository's default branch.

## Caller setup

Create `.github/workflows/codex-review.yml` in the caller repository:

```yaml
name: Codex review

on:
  pull_request:
    types: [opened, synchronize, ready_for_review, reopened]
  issue_comment:
    types: [created]

jobs:
  codex:
    permissions:
      contents: read
      pull-requests: read
    uses: pashafateev/codex-workflows/.github/workflows/codex-review.yml@2e17d40cd2716d8bf41d1ccef292de74e6b63511 # v1.0.0
    with:
      fallback_model: ${{ vars.CODEX_REVIEW_FALLBACK_MODEL }}
    secrets:
      OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

Create `.github/workflows/codex-review-feedback.yml`:

```yaml
name: Codex review feedback

on:
  workflow_run:
    workflows: ["Codex review"]
    types: [completed]

jobs:
  post_feedback:
    permissions:
      actions: read
      issues: write
      pull-requests: write
    uses: pashafateev/codex-workflows/.github/workflows/codex-review-feedback.yml@2e17d40cd2716d8bf41d1ccef292de74e6b63511 # v1.0.0
```

Add repository-specific `paths-ignore` entries to the `pull_request` trigger when needed.

## Required configuration

Each caller repository must define:

- Actions secret `OPENAI_API_KEY`
- Actions variable `CODEX_REVIEW_FALLBACK_MODEL` (recommended; currently `gpt-5.5`)

Secrets remain scoped to the caller repository and are passed explicitly to the reusable workflow.
The review job fails visibly when `OPENAI_API_KEY` is missing instead of
reporting a successful review without running Codex.

## Versioning

Release tags such as `v1.0.0` are immutable. Callers pin the full audited commit SHA and retain the release tag in a comment for readability. Update callers through normal pull requests when a new release is published.
