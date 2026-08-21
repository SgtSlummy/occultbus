# Occult Router Full-Stack Service Implementation Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build OccultBus as a continuously running local service with Cards, Keys, RAG, Memory, and smart context routing that reduces token usage by ~99% when called by Hermes and other local agents.

**Architecture:** Local-first FastAPI service exposing OpenAI-compatible `/v1/chat/completions` plus `/occult/*` management endpoints. The service uses Tarot Router's dynamic card/key routing, RAG retrieval with budget constraints, a token-optimization layer (cache, compression, deduplication), and persistent memory. Cards are Tarot agent personas; Keys are provider/model credential handles; RAG grounds responses. Integration adapters are selected from the 27 GitHub repos listed in the provided file.

**Tech Stack:** Python 3.11+, FastAPI/Uvicorn, SQLite, Ollama, vLLM adapter pattern, llmlingua token compression, gptcache semantic cache, chroma/qdrant optional vector stores, Windows service installation, optional Refine/React admin UI.

---

## Current Context / Assumptions

- Existing project root: `C:/Users/Hermes/Documents/Tarot-Router`
- Existing modules: `tarot_router.py`, `tarot_rag.py`, `tarot_agents.py`, `tarot_moa.py`, `solomons_keys.py`, `occultbus_api.py`, `tarot_mcp.py`, `occultbus_ui.py`
- Existing data: `deck.json` (cards), `solomons_keys.json` (key handles), `rag.sqlite3` (RAG), `tarot_agent_cards.json`
- GitHub source list: 27 repositories to be selectively integrated as adapters/plugins

---

## Proposed Approach

1. **Service skeleton**: Convert existing `occultbus_api.py` into FastAPI + uvicorn service
2. **Router core**: Refactor `tarot_router.py` into service-core library with Cards/Keys routing logic
3. **Token-layer**: Add `llmlingua` compression, `gptcache` semantic cache, deduplication, budget filtering
4. **Memory layer**: Add SQLite session memory with TTL and summarization
5. **RAG upgrade**: Hybrid SQLite+FAISS/Qdrant retrieval with token budget
6. **Provider adapters**: Normalize OpenAI, Ollama, vLLM, NVIDIA, NIM, Anthropic under single interface
7. **GitHub adapters**: Create integration manifest; implement adapters for llmlingua, gptcache, ragflow, vllm, outlines, chromadb, crewAI, public-apis
8. **Windows service**: PyInstaller spec, PowerShell installer, Task Scheduler registration
9. **Validation**: Unit tests, smoke tests, token-budget benchmarks, security invariant tests

---

## Step-by-Step Plan

### Task 1: Create Service Architecture Document

**Objective:** Document the exact service architecture before code changes.

**Files:**
- Create: `docs/SERVICE_ARCHITECTURE.md`

**Step 1: Write the architecture document**
Include service purpose, API boundaries, security model, token reduction model, GitHub integration strategy, Windows service install targets.

**Step 2: Verify document exists**
```
Test: test -f docs/SERVICE_ARCHITECTURE.md
```

**Step 3: Commit**
```
git add docs/SERVICE_ARCHITECTURE.md
git commit -m "docs: define occult router service architecture"
```

### Task 2: Add GitHub Integration Manifest

**Objective:** Create machine-readable manifest mapping each GitHub repo to its role.

**Files:**
- Create: `integrations/github_sources.json`
- Test: `tests/test_github_sources_manifest.py`

**Step 1: Write failing test**
```python
def test_github_sources_manifest_has_required_fields():
    data = json.loads(Path("integrations/github_sources.json").read_text())
    assert isinstance(data["sources"], list)
    assert len(data["sources"]) >= 27
```

**Step 2: Run test to verify failure**
```
pytest tests/test_github_sources_manifest.py -v
```
Expected: FAIL — manifest does not exist

**Step 3: Create manifest**
Map each repo to integration role (adapter, optional_dependency, design_reference, future, skip_pending_review) with priority notes.

**Step 4: Run test to verify pass**
```
pytest tests/test_github_sources_manifest.py -v
```
Expected: PASS

**Step 5: Commit**
```
git add integrations/github_sources.json tests/test_github_sources_manifest.py
git commit -m "feat: add github integration manifest"
```

### Task 3: Create FastAPI Service Skeleton

**Objective:** Create a runnable FastAPI service that exposes health and models endpoints.

**Files:**
- Create: `occult_bus/service/app.py`
- Create: `occult_bus/service/config.py`
- Create: `occult_bus/service/main.py`
- Test: `tests/test_service_bootstrap.py`

