# OccultBus Security Policy

## Credential handling

- Never place API keys, OAuth tokens, passwords, or `.env` contents in this repository.
- Solomon’s Keys records may name environment variables and provider routes, but must never contain a secret value.
- Runtime verification output must contain only status, provider, model, and error category—not a credential or request header.

## Provider activation

A provider key is eligible only after its credential reference, canonical model route, terms, and behavior have been independently verified. Candidate/unverified keys must remain excluded from live dispatch.

## Reporting a vulnerability

Do not open a public issue with a secret. Contact the repository owner privately with a minimal reproduction and redacted evidence.
