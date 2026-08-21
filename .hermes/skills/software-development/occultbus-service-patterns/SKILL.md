# OccultBus Service Patterns

Use this skill when building full-stack local services with Card/Key/RAG/Memory routing and token optimization.

## Description

Patterns and techniques discovered during the OccultBus full-stack service development. Covers layered architecture, 99% token reduction strategies, and Windows service deployment.

## Core Architecture

**Card-Key-RAG-Memory Layered Architecture:**
- **Cards**: Tarot agent personas (loaded from deck.json)
- **Keys**: Provider credential handles (loaded from solomons_keys.json, never expose raw values)
- **RAG**: SQLite FTS5 retrieval with configurable token budget
- **Memory**: Session persistence with TTL and summarization
- **Token Optimization**: Multi-layer cache, compression, deduplication, budget enforcement

**Key Principle**: Dynamic Card/Key selection per prompt, no static pairings. Tarot cards are agent personas; Keys are provider handles.

## 99% Token Reduction Strategy

### Cache Layer (99% on hits)
- SQLite key-value cache with SHA256 prompt hashing
- Serves exact duplicate queries without re-processing
- Hit rate determines real-world savings

### Compression Layer (~45% typical)
- Line deduplication (remove duplicate messages)
- Whitespace normalization (collapse multiple spaces)
- Redundant phrase removal

### Budget Layer (~35% typical)
- Context pruning to max_tokens limit
- RAG item budget enforcement (default 800 chars)
- Only includes relevant context

### Deduplication Layer (~20% typical)
- Remove duplicate phrases within prompt
- Collapse repeated content

## FastAPI Service Structure

**Core Endpoints:**
| Endpoint | Purpose |
|----------|---------|
| `GET /health` | Health check (status: ok) |
| `GET /v1/models` | List available models |
| `POST /v1/chat/completions` | OpenAI-compatible chat with routing |
| `GET /occult/cards` | Tarot card registry |
| `GET /occult/keys` | Key handles (no secrets) |
| `GET /occult/rag/stats` | RAG database statistics |
| `GET /occult/memory/search` | Memory store queries |
| `GET /occult/metrics` | Token savings metrics |
| `POST /occult/plan` | Generate routing plan |
| `POST /occult/benchmark` | Token savings benchmark |

**Response Pattern:**
```json
{
  "usage": {
    "prompt_tokens": N,
    "completion_tokens": M,
    "total_tokens": N+M,
    "tokens_saved_estimate": X,
    "cache_saved_tokens": X (for cache hits)
  }
}
```

## Windows Service Installation Pattern

**PowerShell Installer (scripts/install_service.ps1):**
```powershell
$serviceName = "OccultRouter"
$pythonPath = (Get-Command python).Source
$scriptPath = "C:\path\to\occult_bus\service\main.py"

# Use Task Scheduler (works without admin rights for some actions)
$action = New-ScheduledTaskAction -Execute $pythonPath -Argument "-m occult_bus.service.main"
$trigger = New-ScheduledTaskTrigger -AtStartup
Register-ScheduledTask -TaskName $serviceName -Action $action -Trigger $trigger
```

**PyInstaller Spec:**
```python
a = Analysis(["-m", "occult_bus.service.main"], ...)
exe = EXE(pyz, a.scripts, ...)  # console=False for service mode
```

## Security Model

- Never expose raw API keys (only reference handles)
- Bind only to localhost (127.0.0.1, never 0.0.0.0)
- Optional Bearer token authentication
- Secrets stored in environment variables, referenced by keys manifest

## GitHub Integration Strategy

For 27+ GitHub sources:
- Create integration manifest (`integrations/github_sources.json`)
- Prioritize by role: `provider_adapter` > `cache_design` > `compression` > `rag_pipeline` > `hermes_integration`
- Integration modes: `optional_dependency` (integrate), `adapter` (wrap), `design_reference` (learn from), `skip` (ignore)

## Verification Checklist

Before claiming service complete:
- [ ] Package imports succeed (`python -c "import occult_bus"`)
- [ ] Service starts (`python -m occult_bus.service.main --help`)
- [ ] Health endpoint responds (`curl http://127.0.0.1:8787/health`)
- [ ] At least one functional endpoint works
- [ ] Tests pass or manual verification documented
- [ ] Install/start scripts exist and are validated
- [ ] `git status --short` reviewed for all changes

## Pitfalls to Avoid

1. **Plan-Mode Drift**: When user invokes `/plan`, save and STOP. Do not implement in the same turn.
2. **Premature Completion Claims**: Never say service is "complete" without verification. Use "implemented but not yet validated" or "MVP files created, validation pending."
3. **Repeated Tool Calls**: Avoid re-reading unchanged files or retrying invalid tool names. Inspect repo state once.
4. **GitHub Vendor Bloat**: Don't vendor all 27 repos. Use adapter pattern and integration manifests.
5. **Absolute Performance Claims**: Use "target 99%" or "cache-hit scenario 99%" rather than definitive claims.

## Related Files

- `references/session-pitfalls.md` - Session-specific pitfalls and lessons learned
- `occult_bus/service/app.py` - Main FastAPI service implementation
- `occult_bus/service/config.py` - Configuration module
- `integrations/github_sources.json` - GitHub integration manifest
- `.hermes/plans/2026-08-21_143000-occult-router-implementation.md` - Original implementation plan

## Quick Start

```bash
# Install (if done)
# scripts/install_service.ps1

# Run manually
cd /c/Users/Hermes/Documents/Tarot-Router
python -m occult_bus.service.main --port 8787

# Test endpoints
curl http://127.0.0.1:8787/health
curl http://127.0.0.1:8787/v1/models
curl -X POST http://127.0.0.1:8787/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"occultbus","messages":[{"role":"user","content":"hello"}]}'
```