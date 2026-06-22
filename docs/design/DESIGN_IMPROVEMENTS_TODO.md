# AlphaSeek Design Improvements TODO

**Created:** 2026-06-22  
**Status:** In Progress  
**Source:** Comprehensive Design Review  
**Overall Rating:** B+ (Production-ready with improvements needed)

---

## Executive Summary

This document tracks design improvements identified during a comprehensive architecture review. Items are prioritized by impact and effort.

---

## High Priority

### 1. [ ] Fix Message Flattening in Provider Layer
**File:** `alphaseek/providers/agent_provider.py`  
**Issue:** `_build_input_from_messages()` converts structured messages to plain text, losing:
- Multi-turn context fidelity
- Tool call history
- Native message structure supported by OpenAI Agents SDK

**Current Code:**
```python
def _build_input_from_messages(self, messages: list[Message]) -> str:
    parts = []
    for msg in conversation:
        role = "User" if msg.role == "user" else "Assistant"
        parts.append(f"{role}: {msg.content}")
    return "\n\n".join(parts)
```

**Recommendation:** Use native SDK message structures where supported. Only flatten to text when required by specific API constraints.

**Effort:** 4-6 hours  
**Risk:** Medium (affects all provider interactions)

---

### 2. [ ] Add HTTP GET Function
**File:** `alphaseek/functions/manager.py`  
**Issue:** Function manager registers `http_post`, `http_put`, `http_patch`, `http_delete` but not `http_get`. README mentions "Fetch data from URL" capability but it's missing.

**Recommendation:** Either:
- Add `http_get` function to `alphaseek/functions/http.py` and register it
- Or document why it's intentionally omitted (e.g., to prevent arbitrary web scraping)

**Effort:** 1-2 hours  
**Risk:** Low

---

## Medium Priority

### 3. [ ] Monitor System Prompt Token Consumption
**File:** `alphaseek/agent/executor.py`  
**Issue:** `_build_system_prompt()` assembles prompts from 7 sources:
1. Base config prompt
2. Provider-specific instructions
3. Bridge-specific formatting
4. Functions section
5. Skills section
6. Team context
7. Member context

This can create very long system prompts that:
- Consume significant context window
- Cause instruction dilution
- Are hard to debug

**Recommendation:**
- Add logging of final prompt length (chars and estimated tokens)
- Add config option to limit/warn on prompt size
- Consider prompt compression techniques
- Allow sections to be conditionally omitted

**Effort:** 2-3 hours  
**Risk:** Low

---

### 4. [ ] Centralize Hardcoded Constants
**Files:** Multiple  
**Issue:** Magic numbers scattered throughout codebase:

| Constant | File | Value |
|----------|------|-------|
| `MAX_TOOL_RESULT_CHARS` | `agent_provider.py` | 50,000 |
| `DEFAULT_MAX_TOOL_TURNS` | `agent_provider.py` | 12 |
| `MAX_FUNCTION_RESULT_DEBUG_CHARS` | `manager.py` | 2,000 |
| `QUANT_REPORT_MAX_WAIT` | `cli/bridge.py` | 1,800 |
| `DAILY_REPORT_MIN_TOOL_TURNS` | `cli/bridge.py` | 40 |
| `QUANT_REPORT_POLL_INTERVAL` | `cli/bridge.py` | 10 |

**Recommendation:** Create `alphaseek/constants.py` or make configurable via `Config`.

**Effort:** 1-2 hours  
**Risk:** Low

---

### 5. [ ] Add Structured Error Types for Tool Execution
**File:** `alphaseek/functions/manager.py`  
**Issue:** Tool errors are caught broadly without structured types:

```python
except Exception as e:
    error_msg = f"Error executing function '{normalized_name}': {str(e)}"
```

**Recommendation:**
- Create `alphaseek/functions/errors.py` with:
  - `ToolExecutionError`
  - `ToolPermissionError`
  - `ToolValidationError`
  - `ToolTimeoutError`
- Include more context in errors (file paths, parameter values)
- Consider retry logic for transient failures

**Effort:** 3-4 hours  
**Risk:** Low

---

### 6. [ ] Refactor Large Modules
**Files:** `alphaseek/config.py` (983 lines), `alphaseek/cli.py` (1316 lines)  
**Issue:** These files have too many responsibilities.

