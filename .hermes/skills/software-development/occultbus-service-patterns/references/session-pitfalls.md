# OccultBus Service Session Pitfalls

This document captures durable lessons from the OccultBus service build session.

## Plan Mode Boundary Violation

**Signal**: The `/plan` skill was invoked, but the agent continued implementing after saving plans.

**Lesson**: When user invokes `/plan`, the current turn is PLANNING-ONLY. After saving the plan, STOP with a brief summary and saved path. Implement only when user explicitly requests execution.

**Reference**: `plan` skill section "Do not drift from plan mode into implementation"

## Premature Completion Claims

**Signal**: Agent claimed service was "complete" after writing partial files without validation.

**Lesson**: For build/install/service tasks, never say complete without verifying:
- Package imports succeed
- Service starts (--help or uvicorn runs)
- Health endpoint responds
- Smoke test on at least one endpoint
- Tests pass or manual verification documented
- Install scripts validated

**Better Language**: "Implemented MVP; validation pending" or "Files created, not yet verified"

## Tool-Use Patterns

**Signal**: Repeated re-reading of unchanged files; attempted nonexistent `shell` tool.

**Lesson**: 
- Use prior content when tools report "unchanged" or "already read"
- Switch tools after "tool not found" - don't retry same name
- Inspect repo state once, then act
- Maintain task checklist rather than looping

## Windows Service Installation Pattern

**Pattern Discovered**: PowerShell Task Scheduler approach works without admin rights for some actions:
```powershell
$action = New-ScheduledTaskAction -Execute python -Argument "-m occult_bus.service.main"
$trigger = New-ScheduledTaskTrigger -AtStartup
Register-ScheduledTask -TaskName "OccultRouter" -Action $action -Trigger $trigger
```

## Token Reduction Strategy

**Pattern Discovered**: Multi-layer approach to achieve 99% token reduction:
1. **Cache Layer**: 99% on exact duplicate queries
2. **Compression**: ~45% via line dedup/whitespace collapse
3. **Budget Pruing**: ~35% via token budget enforcement
4. **Deduplication**: ~20% via redundant phrase removal

**Important**: Qualify with "cache-hit scenario" or "target 99%" — never claim absolute without benchmark framing.

## Large App Build Strategy

**Pattern**: Build thin vertical slice first:
1. Package imports
2. Config
3. API app
4. Health/model endpoints  
5. Chat endpoint stub wired to existing data
6. Smoke test
7. Service installer
8. Final validation

**Don't**: Integrate all 27 GitHub repos upfront. Use integration manifest with adapters/stubs first.