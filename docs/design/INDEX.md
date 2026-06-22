# Alphaseek Design Documentation

This directory contains technical design documentation for Alphaseek.

## Quick Links

| Document | Description |
|----------|-------------|
| [Features](#features) | Consolidated feature documentation |
| [Core Design](#core-design-documents) | Architecture and design specifications |
| [Guides](#guides) | How-to guides and tutorials |
| [Archive](#archive) | Historical implementation records |

---

## Features

Consolidated, authoritative documentation for each major feature:

| Document | Description |
|----------|-------------|
| **[features/providers.md](features/providers.md)** | Multi-provider system (OpenAI, Anthropic, Kimi, Custom) |
| **[features/function-calling.md](features/function-calling.md)** | Universal function calling (filesystem, HTTP, shell) |
| **[features/token-registry.md](features/token-registry.md)** | Token registry for authenticated HTTP requests |
| **[features/skills.md](features/skills.md)** | Agent Skills system (agentskills.io spec) |
| **[features/streaming.md](features/streaming.md)** | Real-time streaming and multi-response support |
| **[features/logging.md](features/logging.md)** | Logging system (dual output, rotation, CLI) |
| **[features/cli-setup.md](features/cli-setup.md)** | CLI commands and setup wizard |
| **[features/model-tags-selection.md](features/model-tags-selection.md)** | Model tags and role-based model selection |

---

## Core Design Documents

Comprehensive design specifications:

| Document | Description |
|----------|-------------|
| **[agent.md](agent.md)** | Core agent architecture with session persistence |
| **[agent_team.md](agent_team.md)** | Multi-agent team collaboration |
| **[github_bridge.md](github_bridge.md)** | GitHub integration bridge for issue automation |
| **[flame-runtime.md](flame-runtime.md)** | Flame runtime integration |

---

## Improvement Plans

| Document | Description | Status |
|----------|-------------|--------|
| **[DESIGN_IMPROVEMENTS_TODO.md](DESIGN_IMPROVEMENTS_TODO.md)** | Design improvements from architecture review | In Progress |
| **[REFACTORING_PLAN.md](REFACTORING_PLAN.md)** | Code deduplication and cleanup | Complete |
---

## Guides

Practical how-to documentation:

| Document | Description |
|----------|-------------|
| *Coming soon* | Practical guides will be added here |

---

## Archive

Historical implementation records preserved for reference. These documents capture the evolution of features but should not be used as primary references.

**Location:** `archive/`

**Contents (47 files):**
- Phase completion records (FUNCTION_MANAGER_PHASE1_COMPLETE.md, etc.)
- Implementation summaries (STREAMING_IMPLEMENTATION_SUMMARY.md, etc.)
- Feature update notes (SKILLS_UPDATE_2026-02-02.md, etc.)
- Debug guides (STREAMING_DEBUG_GUIDE.md, etc.)
- Setup wizard evolution (SETUP_WIZARD_COMPARISON.md, etc.)

---

## Documentation Structure

```
docs/design/
├── INDEX.md                    # This file
├── features/                   # Consolidated feature docs (START HERE)
│   ├── providers.md           # Multi-provider system
│   ├── function-calling.md    # Function calling
│   ├── token-registry.md      # Token registry for HTTP auth
│   ├── skills.md              # Skills system  
│   ├── streaming.md           # Streaming support
│   ├── logging.md             # Logging system
│   └── cli-setup.md           # CLI and setup
├── agent.md                    # Core design spec
├── agent_team.md               # Multi-agent design
├── github_bridge.md            # GitHub bridge design
├── flame-runtime.md            # Flame integration
├── guides/                     # How-to guides
└── archive/                    # Historical records (47 files)
```

## Where to Start

- **New to Alphaseek?** Start with [agent.md](agent.md) for architecture overview
- **Looking for features?** See [features/](features/) for consolidated docs
- **Implementing providers?** See [features/providers.md](features/providers.md)
- **Adding functions?** See [features/function-calling.md](features/function-calling.md)
- **Working with skills?** See [features/skills.md](features/skills.md)
## Documentation Policy

- **features/** — Consolidated, authoritative references (single source of truth)
- **Root files** — Core design specifications and architecture
- **guides/** — Practical how-to documentation
- **archive/** — Historical records only, not for active reference

When adding new documentation:
1. Feature docs go in `features/`
2. Design specs go in root
3. How-to guides go in `guides/`
4. Implementation records should be avoided; update existing docs instead

---

**Last Updated:** 2026-03-17  
**Maintainer:** Alphaseek Team
