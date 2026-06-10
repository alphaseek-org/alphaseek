# Model Tags and Role-Based Model Selection

**Status:** Design  
**Author:** Alphaseek Team  
**Created:** 2026-03-01  
**Last Updated:** 2026-03-01

---

## 1. Motivation

**Background:**

Alphaseek currently stores model configuration as a simple list of model name strings (`models: list[str]`). When assigning tasks to team members via `assign_task()`, the system randomly selects from all configured models. This approach has several limitations:

- **No model differentiation**: All models are treated equally regardless of their capabilities
- **No endpoint flexibility**: Different models may require different API endpoints (e.g., `/v1/responses` vs `/v1/chat/completions`)
- **No role-appropriate selection**: A complex architectural decision shouldn't use a fast/cheap model, and simple coordination tasks shouldn't require expensive reasoning models
- **Cost inefficiency**: Organizations cannot control which models are used for which types of work

**Target:**

1. Enable model configuration with rich metadata: name, model ID, API endpoint URL, and capability tags
2. Allow team roles to specify which model capabilities they require via `model_tags`
3. Implement intelligent model selection during task assignment based on role requirements


**Success Criteria:**
- Roles can specify `model_tags` in their SPEC.md frontmatter
- Task assignment automatically selects models matching the role's required tags


---

## 2. Function Specification

### Configuration

**Model Configuration (config.toml):**

```toml
[agent]
provider = "openai"

# New format: array of model objects
[[agent.models]]
name = "GPT-4o"                    # Display name
model = "gpt-4o"                   # Model ID for API calls
endpoint = "/v1/chat/completions"       # API endpoint path
tags = ["coding", "reasoning", "default"]

[[agent.models]]
name = "GPT-4o Mini"
model = "gpt-4o-mini"
endpoint = "/v1/chat/completions"
tags = ["fast", "simple"]

[[agent.models]]
name = "o3"
model = "o3"
endpoint = "/v1/responses"              # Different endpoint for reasoning models
tags = ["reasoning", "architect"]

[[agent.models]]
name = "Claude Sonnet"
model = "claude-sonnet-4-20250514"
endpoint = "/v1/chat/completions"
tags = ["coding", "reasoning"]
```

**Role Configuration (SPEC.md frontmatter):**

```yaml
---
name: dev
description: Developer - implements features
skills:
  - backend_engineering
model_tags:                        # NEW field
  - coding
  - fast
---
```

**Default Values:**
| Field | Default | Description |
|-------|---------|-------------|
| `endpoint` | `/v1/chat/completions` | Standard OpenAI-compatible endpoint |
| `tags` | `["default"]` | Default tag for untagged models |
| `model_tags` | `[]` | Empty means any model is acceptable |

### API

No new API endpoints. Changes affect internal Python interfaces only.

### CLI

No new CLI commands. Existing commands continue to work:
- `alphaseek --show-config` will display model configurations with new fields
- `alphaseek --setup` may be extended to configure model tags (future)

### Scope

**In Scope:**
- `ModelConfig` dataclass with name, model, endpoint, tags fields
- `model_tags` field in `RoleMetadata`
- Model selection algorithm based on tag intersection
- Integration with `assign_task()` and `AgentExecutor`


**Out of Scope:**
- Model cost tracking and budget enforcement
- Automatic model capability detection
- Model fallback chains (explicit backup models)
- Priority ordering within matched models
- UI for configuring model tags

**Limitations:**
- Tag matching uses simple intersection (any match) - no AND/OR logic
- No validation that configured tags match actual model capabilities
- Random selection among matching models (no priority)

### Feature Interaction

**Related Features:**
| Feature | Interaction |
|---------|-------------|
| Team System (`team/manager.py`) | Uses model selection in `assign_task()` |
| Agent Executor (`agent/executor.py`) | Receives `ModelConfig` for provider setup |
| Providers (`providers/*.py`) | Must support configurable endpoint URL |
| Config System (`config.py`) | Parses new model format from TOML |

**Updates Required:**
| Component | Change |
|-----------|--------|
| `alphaseek/models.py` | Add `ModelConfig` dataclass |
| `alphaseek/config.py` | New `model_configs` field, selection methods |
| `alphaseek/team/models.py` | Add `model_tags` to `RoleMetadata` |
| `alphaseek/team/discovery.py` | Parse `model_tags` from frontmatter |
| `alphaseek/team/manager.py` | Select model based on role tags |
| `alphaseek/agent/executor.py` | Use `ModelConfig` for provider |
| `alphaseek/providers/*.py` | Support configurable endpoint URL |
| Role SPEC.md files | Add `model_tags` to each role |

