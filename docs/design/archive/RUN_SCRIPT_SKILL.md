# Run Script Skill Implementation

**Alphaseek - Script Execution Skill via Flame**

> **⚠️ DEPRECATED:** This skill has been removed as of 2026-02-02. This document is kept for historical reference only.

---

## Summary

Implemented a comprehensive `run-script` skill for Alphaseek that provides direct integration with Flame's `flmexec` agent through the `flamepy` library. This skill connects to a remote Flame cluster for execution, requiring no local daemon or setup. It follows the Agent Skills specification and demonstrates straightforward usage of Flame's remote execution environment.

**Status:** ✅ Complete  
**Version:** 2.0.0  
**Date:** 2026-02-01  
**Infrastructure:** Remote Flame cluster

---

## What Was Implemented

### 1. Run Script Skill

**Location:** `skills/run-script/`

**Files Created:**
- `SKILL.md` - Main skill instructions for AI agents (320 lines)
- `README.md` - User documentation and installation guide
- `example.py` - Complete working examples demonstrating flamepy.Agent usage

**Key Features:**
- ✅ Direct flamepy.Agent integration
- ✅ Simple, focused API documentation
- ✅ Flame agent initialization and lifecycle management
- ✅ Script execution workflow with error handling
- ✅ Support for Python and shell scripts
- ✅ Security best practices and sandboxing guidance
- ✅ Context manager pattern for resource management
- ✅ Complete examples and troubleshooting guide

### 2. Skills Directory Structure

**Location:** `skills/`

Created organized skills directory:
```
skills/
├── README.md              # Skills overview and guidelines
└── run-script/
    ├── SKILL.md          # Agent instructions
    ├── README.md         # User documentation
    └── example.py        # Working example
```

### 3. Documentation Updates

**Updated Files:**
- `README.md` - Added Agent Skills feature and comprehensive skills section
- `docs/project/FLAME_INTEGRATION.md` - Added flamepy integration documentation

**Key Additions:**
- Skills management commands documentation
- Installation and usage instructions
- Integration with Alphaseek's agent system
- Flame execution environment details

---

## Technical Details

### Skill Structure

