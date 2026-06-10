# Skill System (Agent Skills) — Consolidated Reference

Single authoritative reference for Alphaseek's skills system. Focuses on the current discovery-based model, architecture, SKILL.md format, config, CLI usage, and how to add custom skills. Install/uninstall commands are NOT implemented in this design.

This document supersedes multiple older files and serves as the single source of truth.

## 1) Overview: Agent Skills and the spec

- Alphaseek adopts the Agent Skills specification (https://agentskills.io/) for packaging and metadata.
- Skills are folders containing SKILL.md with YAML frontmatter and content instructions.
- Skills are discovered from configured discovery_paths. No per-skill install step in this design.
- Active skills are injected into the agent system prompt to guide behavior.

Benefits: immediate access via discovery, auditable metadata, portable skills, simple lifecycle.

## 2) Current Implementation Status (Discovery-based)

- Discovery-only: skills discovered from config-defined paths (e.g. ./skills, ~/.cursor/skills).
- No install/registry, no index; focus is on discovery and prompting.
- CLI supports: --list-skills, --show-skill, and --skills-enabled-only filtering.
- Intelligence: skills loaded via internal privileged routines, not regular agent filesystem access.

Note: install/uninstall commands are not implemented.

## 3) Architecture and Key Components

- SkillManager: orchestrates discovery, validation, and loading of Skill objects; exposes list/get/enable/disable.
- SkillDiscovery: scans discovery_paths and returns discovered skills with proper precedence.
- SkillLoader: parses SKILL.md frontmatter and loads the skill instructions.
- SkillValidator: validates structure, size limits, and security constraints.
- Internal (privileged) helpers: _read_skill_file(path) and _list_skill_directories(base_path) bypassing allowed_paths for startup loading.
- Built-in function bridge (functions/skills.py): load_skill(name, path=None) -> dict with a Result-like structure.

Data models (simplified):
- SkillMetadata: name, version, description; optional author, license, repository; tags, dependencies; compatibility.
- Skill: id, path, metadata, enabled; get_instructions() returns SKILL.md content.

## 4) SKILL.md Format and Frontmatter

Agent Skills use YAML frontmatter in SKILL.md. Minimal example:

```
---
name: Python Refactoring
version: 1.2.0
description: Guidance for refactoring Python code
author: Team Name
license: MIT
repository: https://github.com/agentskills/python-refactoring
tags: [python, refactoring, code-quality]
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---
```

Body content describes when to use the skill, guidelines, and examples. SKILL.md should reside at skills/<id>/SKILL.md, e.g. skills/python-refactoring/SKILL.md.

SKILL.md frontmatter schema (summary):
- name (str)
- version (str, semver)
- description (str)
- author (str, optional)
- license (str, optional)
- repository (str, optional)
- tags (list[str], optional)
- dependencies (list[str], optional)
- compatibility (dict[str, str], optional)

## 5) Configuration

### Config Fields (config.py)

```python
skills_enabled: bool = True
skills_discovery_paths: list[Path] = [Path.cwd() / "skills"]  # Default: ./skills
skills_max_size_mb: int = 100
skills_load_timeout: int = 30  # seconds
```

### TOML Example

```toml
[skills]
enabled = true
discovery_paths = ["./skills", "~/.alphaseek/skills"]
max_skill_size = 100  # MB
load_timeout = 30     # seconds
```

### Discovery Priority (later paths override earlier)

1. **Default skills:** `alphaseek/data/skills/` (bundled with package)
2. **User skills:** `~/.alphaseek/skills/`
3. **Cursor interop:** `~/.cursor/skills/`
4. **Project-local:** `./skills/` (highest priority)

> **Note:** Discovery paths are independent of `filesystem_allowed_paths`. Skills are loaded via internal privileged code.

## 6) CLI Commands

**Available commands:**

```bash
# List all discovered skills
alphaseek --list-skills

# Show specific skill info
alphaseek --show-skill <skill-id>

# Filter to enabled skills only
alphaseek --list-skills --skills-enabled-only
```

**Not implemented:** `--enable-skill`, `--disable-skill`, `--install-skill`, `--uninstall-skill` — skills are always enabled when discovered.

## 7) Creating Custom Skills

Steps to add a custom skill:
- Create a directory under a discovery path: ./skills/python/refactoring
- Add SKILL.md with frontmatter as shown above
- Edit the body with guidance, use cases, and examples
- The SkillLoader parses metadata; the content is injected into prompts when the skill is active.
- Enable globally or per-session via CLI or API.

Example flow (high level):
- Create: alphaseek skills create python/refactoring
- Edit: skills/python-refactoring/SKILL.md with metadata/content
- Discover: Alphaseek detects the skill via discovery_paths
- Use: Start a session with the skill enabled; its content is injected into prompts.

## 8) Integration with Agent Prompts

- When a session has active_skills, SkillManager loads Skill objects.
- The Agent builds its system prompt by injecting each Skill's SKILL.md content in a dedicated section.
- Content is wrapped with <skill id=... version=...> ... </skill> and contained in an <available_skills> block for clarity.

Example snippet:
```
<available_skills>
<skill id="python/refactoring" version="1.2.0"> ... </skill>
</available_skills>
```

## 9) Example Skill (SKILL.md) — Reference

The Run Script Skill (see RUN_SCRIPT_SKILL.md) provides a complete SKILL.md frontmatter example and usage.

Minimal frontmatter example:
```
---
name: Run Script
version: 2.0.0
description: Execute code snippets remotely via Flame
author: Alphaseek Team
license: MIT
repository: ""
tags: [flame, execution, scripts]
dependencies: ["flamepy"]
compatibility:
  alphaseek: ">=0.1.0"
---
```

Body describes usage, languages, and examples. See RUN_SCRIPT_SKILL.md for a full reference.

## 10) References and Cross-links

- Agent Skills specification: https://agentskills.io/specification
- Architecture references in SKILLS_IMPLEMENTATION_SUMMARY.md and discovery docs
- RUN_SCRIPT_SKILL.md for an extended example

This document is the consolidated reference for the Alphaseek skills system.
