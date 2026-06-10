# Review Comment Format

Use this format when reviewing LLD or code to provide structured feedback.

## Format

```markdown
[ALIGN/CONCERN/BLOCK]

**Location:** [file:line or component]
**Issue:** [description of the problem]
**Suggestion:** [proposed fix or alternative]
**HLD Reference:** [section in HLD this relates to]
```

## Comment Types

- **ALIGN:** Observation that aligns with HLD (positive feedback)
- **CONCERN:** Issue that should be addressed but doesn't block
- **BLOCK:** Must be fixed before approval

## Examples

### ALIGN Example
```markdown
[ALIGN]

**Location:** src/auth/oauth.py:45
**Issue:** Good use of factory pattern for provider creation
**Suggestion:** N/A
**HLD Reference:** Section 5.1 Architecture
```

### CONCERN Example
```markdown
[CONCERN]

**Location:** src/api/handlers.py:120
**Issue:** Error response doesn't include error code
**Suggestion:** Add error_code field matching HLD spec
**HLD Reference:** Section 5.3 APIs/Interfaces
```

### BLOCK Example
```markdown
[BLOCK]

**Location:** src/data/models.py:78
**Issue:** Missing required validation for user input
**Suggestion:** Add validation per security requirements in HLD
**HLD Reference:** Section 7 Risks & Mitigations
```