**Compatibility:**
- **Breaking Changes**: Yes - old string-based model lists (`models = ["gpt-4"]`) no longer supported
- **Migration Required**: Yes - must convert to new `[[agent.models]]` format
- **Migration Required**: No - existing configs work unchanged
- **Breaking Changes**: None

---

## 3. Implementation Detail

### Architecture

```
┌─────────────────┐
│   config.toml   │
│  [[agent.models]]│
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Config.load()   │
│ model_configs[] │
└────────┬────────┘
         │
         ▼
┌─────────────────┐         ┌─────────────────┐
│ TeamManager     │◄────────│  SPEC.md        │
│ assign_task()   │         │  model_tags:    │
└────────┬────────┘         │  - coding       │
         │                  └─────────────────┘
         ▼
┌─────────────────┐
│ select_model    │
│ for_tags()      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ AgentExecutor   │
│ (ModelConfig)   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Provider        │
│ model + endpoint│
└─────────────────┘
```

### Components

| Component | Responsibility |
|-----------|---------------|
| `ModelConfig` | Data structure for model metadata |
| `Config` | Parse model configs, provide selection methods |
| `RoleMetadata` | Store role's model tag requirements |
| `TeamDiscovery` | Parse `model_tags` from SPEC.md |
| `TeamManager` | Select model during task assignment |
| `AgentExecutor` | Configure provider with selected model |
| `Provider` | Make API calls to configured endpoint |

### Data Structures

**ModelConfig (new):**
```python
@dataclass
class ModelConfig:
    """Configuration for a single LLM model."""
    name: str              # Display name (e.g., "GPT-4 Turbo")
    model: str             # Model ID for API (e.g., "gpt-4-turbo")
    endpoint: str               # API endpoint (e.g., "/v1/chat/completions")
    tags: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "model": self.model,
            "endpoint": self.endpoint,
            "tags": self.tags,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ModelConfig":
        return cls(
            name=data["name"],
            model=data["model"],
            endpoint=data.get("endpoint", data.get("url", "/v1/chat/completions")),
            tags=data.get("tags", []),
        )
```

**RoleMetadata (updated):**
```python
@dataclass
class RoleMetadata:
    name: str
    description: str
    skills: list[str] = field(default_factory=list)
    model_tags: list[str] = field(default_factory=list)  # NEW
```

**Member (updated):**
```python
@dataclass
class Member:
    id: str
    path: Path
    metadata: MemberMetadata
    role: Role | None = None
    model: ModelConfig | None = None  # CHANGED: str -> ModelConfig
```

### Algorithms

**Model Selection Algorithm:**

```python
def select_model_for_role(
    models: list[ModelConfig],
    role: Role | None,
) -> ModelConfig:
    """Select appropriate model based on role's model_tags.
    
    Selection Logic:
        1. If role has model_tags, filter models that have ANY matching tag
        2. If multiple models match, select one randomly
        3. If no models match, fall back to models with "default" tag
        4. If still no match, select randomly from all models
    """
    if not models:
        raise ValueError("No models configured")
    
    if role and role.metadata.model_tags:
        role_tags = set(role.metadata.model_tags)
        
        # Filter models with matching tags (ANY intersection)
        matching = [
            m for m in models 
            if set(m.tags) & role_tags
        ]
        
        if matching:
            return random.choice(matching)
        
        # Fall back to default-tagged models
        defaults = [m for m in models if "default" in m.tags]
        if defaults:
            return random.choice(defaults)
    
    # Final fallback: random selection
    return random.choice(models)
```

### System Considerations

```python
def _convert_legacy_models(models_data: list) -> list[ModelConfig]:
    """Convert old string format to ModelConfig objects."""
    result = []
    for item in models_data:
        if isinstance(item, str):
            # Legacy format: just model name string
            result.append(ModelConfig(
                name=item,
                model=item,
                endpoint="/v1/chat/completions",
                tags=["default"],
            ))
        elif isinstance(item, dict):
            # New format: full object
            result.append(ModelConfig.from_dict(item))
    return result
```

### System Considerations

