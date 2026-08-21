# OccultBus Desktop Application Implementation Plan

> **For Hermes:** Execute as tested vertical slices; do not add provider credentials to project files.

**Goal:** Deliver a simple Windows desktop UI and `OccultBus.exe` build path that manages OccultBus provider routes without needing an LLM to add a provider.

**Architecture:** Use Tkinter/ttk from the Python standard library for the UI. Keep provider configuration in the secret-safe `solomons_keys.json` manifest: the UI accepts provider ID, model route, adapter, and environment-variable reference only. Add PyInstaller as an explicit `desktop` optional dependency and a manual Windows GitHub Actions artifact workflow.

**Tech stack:** Python 3.11+, Tkinter/ttk, existing OccultBus modules, PyInstaller optional extra, GitHub Actions.

---

### Task 1: Package desktop dependencies

**Files:**
- Modify: `pyproject.toml`
- Modify: `.github/workflows/ci.yml`
- Create: `.github/workflows/windows-exe.yml`

**Steps:**
1. Add a `desktop` optional dependency group containing PyInstaller.
2. Add the `occultbus-gui` console entry point and include `occultbus_ui.py` in package modules.
3. Add Windows `workflow_dispatch` build workflow that installs `.[desktop,mcp]`, creates `OccultBus.exe`, and uploads it as an artifact.
4. Verify `uv build` includes the UI module.

### Task 2: Test provider configuration behavior

**Files:**
- Create: `test_occultbus_ui.py`

**Steps:**
1. Write tests for a provider registry that adds a candidate LLM handle without a credential value.
2. Verify invalid identifier/environment variable input is rejected.
3. Run tests and confirm failure before implementing the registry.

### Task 3: Implement secret-safe provider registry and UI

**Files:**
- Create: `occultbus_ui.py`

**Steps:**
1. Implement `ProviderRegistry` over the active OccultBus home directory.
2. Add Dashboard, Providers, Tarot Cards, and Route Planner tabs.
3. Providers tab must add only reference metadata, never accept an API key field.
4. Route Planner tab produces a dynamic RAG/card-key plan without dispatching models.
5. Run the new UI tests and full suite.

### Task 4: Build and smoke-test the executable

**Files:**
- Create: `build_windows_exe.py`

**Steps:**
1. Use PyInstaller with a local state directory and packaged templates.
2. Verify the produced `dist/OccultBus.exe` exists.
3. Run the executable with `--help` / smoke command where supported; do not launch a blocking GUI in CI.
4. Run `uv build`, full tests, wheel bootstrap smoke, and Git diff security scan.

### Task 5: Commit and publish

**Files:** all staged application changes.

**Steps:**
1. Review generated diff and ensure `.env`, provider verification reports, RAG databases, and credentials remain ignored.
2. Commit a desktop-application feature commit.
3. Push `main` to `SgtSlummy/occultbus` and verify CI starts.