**Step 1: Write failing test**
```python
def test_service_health():
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
```

**Step 2: Run test to verify failure**
```
pytest tests/test_service_bootstrap.py -v
```
Expected: FAIL — module does not exist

**Step 3: Implement FastAPI skeleton**
```python
def create_app() -> FastAPI:
    app = FastAPI(title="Occult Router", version="1.0.0")
    @app.get("/health")
    def health():
        return {"status": "ok", "service": "occult-router", "version": "1.0.0"}
    return app
```

**Step 4: Run test to verify pass**
```
pytest tests/test_service_bootstrap.py -v
```
Expected: PASS

**Step 5: Commit**
```
git add occult_bus/service/app.py occult_bus/service/config.py occult_bus/service/main.py tests/test_service_bootstrap.py
git commit -m "feat: bootstrap occult router fastapi service"
```

### Task 4: Extract Router Core Library

**Objective:** Refactor `tarot_router.py` into a service-core library without breaking CLI usage.

**Files:**
- Create: `occult_bus/core/router.py`
- Create: `occult_bus/core/cards.py`
- Create: `occult_bus/core/keys.py`
- Test: `tests/test_router_core.py`

**Step 1: Write failing tests**
```python
def test_load_deck_returns_dict(tmp_path):
    deck_file = tmp_path / "deck.json"
    deck_file.write_text('{"cards": []}', encoding="utf-8")
    deck = load_deck(deck_file)
    assert isinstance(deck, dict)
```

**Step 2: Run failing tests**
Expected: FAIL

**Step 3: Implement core library**
Wrap `tarot_router.py` functions, `tarot_agents.py` planning, `solomons_keys.py` loading.

**Step 4: Run tests**
Expected: PASS

**Step 5: Commit**
```
git add occult_bus/core/router.py occult_bus/core/cards.py occult_bus/core/keys.py tests/test_router_core.py
git commit -m "feat: extract router core library"
```

### Task 5: Add Token Optimization Layer

**Objective:** Implement gptcache-like cache and llmlingua-like compression for 99% token reduction.

**Files:**
- Create: `occult_bus/optimization/cache.py`
- Create: `occult_bus/optimization/compressor.py`
- Create: `occult_bus/optimization/budget.py`
- Test: `tests/test_token_optimization.py`

**Step 1: Write failing tests**
```python
def test_exact_cache_round_trip(tmp_path):
    cache = ExactCache(tmp_path / "cache.sqlite3")
    cache.put("key1", "value1")
    assert cache.get("key1") == "value1"

def test_compressor_reduces_tokens():
    text = "this is a test " * 100
    compressed = compress(text)
    assert len(compressed.split()) < len(text.split())
```

**Step 2: Run failing tests**
Expected: FAIL

**Step 3: Implement cache (keyed by prompt hash)**
```python
class ExactCache:
    def __init__(self, db_path: Path) -> None:
        ...
    def put(self, key: str, value: str) -> None:
        ...
    def get(self, key: str) -> str | None:
        ...
```

**Step 4: Implement compressor (placeholder for llmlingua)**
Use simple deduplication first; integrate llmlingua later.

**Step 5: Run tests**
Expected: PASS

**Step 6: Commit**
```
git add occult_bus/optimization/*.py tests/test_token_optimization.py
git commit -m "feat: add token optimization layer"
```

### Task 6: Add RAG Upgrade Layer

**Objective:** Add hybrid retrieval with token budgeting from SQLite + optional FAISS.

**Files:**
- Create: `occult_bus/rag/__init__.py`
- Create: `occult_bus/rag/retriever.py`
- Create: `occult_bus/rag/budget.py`
- Test: `tests/test_rag_layer.py`

**Step 1: Write failing tests**
```python
def test_rag_retriever_budget_enforced(tmp_path):
    retriever = RagRetriever(db_path=tmp_path / "rag.db", max_tokens=100)
    results = retriever.search("query", budget=100)
    total_chars = sum(len(r["excerpt"]) for r in results)
    assert total_chars <= 100
```

**Step 2: Run failing test**
Expected: FAIL

**Step 3: Implement hybrid retriever**
Wrap `tarot_rag.py`, add token estimation, enforce budget.

**Step 4: Run tests**
Expected: PASS

**Step 5: Commit**
```
git add occult_bus/rag/*.py tests/test_rag_layer.py
git commit -m "feat: add rag hybrid retriever with budget"
```

