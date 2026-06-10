# Technical Decision Format

Use this format when documenting technical arbitration decisions.

```markdown
## Technical Decision: [Topic]

**Dispute:** [Dev A] vs [Dev B/QA] on [issue]

**Positions:**
- Position A: [summary]
- Position B: [summary]

**Decision:** [chosen approach]

**Rationale:** [why this approach wins]

**HLD Alignment:** [how this fits the design]
```

## Decision Criteria

When making technical decisions, apply these criteria in order:

1. **Correctness over speed** - Correct solution beats fast hack
2. **Maintainability over cleverness** - Simple readable code wins
3. **User impact over engineering preference** - User value first
4. **Alignment with HLD** - Design consistency matters

## Example

```markdown
## Technical Decision: Error Response Format

**Dispute:** Dev-Alice vs Dev-Bob on error response structure

**Positions:**
- Position A (Alice): Use HTTP status codes only, minimal body
- Position B (Bob): Include detailed error object with code, message, and trace_id

**Decision:** Position B - detailed error object

**Rationale:** 
- Debugging requires trace_id for log correlation
- API consumers need error codes for programmatic handling
- Aligns with industry standards (RFC 7807)

**HLD Alignment:** Section 5.3 specifies error response format with code and message fields
```