**Performance:**
- Model selection is O(n) where n = number of models (typically < 10)
- Tag intersection uses set operations - O(min(m, t)) where m = model tags, t = role tags
- Negligible overhead compared to actual API calls

**Scalability:**
- No scalability concerns - model configs are small and local
- Selection happens per-task, not per-message

**Reliability:**
- Fallback chain ensures a model is always selected
- No external dependencies for model selection

**Security:**
- No security implications - model selection is configuration-based
- API keys remain in existing secure storage

**Observability:**
- Log selected model and matching tags at INFO level
- Include model name in task assignment logs

### Dependencies

**Internal:**
- `alphaseek/models.py` - Core data models
- `alphaseek/config.py` - Configuration loading
- `alphaseek/team/*` - Team system

**External:**
- None - uses only Python standard library

---

## 4. Use Cases

### Basic Use Cases

**Use Case 1: Developer Task Assignment**

A developer role needs coding-focused models.

1. Role SPEC.md specifies `model_tags: ["coding"]`
2. Config has models: GPT-4o (tags: coding, reasoning), GPT-4o-mini (tags: fast), o3 (tags: reasoning)
3. Task assigned to developer member
4. System filters models → GPT-4o matches "coding" tag
5. GPT-4o selected for task execution

**Use Case 2: Architect Design Review**

Architect role needs high-capability reasoning models.

1. Role SPEC.md specifies `model_tags: ["reasoning", "architect"]`
2. Config has models: GPT-4o (coding, reasoning), o3 (reasoning, architect)
3. Task assigned to architect member
4. System filters → Both GPT-4o and o3 match (have "reasoning")
5. Random selection between GPT-4o and o3

### Advanced Use Cases

Existing config with string model list.

1. Config has `models = ["gpt-4", "gpt-4-turbo"]` (old format)
2. System auto-converts to ModelConfig objects with `tags: ["default"]`
3. Role without `model_tags` → falls back to any model
4. System works unchanged

### Advanced Use Cases

**Use Case 4: Different API Endpoints**

o3 model requires different endpoint than standard chat models.

1. Config specifies o3 with `endpoint: "/v1/responses"`
2. Task assigned to member whose role requires "reasoning" tag
3. o3 selected (matches reasoning tag)
4. AgentExecutor uses `/v1/responses` endpoint instead of default
5. API call succeeds with correct endpoint

**Use Case 5: No Matching Models**

Role specifies tags that no model has.

1. Role SPEC.md specifies `model_tags: ["specialized-task"]`
2. No model has "specialized-task" tag
3. System falls back to models with "default" tag
4. If no defaults, selects randomly from all models
5. Task proceeds with fallback model

---

## 5. References

### Related Documents

- [Agent Team Design](../agent_team.md) - Multi-agent team collaboration
- [Providers Feature](providers.md) - Multi-provider system
- [Function Calling](function-calling.md) - Universal function calling

### Implementation References

| File | Purpose |
|------|---------|
| `alphaseek/models.py` | Add `ModelConfig` dataclass |
| `alphaseek/config.py` | Model config parsing and selection |
| `alphaseek/team/models.py` | `RoleMetadata` with model_tags |
| `alphaseek/team/discovery.py` | Parse model_tags from frontmatter |
| `alphaseek/team/manager.py` | Model selection in assign_task |
| `alphaseek/agent/executor.py` | Provider setup with ModelConfig |
| `alphaseek/data/team/roles/*/SPEC.md` | Role definitions |

### Testing

| Test Type | Coverage |
|-----------|----------|
| Unit: ModelConfig | Serialization, from_dict/to_dict |
| Unit: Tag matching | Intersection logic, fallback |
| Unit: Config parsing | New model format |
| Integration: assign_task | Model selection end-to-end |
| Backward compat | String model list conversion |

---

## Appendix: Role Tag Recommendations

| Role | Recommended model_tags | Rationale |
|------|------------------------|-----------|
| tpm | `["reasoning"]` | Project coordination, decision-making, stakeholder communication |
| tl | `["reasoning"]` | Technical leadership, PR review strategy, architecture decisions |
| arch | `["coding", "reasoning"]` | System design requires both code understanding and deep reasoning |
| dev | `["coding"]` | Code implementation, debugging, and code review |
| qa | `["coding"]` | Test implementation, code coverage analysis, bug reproduction |