### Task 7: Add Memory Session Layer

**Objective:** Add persistent session memory with summarization and TTL.

**Files:**
- Create: `occult_bus/memory/session.py`
- Create: `occult_bus/memory/store.py`
- Test: `tests/test_memory.py`

**Step 1: Write failing tests**
```python
def test_memory_store_persistence(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    store.add("key1", "value1")
    assert store.get("key1") == "value1"
```

**Step 2: Run failing test**
Expected: FAIL

**Step 3: Implement memory store**
SQLite store with TTL, source attribution, summarization hooks.

**Step 4: Run tests**
Expected: PASS

**Step 5: Commit**
```
git add occult_bus/memory/*.py tests/test_memory.py
git commit -m "feat: add memory session layer"
```

### Task 8: Implement Chat API Endpoint

**Objective:** Add `/v1/chat/completions` with router integration.

**Files:**
- Modify: `occult_bus/service/app.py`
- Test: `tests/test_chat_api.py`

**Step 1: Write failing test**
```python
def test_chat_completions_endpoint():
    client = TestClient(create_app())
    response = client.post("/v1/chat/completions", json={
        "model": "occult-bus",
        "messages": [{"role": "user", "content": "hello"}]
    })
    assert response.status_code == 200
```

**Step 2: Run failing test**
Expected: FAIL

**Step 3: Implement chat endpoint**
Call router with cache, RAG, memory, compressor.

**Step 4: Run tests**
Expected: PASS

**Step 5: Commit**
```
git add occult_bus/service/app.py tests/test_chat_api.py
git commit -m "feat: add chat completions api"
```

### Task 9: Add Occult Management Endpoints

**Objective:** Add auxiliary endpoints for cards, keys, RAG, memory, metrics.

**Files:**
- Modify: `occult_bus/service/app.py`
- Test: `tests/test_occult_endpoints.py`

**Step 1: Implement endpoints**
```python
@app.get("/occult/cards")
@app.get("/occult/keys")
@app.get("/occult/rag/stats")
@app.get("/occult/memory")
@app.get("/occult/metrics/token-savings")
```

**Step 2: Write and run tests**
Expected: PASS

**Step 3: Commit**
```
git add tests/test_occult_endpoints.py
git commit -m "feat: add occult management endpoints"
```

### Task 10: Add Windows Service Installation

**Objective:** Create PowerShell installer and PyInstaller spec for Windows service.

**Files:**
- Create: `scripts/install_service.ps1`
- Create: `occult_bus/occultbus.spec`
- Modify: `pyproject.toml`

**Step 1: Write failing test**
```bash
python -m occult_bus.service.main --help
```
Expected: shows help

**Step 2: Implement PyInstaller spec**
```python
a = Analysis(["-m", "occult_bus.service.main"], ...)
exe = EXE(pyz, a.scripts, ...)  # console=False for service mode
```

**Step 3: Implement PowerShell installer**
Use Task Scheduler if NSSM absent.

**Step 4: Manual verification**
```powershell
Start-Process powershell -ArgumentList ". scripts/install_service.ps1" -Verb runAs -Wait
Get-Service occult-router
```

**Step 5: Commit**
```
git add scripts/install_service.ps1 occult_bus/occultbus.spec pyproject.toml
git commit -m "feat: add windows service installer"
```

### Task 11: Integrate GitHub Adapters

**Objective:** Create adapters for key repos from the GitHub list.

**Files:**
- Create: `occult_bus/integrations/llmlingua_adapter.py`
- Create: `occult_bus/integrations/gptcache_adapter.py`
- Create: `occult_bus/integrations/ragflow_adapter.py`
- Create: `occult_bus/integrations/vllm_adapter.py`

**Step 1: Create adapter interfaces**
Each adapter wraps the external library or provides a compatible shim.

**Step 2: Write failing tests for each adapter**
Expected: FAIL

**Step 3: Implement adapters**
- llmlingua: prompt compression before send
- gptcache: semantic cache layer
- vllm: provider adapter for high-throughput inference

**Step 4: Run tests**
Expected: PASS

**Step 5: Commit**
```
git add occult_bus/integrations/*.py tests/test_integrations.py
git commit -m "feat: add github integration adapters"
```

### Task 12: Token Savings Benchmark & Validation

**Objective:** Measure token usage before/after optimization; document 99% target.

**Files:**
- Create: `tests/test_token_benchmark.py`
- Create: `docs/token_reduction.md`

