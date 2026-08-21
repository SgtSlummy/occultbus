# Publishing OccultBus to GitHub

## Current local state

The project is initialized as a Git repository on branch `main` and has a GitHub Actions CI workflow. The GitHub CLI is not installed/authenticated on this machine, so the repository has not been created or pushed remotely yet.

## Create and publish

After installing and authenticating GitHub CLI:

```bash
cd C:/Users/Hermes/Documents/Tarot-Router
gh auth login
gh repo create occultbus --public --source . --remote origin --push \
  --description "Local RAG-powered dynamic Tarot-agent and LLM-provider router"
```

Use `--private` instead of `--public` if the repository should not be public.

## Release build

```bash
uv build
# Outputs are created under dist/
```

Never add `.env`, OAuth exports, raw API keys, runtime RAG databases, or provider verification reports to a commit or GitHub release.
