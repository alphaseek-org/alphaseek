# Alphaseek Skills

This directory contains example skills for Alphaseek that demonstrate how to extend agent capabilities using the Agent Skills specification.

## What Are Skills?

Skills are packages of procedural knowledge and domain expertise that agents can discover and use. They follow the [Agent Skills specification](https://agentskills.io/) and are compatible with Cursor, Claude Code, GitHub Copilot, and other AI development tools.

Each skill is a directory containing:
- `SKILL.md` - Main instructions for the agent (required)
- `README.md` - User documentation
- Additional resources (examples, templates, scripts)

## Available Skills

### [weather](./weather/)

Fetch current weather information and forecasts for locations worldwide using the OpenWeather API.

**Features:**
- Current weather conditions for any location
- 5-day weather forecasts
- Multiple temperature units (Celsius, Fahrenheit, Kelvin)
- Query by city name, coordinates, or ZIP code

**Use Cases:**
- Answering "What's the weather in [city]?" questions
- Providing weather forecasts for trip planning
- Comparing weather across multiple locations
- Weather-based recommendations and advice

**Status:** ✅ Ready to use  
**Version:** 1.0.0  
**Dependencies:** httpx  
**API:** OpenWeather API (free tier available)

[View Skill →](./weather/SKILL.md)

## Using Skills

### Discovery-Based Skills

Alphaseek automatically discovers skills from configured discovery paths. No installation needed - just place your skill directory in a discovery path.

```bash
# List all discovered skills
alphaseek --list-skills

# Show detailed info about a skill
alphaseek --show-skill weather

# List only enabled skills
alphaseek --list-skills --skills-enabled-only
```

### Default Discovery Paths

Skills are discovered from:
- `./skills/` - Project-local skills (current directory)
- Custom paths configured in `~/.alphaseek/config.toml`

### Configuration

Add custom discovery paths in your config:

```toml
[skills]
enabled = true
discovery_paths = [
    "./skills",
    "~/my-skills"
]
```

## Creating Your Own Skills

Create a new skill directory with a `SKILL.md` file:

## Skill Structure

Each skill should follow this structure:

```
skill-name/
├── SKILL.md              # Required - agent instructions
├── README.md             # Optional - user documentation
├── example.py            # Optional - working example
└── resources/            # Optional - additional files
    └── templates/
```

### SKILL.md Format

```markdown
---
name: skill-name
version: 1.0.0
description: Brief description and when to use
author: Your Name
tags: [tag1, tag2]
dependencies: ["package1", "package2"]
---

# Skill Name

## Overview
Brief explanation of what the skill does.

## Instructions
Detailed instructions for the agent.

## Examples
Concrete examples showing usage.
```

## Contributing Skills

We welcome contributions of new skills! To contribute:

1. Create your skill following the structure above
2. Test it with Alphaseek
3. Document it thoroughly
4. Submit a pull request

### Skill Guidelines

- **Concise**: Keep SKILL.md under 500 lines
- **Specific**: Clear instructions, not vague guidance
- **Tested**: Include working examples
- **Documented**: Good README for users
- **Secure**: Consider security implications

## Skill Development Resources

- **Agent Skills Specification:** https://agentskills.io/specification
- **Alphaseek Skills Documentation:** [docs/design/skills.md](../docs/design/skills.md)
- **Creating Skills Guide:** See AGENTS.md section on skills
- **Example Skills:** https://github.com/agentskills/agentskills

## Compatibility

Skills in this directory are compatible with:
- ✅ Alphaseek (v0.1.0+)
- ✅ Cursor
- ✅ Claude Code
- ✅ GitHub Copilot
- ✅ Other Agent Skills-compatible tools

---

**Last Updated:** 2026-02-02  
**Skills Count:** 1  
**Maintained By:** Alphaseek Team