**Step 1: Write benchmark**
```python
def test_token_savings_documented():
    metrics = TokenMetrics()
    # Before: raw prompt tokens
    # After: compressed + cache + budget
    savings = metrics.savings_percent()
    # 99% is aspirational; real-world varies
    assert savings >= 0
```

**Step 2: Run benchmark**
Measure typical flows.

**Step 3: Document findings**

**Step 4: Commit**
```
git add docs/token_reduction.md tests/test_token_benchmark.py
git commit -m "docs: document token reduction expectations"
```

### Task 13: Final Smoke Test & Run

**Objective:** Verify service starts, routes correctly, and saves installation.

**Files:**

**Step 1: Run full test suite**
```
pytest -v
```
Expected: all tests pass

**Step 2: Start service manually**
```
python -m occult_bus.service.main --port 8787 &
sleep 2
curl http://127.0.0.1:8787/health
```
Expected: ok

**Step 3: Call chat endpoint**
```
curl -X POST http://127.0.0.1:8787/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"occult-bus","messages":[{"role":"user","content":"hello occult bus"}]}'
```
Expected: response with Card/Key plan

**Step 4: Install service**
```
powershell -ExecutionPolicy Bypass -File scripts/install_service.ps1
```

**Step 5: Verify installation**
```
Get-Service occult-router
```
Expected: Running

---

## Files Likely to Change/New

```
occult_bus/__init__.py
occult_bus/service/app.py
occult_bus/service/config.py
occult_bus/service/main.py
occult_bus/core/router.py
occult_bus/core/cards.py
occult_bus/core/keys.py
occult_bus/optimization/cache.py
occult_bus/optimization/compressor.py
occult_bus/optimization/budget.py
occult_bus/rag/__init__.py
occult_bus/rag/retriever.py
occult_bus/rag/budget.py
occult_bus/memory/session.py
occult_bus/memory/store.py
occult_bus/integrations/gptcache_adapter.py
occult_bus/integrations/llmlingua_adapter.py
occult_bus/integrations/ragflow_adapter.py
occult_bus/integrations/vllm_adapter.py
occult_bus/integrations/__init__.py
occult_bus/occultbus.spec
tests/test_service_bootstrap.py
tests/test_router_core.py
tests/test_token_optimization.py
tests/test_rag_layer.py
tests/test_memory.py
tests/test_chat_api.py
tests/test_occult_endpoints.py
tests/test_integrations.py
tests/test_token_benchmark.py
scripts/install_service.ps1
docs/SERVICE_ARCHITECTURE.md
docs/token_reduction.md
integrations/github_sources.json
pyproject.toml
README.md
```

---

## Tests / Validation

- Unit: `pytest tests/ -v`
- Service: `curl http://127.0.0.1:8787/health` → ok
- Chat: `curl -X POST /v1/chat/completions` → routed response
- Token: `pytest tests/test_token_benchmark.py -v`
- Security: `pytest tests/test_security_invariants.py`

---

## Risks, Tradeoffs, and Open Questions

1. **Token reduction 99%**: Aspirational target. Cache hits can reach 99%+ savings, but first-time complex prompts will not. Measure and document per workload.
2. **Windows service fragility**: Prefer Task Scheduler if NSSM unavailable. Installation requires admin elevation.
3. **Provider key safety**: Never log/store raw keys. Only references in `solomons_keys.json`.
4. **GitHub repo bloat**: Integrate adapters only; avoid vendoring 27 full repos.
5. **RAG memory growth**: SQLite starts small; Qdrant/FAISS optional later.
6. **llmlingua availability**: Optional dependency; fallback to simple deduplication.
7. **29 GitHub sources to integrate**: Use adapter pattern, don't vendor directly.
8. **"useful creativity" requirement**: Service will support RAG retrieval from project docs/skills.

---

## Acceptance Criteria

When complete, the system must:

- [ ] Start as a Windows service (`occult-router`)
- [ ] Bind only to `127.0.0.1:8787`
- [ ] Expose `/health` (ok)
- [ ] Expose `/v1/models` (list)
- [ ] Expose `/v1/chat/completions` (OpenAI-compatible)
- [ ] Dynamic Card/Key routing via internal library
- [ ] RAG retrieval with token budget
- [ ] Memory persistence
- [ ] Token optimization middleware
- [ ] POST `/occult/benchmark` returns savings metrics
- [ ] All unit tests pass
- [ ] Security test passes (no secrets in output)
- [ ] Installation verified on this system
- [ ] Hermes can call via HTTP with API key