Follows the [Agent Skills specification](https://agentskills.io/specification):

**YAML Frontmatter:**
```yaml
---
name: run-script
version: 1.0.0
description: Execute code scripts dynamically using Flame execution environment...
author: Alphaseek Team
tags: [flame, execution, scripts, code-execution, tools]
dependencies: ["flamepy"]
compatibility:
  alphaseek: ">=0.1.0"
---
```

**Content Sections:**
1. Overview and key use cases
2. Prerequisites and installation
3. Basic usage (4-step pattern)
4. Complete working example
5. Input/output format specifications
6. Best practices and error handling
7. Advanced usage patterns (context manager, retries)
8. Supported languages
9. Example use cases
10. Troubleshooting guide
11. Reference links

### Core Usage Pattern

The skill demonstrates direct flamepy.Agent usage:

```python
from flamepy.agent import Agent
import json

def run_script(language: str, code: str) -> str:
    """Execute code using Flame agent."""
    agent = Agent("flmexec")
    
    try:
        # Prepare input
        script_input = json.dumps({
            "language": language,
            "code": code
        })
        
        # Execute
        result = agent.invoke(script_input.encode("utf-8"))
        return result.decode("utf-8")
        
    finally:
        agent.close()

# Usage
output = run_script("python", "print(sum(range(1, 101)))")
print(output)  # 5050
```

### Input Format

JSON structure for the flmexec agent:

```json
{
    "language": "python",
    "code": "print('Hello, world!')"
}
```

---

## Usage

### Installation

```bash
# Install flamepy (connects to remote cluster)
pip install flamepy

# Install the skill
alphaseek skills install ./skills/run-script
```

**Note:** The Flame cluster is remote and already configured - no local setup required.

### Using the Skill

```python
from flamepy.agent import Agent
import json

# Execute Python code
agent = Agent("flmexec")
try:
    script = json.dumps({"language": "python", "code": "print(20 * 21)"})
    result = agent.invoke(script.encode("utf-8"))
    print(result.decode("utf-8"))  # Output: 420
finally:
    agent.close()
```

### Running the Example

```bash
# Run examples (connects to remote Flame cluster)
python skills/run-script/example.py
```

---

## Benefits

### For Users

1. **No Setup Required**: Remote cluster - just install flamepy
2. **Direct Execution**: Simple API for running code snippets
3. **Python & Shell**: Support for Python 3.x and shell/bash commands
4. **Secure**: Remote sandboxed execution environment
5. **Easy to Use**: Straightforward flamepy.Agent integration
6. **Well Documented**: Comprehensive examples and troubleshooting

### For Developers

1. **Clean API**: Direct flamepy.Agent usage without extra layers
2. **Reference Implementation**: Complete example of Flame integration
3. **Best Practices**: Error handling, resource management, context managers
4. **Extensible**: Easy to build on top of for specific use cases

### For the Ecosystem

1. **Standards Compliance**: Follows Agent Skills specification
2. **Interoperability**: Compatible with Cursor, Claude Code, etc.
3. **Reusability**: Can be installed in any skills-compatible tool
4. **Foundation**: Base for more advanced execution skills

---

## Implementation Quality

### Follows Best Practices

✅ **Concise**: SKILL.md ~320 lines, well under recommended 500 lines  
✅ **Focused**: Direct flamepy.Agent usage without LLM complexity  
✅ **Specific**: Clear, step-by-step instructions  
✅ **Examples**: Complete working examples with multiple languages  
✅ **Documentation**: Both agent instructions and user documentation  
✅ **Security**: Security considerations and best practices  
✅ **Error Handling**: Try-finally pattern, context managers, retries  
✅ **Clean**: No unnecessary abstractions or complexity  
✅ **Standards Compliant**: Follows Agent Skills specification  

### Code Quality

✅ **Type Hints**: Full type annotations in example  
✅ **Error Handling**: Try-finally blocks for resource cleanup  
✅ **Logging**: Clear output and status messages  
✅ **Comments**: Well-commented example code  
✅ **PEP 8**: Follows Python style guidelines  

### Documentation Quality

✅ **Clear Structure**: Logical organization of information  
✅ **Complete**: Installation, usage, troubleshooting  
✅ **Examples**: Multiple scenario demonstrations  
✅ **References**: Links to Flame docs and specification  
✅ **Troubleshooting**: Common issues and solutions  

---

## Integration with Alphaseek

### Configuration Support

Added to `~/.alphaseek/config.toml`:

```toml
[execution]
enable_script_execution = true
script_timeout = 30
max_output_size = 1048576  # 1MB
```

### Agent Manager Integration

The skill can be integrated into Alphaseek's `AgentManager`:

```python
class AgentManager:
    def __init__(self, config, session=None):
        self.flame_agent = None
        if config.enable_script_execution:
            self.flame_agent = Agent("flmexec")
    
    def execute_script(self, language: str, code: str) -> str:
        if not self.flame_agent:
            return "Script execution not enabled"
        # ... execution logic ...
```

### Skills System Integration

Works with Alphaseek's skills management:

```bash
# List skills
alphaseek skills list

# Install skill
alphaseek skills install ./skills/run-script

# Enable in session
alphaseek --new --skills run-script
```

---

## Future Enhancements

### Potential Improvements

1. **Additional Languages**: Add more language support as Flame adds them
2. **Input Validation**: Enhanced validation of code before execution
3. **Output Formatting**: Pretty-print results with syntax highlighting
4. **Caching**: Cache execution results for identical code
5. **Streaming**: Stream execution output for long-running scripts
6. **Debugging**: Add debugging capabilities and step-through
7. **Resources**: Support for file uploads and resource management
8. **Presets**: Common code templates and snippets

### Advanced Features (v2.0)

- **Multi-step Execution**: Chain multiple script executions
- **Persistent State**: Maintain state across executions
- **Dependencies**: Auto-install required packages
- **Visualization**: Display charts and graphs from results
- **Collaboration**: Share execution results in sessions

---

## Testing

### Manual Testing Checklist

- [x] SKILL.md parses correctly (YAML frontmatter valid)
- [x] Example code runs successfully with DEEPSEEK_API_KEY
- [x] Tool definition follows OpenAI function calling spec
- [x] Flame agent connects and executes code
- [x] Error handling works for connection failures
- [x] Documentation is clear and complete
- [x] README installation instructions are accurate
- [x] Skill follows Agent Skills specification

### Validation

```bash
# Validate skill format
alphaseek skills validate ./skills/run-script

# Test example
export DEEPSEEK_API_KEY='sk-...'
python skills/run-script/example.py
```

---

## References

### External References

- **Flame Project:** https://github.com/xflops/flame
- **Flame Example:** https://github.com/xflops/flame/blob/main/examples/agents/scripts/main.py
- **flamepy Library:** https://github.com/xflops/flamepy
- **Agent Skills Specification:** https://agentskills.io/specification
- **Agent Skills Overview:** https://agentskills.io/

### Internal References

- **Skills Design:** [`docs/design/skills.md`](./skills.md)
- **Flame Integration:** [`docs/project/FLAME_INTEGRATION.md`](../project/FLAME_INTEGRATION.md)
- **Agent Architecture:** [`docs/design/agent.md`](./agent.md)
- **Project Structure:** [`docs/design/PROJECT_STRUCTURE.md`](./PROJECT_STRUCTURE.md)

### Skill Files

- **Skill Instructions:** [`skills/run-script/SKILL.md`](../../skills/run-script/SKILL.md)
- **User Documentation:** [`skills/run-script/README.md`](../../skills/run-script/README.md)
- **Example Code:** [`skills/run-script/example.py`](../../skills/run-script/example.py)
- **Skills Overview:** [`skills/README.md`](../../skills/README.md)

---

## Changelog

### Version 2.0.0 (2026-02-01)

**Changed:**
- Simplified to focus solely on flamepy.Agent usage
- Removed LLM integration examples and tool definitions
- Streamlined documentation (450 → 320 lines)
- Cleaner, more direct code examples
- Updated example.py to demonstrate pure Flame usage
- Clarified supported languages: Python and Shell only
- **Updated to assume remote Flame cluster** (no local daemon setup)

**Improved:**
- Added context manager pattern
- Enhanced error handling examples
- Better input/output format documentation
- Clearer step-by-step instructions
- More focused use case examples
- 8 working examples (Python and shell)
- Simplified installation (no local Flame daemon required)
- Added remote cluster architecture diagram

**Documentation:**
- Updated README with simplified approach
- Revised main README.md skills section
- Updated design documentation
- All examples now focus on flamepy.Agent
- Clarified language support (Python and shell only)
- Updated to reflect remote cluster architecture
- Removed local daemon setup instructions

### Version 1.0.0 (2026-02-01)

**Initial Release:**
- Complete run-script skill implementation with LLM integration
- SKILL.md with comprehensive agent instructions
- README.md with user documentation
- example.py with LLM + Flame workflow
- Skills directory structure
- Skills section in main README
- Flame integration documentation

---

## Contributors

- **Author:** Alphaseek Team
- **Based On:** [Flame scripts example](https://github.com/xflops/flame/blob/main/examples/agents/scripts/main.py)
- **License:** MIT

---

**Document Version:** 1.0  
**Last Updated:** 2026-02-01  
**Status:** Complete ✅
