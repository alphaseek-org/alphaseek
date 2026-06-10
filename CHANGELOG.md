# Changelog

**Alphaseek - An Open AI Assistant with [Flame](https://github.com/xflops/flame)** 🔥

All notable changes to Alphaseek will be documented in this file.

Alphaseek is built on top of the [Flame](https://github.com/xflops/flame) project, enhancing it with multi-provider support, session persistence, and a beautiful terminal UI.

## [Unreleased]

### Changed
- **Enhanced Team Member Profiles**: Updated all 5 team member INTRO.md files with richer character definitions
  - **alice** (dev): Senior backend developer focused on design patterns and performance optimization
  - **charlie** (dev): Senior backend developer specializing in error handling, multi-threading, and security
  - **bob** (arch): Senior distributed systems architect with cross-component design expertise and strong communication skills for use case summarization
  - **diana** (qa): Senior QA engineer (10 years) focused on negative cases, Python expert for building testing tools
  - **klaus** (tpm): TPM from China with dev background, deadline-focused, excellent at communication and summarizing requirements from end users

- **Developer Role Workflow Clarification**: Added explicit workflow for external repository changes
  - Must clone external repos before modifying (using `github_clone`)
  - Write to local cloned directory, not repo-like paths
  - Create PRs for changes to external repos
  - Added clear "NEVER DO" and "ALWAYS DO" guidance

### Fixed
- **Truncated Tool Call Arguments**: Improved error handling when models return malformed/truncated JSON in tool call arguments
  - Added JSON repair for common truncation issues (missing braces, unterminated strings)
  - Returns proper error to model instead of failing with empty arguments
  - Prevents cascading failures in LiteLLM proxy when tool calls have invalid JSON

### Added
- **GitHub Bridge Team Skills**: Implemented comprehensive skills and enhanced role specifications for GitHub issue resolution
  - **New Skills:**
    - `project_management` - Workflow templates, loop control (max 3 rounds), history summarization for TPM role
    - `system_design` - HLD/LLD templates, code review patterns, technical arbitration for Architect role
    - `github_bridge` - GitHub comment conventions, PR workflows, status emoji standards
  - **Enhanced Role Specifications:**
    - **TPM**: Issue ownership, loop control enforcement, history management, team coordination workflow
    - **Architect**: Motivation/background analysis, HLD creation, LLD/code/test plan review, technical arbitration
    - **Developer**: LLD creation, mandatory unit tests, mandatory documentation, code review responsibilities
    - **QA**: Test plan aligned with HLD/LLD, e2e test implementation, CI maintenance, no-ignored-failures policy
  - Skills provide procedural knowledge for autonomous GitHub issue resolution
  - Role SPECs now include detailed workflows, output formats, and anti-patterns
  - See `docs/design/github_bridge_team_skills.md` for full design specification

- **Bridge Daemon Mode**: Run GitHub bridges as background daemons
  - `--daemon` flag for `--start-bridge` command
  - Process forking and detachment from terminal (Unix-like systems)
  - PID file management at `~/.alphaseek/bridges/bridge.pid`
  - `--stop-bridge` command to gracefully stop daemon using PID file
  - Enhanced `--show-bridge-status` to check daemon running state
  - Automatic log redirection to file in daemon mode
  - Graceful shutdown with SIGTERM, forced shutdown with SIGKILL
  - Full support for macOS/Linux, Windows users should use `start /B` alternative

- **Full-Screen Step-by-Step Setup Wizard**: Interactive setup experience with superior UX
  - Beautiful Textual-based UI that takes over the entire terminal
  - **Step-by-step flow** - Shows one step at a time for focused configuration
  - **Auto-advance on selection** - Press Enter on radio button → automatically advances to next step
  - **Smart focus management** - Focus automatically moves to input/selection area (not buttons)
  - **Current configuration pre-loaded** - All previous selections are highlighted by default
  - **Previous/Next navigation** - Move back and forth between steps
  - Progress indicator showing "Step X of 6"
  - Real-time validation before advancing to next step
  - Modern, professional interface with header, footer, and styled components
  - `--setup` now exclusively uses full-screen UI
  - Fully keyboard navigable with Tab, arrow keys, and Enter
  - Graceful cancellation with Escape or Ctrl+C
  - "Finish & Save" button on final step
  - 50% reduction in keystrokes needed to complete setup

### Changed
- **Setup Wizard Simplified**: `--setup` now exclusively uses the full-screen UI
  - Removed confusing multiple setup methods
  - Single, consistent setup experience
  - Cleaner codebase without redundant implementations
  - One less dependency (`questionary` removed)

### Removed
- **Simple Setup Wizard**: Removed `questionary`-based line-by-line setup
  - Deleted `cmd_setup()` function from CLI
  - Removed `--setup-simple` and `--setup-ui` flags
  - Removed `questionary` dependency from `pyproject.toml`
  - `--setup` now exclusively uses the full-screen Textual UI
  - Simplified codebase by removing redundant setup methods

- **DeepSeek Provider**: Removed DeepSeek provider implementation and all related code
  - Deleted `alphaseek/providers/deepseek.py`
  - Removed from provider factory, CLI setup wizard, and configuration options
  - Removed DeepSeek-specific documentation and bug fixes
  - Updated tests to remove DeepSeek references
  - Users should migrate to OpenAI, Kimi, or Custom provider options

### Added - HTTP Functions
- ✅ **HTTP GET/POST/PUT/DELETE Functions**: Built-in HTTP functions for AI agents to interact with web APIs
  - `http_get` - Retrieve data from URLs
  - `http_post` - Send data to URLs (JSON or raw body)
  - `http_put` - Update data at URLs
  - `http_delete` - Remove data at URLs
- ✅ **Security Features**:
  - URL validation (http/https only)
  - Optional domain whitelisting (exact and wildcard matching)
  - Configurable request timeouts
  - Safe error handling
- ✅ **Configuration**: `[functions.http]` section in config with `allowed_domains` and `timeout`
- ✅ **Examples**: Complete demo in `examples/http_demo.py`
- ✅ **Tests**: 13 comprehensive tests covering all scenarios
- ✅ **Documentation**: Full guide in `docs/design/HTTP_FUNCTIONS.md`

### Fixed
- **Kimi K2.5 Model Support** (Critical): Fixed "no response" issue with kimi-k2.5 model through multiple updates:
  1. **Parameter Compatibility**: kimi-k2.5 requires strict parameter values (temperature=1.0, top_p=0.95) and will error if other values are sent. Updated provider to use model defaults instead of user config.
  2. **Modern Tools Format**: kimi-k2.5 and kimi-k2 models require modern `tools` format (not legacy `functions`). Updated to auto-detect model type and use correct format.
  3. **Tool Calls Response Handling**: kimi-k2.5 returns `tool_calls` in response (not `function_call`). Added dual-format support.
  4. **Thinking Mode Conflict**: kimi-k2.5 has "thinking" mode enabled by default, which conflicts with tool calling (requires `reasoning_content` field). Now automatically disables thinking when tools are present using `extra_body` parameter (OpenAI SDK doesn't support `thinking` directly).
  5. **Multi-Step Tool Calling**: Implemented support for sequential tool calls where the model calls multiple tools before generating the final response (e.g., read_fs → get_env → http_get → final answer). The implementation now properly includes tools in continuation requests to allow the model to make additional function calls as needed. Previously only supported single tool call per turn.
  5. Added `kimi-k2.5` as default/recommended model for Kimi provider (released Jan 2026).
  - **Breaking**: Older moonshot-v1 models still use legacy format, kimi-k2/k2.5 use modern format
- **DeepSeek Text-Based Function Calls** (Critical): Fixed chat hanging when DeepSeek generates function calls as text (DSML format) instead of using proper tool_calls API. Implemented two-part solution: (1) Added DeepSeek-specific system prompt instructions to prevent DSML output, and (2) Added backup parser to detect and convert text-based function calls to OpenAI format. Functions now work correctly with DeepSeek provider. See `docs/bugs/DEEPSEEK_TEXT_FUNCTION_CALLS.md` for details.
- **Filesystem Access for Skills**: Clarified and documented that `read_fs` can access skill files. The `filesystem_allowed_paths` defaults to current directory (project root) when empty, which includes the `skills/` directory. Added explicit defaults and `__post_init__` for better clarity. See `docs/bugs/FILESYSTEM_SKILLS_ACCESS.md` for details.
- **Skill Path Confusion**: Fixed DeepSeek confusion about skill file paths. Changed system prompt to show relative paths (e.g., `skills/weather/SKILL.md`) with exact function call syntax (`read_fs(path="...")`). Added clearer usage guidelines. See `docs/bugs/SKILL_PATH_CONFUSION.md` for details.
- **DeepSeek Function Name Pattern Violation** (Critical): Fixed backend error causing "no response from model" when using DeepSeek provider. DeepSeek requires function names to match pattern `^[a-zA-Z0-9_-]+$` (no dots allowed). Renamed `shell.get_env` to `get_env` to comply. Updated all references in code and documentation. See `docs/bugs/DEEPSEEK_FUNCTION_NAME_FIX.md` for details.
  - **Breaking Change**: Skills using `shell.get_env` must update to `get_env`
- **Function Calling Now Fully Working**: Fixed two critical issues preventing function calling:
  1. **System Prompt Issue**: Models didn't know they could use functions. Fixed by enhancing `_build_system_prompt()` to dynamically include function information. See `docs/bugs/FUNCTION_CALLING_SYSTEM_PROMPT_FIX.md`
  2. **Tools Format Issue**: Providers were using legacy `functions` format instead of modern `tools` format required by DeepSeek and modern OpenAI. Updated all providers to use correct format. See `docs/bugs/TOOLS_FORMAT_UPDATE.md`
  - Result: Function calling (read_fs, write_fs, HTTP functions) now works end-to-end!
- **Setup Option 2 (Config File) Now Works**: Fixed critical bug where selecting option 2 during `alphaseek --setup` did not persist the API key to the config file. Added comprehensive test suite to verify fix. See `docs/bugs/BUGFIX_CONFIG_SAVE.md` for details.
- **Provider Test**: Fixed incorrect method name in `test_provider_handle_function_call_mock` (was calling `_handle_function_call`, corrected to `_execute_function_call`)

### Changed
- **Testing Framework**: Migrated to pytest for all tests
  - Added pytest configuration in `pyproject.toml`
  - Added coverage reporting with pytest-cov
  - Created comprehensive testing documentation in `tests/README.md`
  - Current test status: 12 tests passing, 31% code coverage
- **Documentation Organization**: Major reorganization for cleaner root directory
  - **Root now contains ONLY**: README.md, QUICKSTART.md, SLOGAN.md, ABOUT_ALPHASEEK.md, CHANGELOG.md, AGENTS.md
  - Created `docs/bugs/` for bug fix documentation
  - Created `docs/templates/` for documentation templates
  - Created `docs/testing/` for testing documentation
  - Created `docs/project/` for project-level docs (Flame integration)
  - Created `docs/meta/` for meta-documentation (docs about docs)
  - All technical and generated docs now properly organized in `docs/`

### Documentation
- **Filesystem Functions**: Improved documentation for `read_fs`/`write_fs` relative path handling
  - Added `[functions.filesystem]` section to `config_example.toml`
  - Updated function docstrings to clarify relative path resolution against `base_path`
  - Created comprehensive guide: `docs/design/FILESYSTEM_BASE_PATH.md`
  - All relative paths are automatically resolved against `config.filesystem_base_path`
  - Improved security documentation for path validation and allowed_paths

### Added - Multi-Provider Support
- ✅ OpenAI provider (GPT-4, GPT-3.5)
- ✅ Kimi/Moonshot AI provider (moonshot-v1-8k/32k/128k)
- ✅ DeepSeek provider (deepseek-chat, deepseek-coder)
- ✅ Custom OpenAI-compatible provider support
- ✅ Provider abstraction layer with clean interface
- ✅ Provider-specific API key resolution
- ✅ Per-session provider configuration

### Added - Configuration Improvements
- ✅ Interactive setup wizard with provider selection
- ✅ Multiple API key storage options (keyring, config file, env var)
- ✅ Provider-specific keyring storage
- ✅ Enhanced configuration file with provider support
- ✅ Environment variable priority system

### Added - Session Enhancements
- ✅ Provider and model information in session metadata
- ✅ Session listing shows provider and model
- ✅ Each session remembers its provider configuration
- ✅ Backward compatibility with old session format

### Changed - Unified Command Interface ⚡
- ✅ **MAJOR**: Single `alphaseek` command for all operations
- ✅ Merged UI and CLI functionality into one entry point
- ✅ Improved help output with organized argument groups
- ✅ Better command-line argument organization
- ✅ `main.py` now shows deprecation notice but still works

### Fixed - Configuration Persistence
- ✅ Configuration now saves when using keyring storage
- ✅ Provider and model settings always saved to config file
- ✅ API key correctly stored with provider-specific name in keyring
- ✅ Fixed keyring loading to use provider-specific keys

### Documentation
- ✅ Complete provider implementation guide
- ✅ DeepSeek provider documentation
- ✅ Unified command interface guide
- ✅ Updated README with single command usage
- ✅ Migration guide for old commands
- ✅ Configuration examples for all providers

## [0.1.0] - 2026-02-01

### Initial Release
- Basic chat interface with Textual UI
- Session persistence with JSON storage
- OpenAI integration
- Configuration management
- CLI commands for session management

---

## Migration Guide

### From Old Commands

**Before:**
```bash
python main.py                      # Start chat
python -m alphaseek.cli --setup      # Setup
python -m alphaseek.cli --list-sessions  # List sessions
```

**After:**
```bash
alphaseek                     # Start chat
alphaseek --setup            # Setup
alphaseek --list-sessions    # List sessions
```

### API Key Configuration

**Before:**
```bash
export OPENAI_API_KEY='sk-...'
python main.py
```

**After:**
```bash
# Provider-specific keys
export OPENAI_API_KEY='sk-...'
export KIMI_API_KEY='sk-...'
export DEEPSEEK_API_KEY='sk-...'

# Or use setup wizard
alphaseek --setup

# Then just run
alphaseek
```

## Upgrade Instructions

1. **Reinstall dependencies:**
   ```bash
   uv sync
   ```

2. **Run setup to configure provider:**
   ```bash
   alphaseek --setup
   ```

3. **Start using the new command:**
   ```bash
   alphaseek
   ```

4. **Old sessions work automatically** - no migration needed!

## Breaking Changes

**None!** All changes are backward compatible:
- Old `main.py` still works (with deprecation notice)
- Old sessions automatically migrate to new format
- Existing API keys continue to work
- Default provider is OpenAI for existing users

## Statistics

### Code Changes
- **Files created**: 9 (7 providers + 2 docs)
- **Files modified**: 11
- **Lines added**: ~1,500
- **Lines modified**: ~600
- **Total changes**: ~2,100 lines

### Providers
| Provider | Status | Models | Lines of Code |
|----------|--------|---------|---------------|
| OpenAI | ✅ Ready | 5 | 150 |
| Kimi | ✅ Ready | 3 | 140 |
| DeepSeek | ✅ Ready | 2 | 140 |
| Custom | ✅ Ready | User-defined | 130 |
| Anthropic | 🔮 Planned | TBD | - |

## Known Issues

- None currently reported

## Next Release Plans

- [ ] Anthropic Claude provider
- [ ] Streaming responses
- [ ] Cost tracking per provider
- [ ] Provider fallback/switching
- [ ] SQLite storage backend
- [ ] Session encryption at rest
- [ ] Session search and filtering

---

**For detailed changes, see:** `PROVIDER_IMPLEMENTATION.md`, `UNIFIED_COMMAND.md`, `DEEPSEEK_ADDED.md`