**Recommendation for config.py:**
- Split into `config/core.py`, `config/providers.py`, `config/rag.py`, `config/bridge.py`
- Keep `config/__init__.py` for backward compatibility re-exports

**Recommendation for cli.py:**
- Split into subcommand modules: `cli/session.py`, `cli/bridge.py`, `cli/skills.py`, `cli/team.py`
- Keep `cli/__init__.py` as main entry point

**Effort:** 4-6 hours  
**Risk:** Medium (many import paths to update)

---

## Low Priority

### 7. [ ] Improve Flame Coupling Documentation
**Files:** `alphaseek/agent/executor.py`, `docs/design/flame-runtime.md`  
**Issue:** The hybrid model (local agent execution + Flame for storage/scripts) is documented but could be clearer in code.

**Recommendation:**
- Add explicit docstring header in `executor.py` explaining the hybrid model
- Consider renaming `AgentExecutor` to `LocalAgentExecutor` for clarity
- Add architecture diagram to `flame-runtime.md`

**Effort:** 1-2 hours  
**Risk:** None

---

### 8. [ ] Make Playwright Dependency Optional
**File:** `pyproject.toml`  
**Issue:** `playwright>=1.40.0` is a heavy dependency (~100MB) but may not be needed for all use cases.

**Recommendation:**
- Move to optional dependencies: `[project.optional-dependencies] scraping = ["playwright>=1.40.0"]`
- Add graceful fallback when playwright not installed
- Document in README which features require it

**Effort:** 1-2 hours  
**Risk:** Low

---

### 9. [ ] Document Serialization Behavior
**File:** `alphaseek/agent/executor.py`  
**Issue:** Code suggests config objects are serialized/deserialized for Flame:

```python
# Ensure token registry is populated (may be empty after serialization)
if not getattr(config, "_token_registry", None):
```

**Recommendation:**
- Document which Config fields are serializable
- Add serialization tests
- Consider explicit state management instead of relying on object attributes

**Effort:** 2-3 hours  
**Risk:** Low

---

### 10. [ ] Add Circuit Breaker for Provider Calls
**File:** `alphaseek/providers/agent_provider.py`  
**Issue:** No circuit breaker pattern for handling API failures gracefully.

**Recommendation:**
- Add circuit breaker with configurable thresholds
- Implement exponential backoff for retries
- Add health check endpoint

**Effort:** 4-6 hours  
**Risk:** Low

---

## Security Review Items

### 11. [ ] Review Script Execution Sandboxing
**File:** `alphaseek/functions/script.py`  
**Issue:** `run_script` executes arbitrary Python code via Flame flmexec.

**Action:** Verify Flame flmexec is properly sandboxed. Document security model.

**Effort:** 2-4 hours (review + documentation)  
**Risk:** Security-critical

---

### 12. [ ] Add HTTP Request Logging/Rate Limiting
**File:** `alphaseek/functions/http.py`  
**Issue:** HTTP functions have no rate limiting or request logging.

**Recommendation:**
- Add request logging (URL, method, status, timing)
- Consider optional rate limiting per domain
- Add configurable request timeout defaults

**Effort:** 2-3 hours  
**Risk:** Low

---

## Completed Items

*(Move items here when done)*

---

## Implementation Notes

### Testing Strategy
1. **Before each change:** Run full test suite to establish baseline
2. **After each change:** Run `ruff check` and `pytest` on affected modules
3. **After completion:** Run full test suite + manual smoke test

```bash
# Quick validation
uv run ruff check alphaseek/
uv run pytest tests/ -x --tb=short

# Full validation
uv run pytest tests/ -v --cov=alphaseek
```

### Commit Strategy
- One commit per logical change
- Use conventional commit format: `fix:`, `feat:`, `refactor:`, `docs:`
- Reference this document in commit messages

---

## Priority Matrix

| Priority | Items | Total Effort |
|----------|-------|--------------|
| High | #1, #2 | 5-8 hours |
| Medium | #3, #4, #5, #6 | 10-15 hours |
| Low | #7, #8, #9, #10 | 8-13 hours |
| Security | #11, #12 | 4-7 hours |

**Recommended order:** #2 → #1 → #4 → #3 → #5 → #11 → #6 → rest

---

**Last Updated:** 2026-06-22  
**Maintainer:** AlphaSeek Team
