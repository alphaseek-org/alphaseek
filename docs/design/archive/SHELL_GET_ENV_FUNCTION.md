# Shell.get_env Function Implementation - 2026-02-02

## Summary

Added a new `shell.get_env` function to retrieve environment variables and updated the weather skill to prominently feature this function for API key retrieval.

## Motivation

**Problem:** The weather skill (and potentially other API-based skills) needed a standard way to retrieve API keys and other configuration from environment variables.

**Solution:** Create a built-in `shell.get_env` function that:
1. Provides a safe, standardized way to read environment variables
2. Works with the AI agent's function calling mechanism
3. Returns structured results with clear success/failure indicators
4. Can be used by all skills that need environment configuration

## Changes Made

### 1. Created Shell Functions Module

**File:** `alphaseek/functions/shell.py`

**New function:** `get_env(config, name, default=None)`

**Features:**
- Retrieves environment variable by name
- Supports optional default value
- Returns structured result with `success`, `name`, `value`, and `found` fields
- Comprehensive error handling
- Logging for debugging and monitoring

**Example Usage:**
```python
# Get API key
result = get_env(config, "OPENWEATHER_API_KEY")
# → {"success": true, "name": "OPENWEATHER_API_KEY", "value": "abc123...", "found": true}

# Get with default
result = get_env(config, "LOG_LEVEL", default="INFO")
# → {"success": true, "name": "LOG_LEVEL", "value": "INFO", "found": false}

# Variable not found
result = get_env(config, "MISSING_VAR")
# → {"success": true, "name": "MISSING_VAR", "value": null, "found": false}
```

**Return Structure:**
```json
{
  "success": true,
  "name": "VARIABLE_NAME",
  "value": "variable_value",
  "found": true
}
```

Or if not found:
```json
{
  "success": true,
  "name": "VARIABLE_NAME",
  "value": null,
  "found": false
}
```

### 2. Registered Function in FunctionManager

**File:** `alphaseek/functions/manager.py`

**Updates:**
- Imported `get_env` from `alphaseek.functions.shell`
- Registered as `shell.get_env` in `_register_builtin_functions()`
- Updated docstring to mention shell functions

**Function Schema:**
```json
{
  "name": "shell.get_env",
  "description": "Get an environment variable value. Use this to retrieve API keys, configuration values, or other environment variables.",
  "parameters": {
    "type": "object",
    "properties": {
      "name": {
        "type": "string",
        "description": "Name of the environment variable to retrieve (e.g., 'OPENWEATHER_API_KEY', 'PATH')"
      },
      "default": {
        "type": "string",
        "description": "Optional default value to return if the environment variable is not set"
      }
    },
    "required": ["name"]
  }
}
```

### 3. Updated Weather Skill Documentation

**File:** `skills/weather/SKILL.md`

**Version:** 2.1.0 (from 2.0.0)

**Key Changes:**

#### Metadata
- Added `required_functions: ["shell.get_env", "http_get"]` field
- Updated version to 2.1.0

#### Overview Section
- Added "Required Functions" subsection highlighting `shell.get_env` and `http_get`
- Added emphasis: "Always use `shell.get_env(name="OPENWEATHER_API_KEY")` to get the API key"

#### How to Use Section
- **Step 1** now explicitly shows using `shell.get_env`:
  ```
  shell.get_env(name="OPENWEATHER_API_KEY")
  ```
- Shows expected return structure
- Clear instructions for handling missing API key

#### API Schema Section
- Added section on how to get the API key using `shell.get_env`
- Step-by-step instructions for key retrieval

#### Usage Instructions Section
- Complete example flow showing both function calls:
  1. `shell.get_env(name="OPENWEATHER_API_KEY")`
  2. `http_get(url="...")`
- Shows actual function call syntax
- Shows expected responses

#### Version History
- Added 2.1.0 entry documenting the changes

## Benefits

### For AI Models
1. **Clear Pattern:** Standard way to get environment variables
2. **Type Safety:** Structured return values that can be validated
3. **Error Handling:** Clear success/failure indicators
4. **Discovery:** Function appears in system prompt with clear description

### For Users
1. **Consistency:** Same pattern across all skills that need environment variables
2. **Security:** Environment variables remain secure (not logged or exposed)
3. **Simplicity:** No need to modify code or config files

### For Developers
1. **Reusability:** Can be used by any skill that needs environment variables
2. **Extensibility:** Easy to add more shell functions (e.g., `get_cwd`, `list_env`)
3. **Maintainability:** Single implementation for all environment variable access
4. **Testing:** Easy to mock and test

## Design Decisions

### Function Naming: `shell.get_env`

**Why use dot notation?**
- Groups related functions together (future: `shell.get_cwd`, `shell.run`, etc.)
- Makes it clear this is a system/shell operation
- Follows common patterns from other tools (e.g., `os.getenv` in Python)

**Alternatives considered:**
- `get_env` (too generic, could conflict with other uses)
- `env.get` (less intuitive, "env" is not a common namespace)
- `get_environment_variable` (too verbose)

### Return Structure

**Why `found` boolean instead of relying on `value != null`?**
- Explicit differentiation between "not found" and "found but empty"
- Environment variables can be set to empty string: `export VAR=""`
- Makes code more readable: `if result["found"]` vs `if result["value"] is not None`

**Why always `success: true` even when not found?**
- Not finding a variable is not an error - it's a valid result
- Allows distinguishing between system errors and "variable not set"
- Consistent with HTTP functions pattern

### Integration with Weather Skill

**Why prominently feature `shell.get_env` in the skill?**
1. **Learning by Example:** Weather skill is a template for other HTTP API skills
2. **Common Pattern:** Many skills will need API keys from environment
3. **Best Practice:** Emphasizing the correct way to retrieve secrets
4. **Discoverability:** Makes it clear this function exists and should be used

## Usage Examples

### Basic Usage
```python
# AI agent function call
result = manager.execute("shell.get_env", {"name": "OPENWEATHER_API_KEY"})

if result["success"] and result["found"]:
    api_key = result["value"]
    # Use api_key in HTTP request
else:
    # Inform user to set the environment variable
```

### With Default Value
```python
result = manager.execute("shell.get_env", {
    "name": "WEATHER_UNITS",
    "default": "metric"
})
units = result["value"]  # Will be "metric" if not set
```

### Error Handling
```python
result = manager.execute("shell.get_env", {"name": "API_KEY"})

if not result["success"]:
    # System error occurred
    error_message = result["error"]
    
elif not result["found"]:
    # Variable not set - inform user
    print("Please set API_KEY environment variable")
    
else:
    # Success - use the value
    api_key = result["value"]
```

## Testing Recommendations

### Unit Tests for `shell.get_env`

```python
def test_get_env_found():
    """Test retrieving existing environment variable."""
    os.environ["TEST_VAR"] = "test_value"
    result = get_env(config, "TEST_VAR")
    assert result["success"] == True
    assert result["found"] == True
    assert result["value"] == "test_value"

def test_get_env_not_found():
    """Test retrieving non-existent variable."""
    result = get_env(config, "NONEXISTENT_VAR")
    assert result["success"] == True
    assert result["found"] == False
    assert result["value"] == None

def test_get_env_with_default():
    """Test default value when variable not found."""
    result = get_env(config, "MISSING_VAR", default="default_value")
    assert result["success"] == True
    assert result["found"] == False
    assert result["value"] == "default_value"

def test_get_env_empty_string():
    """Test variable set to empty string."""
    os.environ["EMPTY_VAR"] = ""
    result = get_env(config, "EMPTY_VAR")
    assert result["success"] == True
    assert result["found"] == True
    assert result["value"] == ""
```

### Integration Tests

```python
def test_weather_skill_uses_get_env():
    """Test that weather skill properly uses shell.get_env."""
    # Set up environment
    os.environ["OPENWEATHER_API_KEY"] = "test_key_123"
    
    # Simulate AI calling the functions
    # 1. Get API key
    key_result = manager.execute("shell.get_env", {"name": "OPENWEATHER_API_KEY"})
    assert key_result["found"] == True
    
    # 2. Make HTTP request with key
    url = f"https://api.openweathermap.org/data/2.5/weather?q=London&appid={key_result['value']}"
    http_result = manager.execute("http_get", {"url": url})
    # ... verify HTTP call was made correctly
```

## Security Considerations

### Safe Environment Access
- No arbitrary code execution
- Read-only access to environment
- No way to set or modify environment variables
- Logged at INFO level but values are not exposed in logs

### API Key Handling
- Keys retrieved from environment, never hardcoded
- Not stored in session data or logs
- Passed directly to HTTP functions, not exposed to user
- Follows principle of least privilege

### Future Enhancements

If write access is needed in the future:
- Create separate `shell.set_env` function
- Require explicit permission via config flag
- Add validation for allowed variable names
- Consider security implications carefully

## Future Enhancements

### Additional Shell Functions

**Potential additions to `alphaseek/functions/shell.py`:**

1. **`shell.get_cwd`** - Get current working directory
   ```python
   result = shell.get_cwd()
   # → {"success": true, "path": "/home/user/project"}
   ```

2. **`shell.list_env`** - List all environment variables (filtered)
   ```python
   result = shell.list_env(prefix="OPENWEATHER_")
   # → {"success": true, "variables": {"OPENWEATHER_API_KEY": "***", ...}}
   ```

3. **`shell.check_command`** - Check if command exists
   ```python
   result = shell.check_command(name="git")
   # → {"success": true, "found": true, "path": "/usr/bin/git"}
   ```

### Enhanced Weather Skill

1. **Cache Management:** Use environment variables for cache configuration
2. **Rate Limiting:** Configure rate limits via environment
3. **Multiple Providers:** Support multiple weather APIs based on environment config

### Other Skills Using `shell.get_env`

Skills that could benefit:
- GitHub skill (GITHUB_TOKEN)
- Database skill (DATABASE_URL)
- Cloud services (AWS_ACCESS_KEY, etc.)
- Email skill (SMTP credentials)
- Any third-party API integration

## Migration Guide

### For Existing Skills

**Before (manual environment access in Python):**
```python
import os
api_key = os.getenv("API_KEY")
```

**After (using shell.get_env function):**
```markdown
## Step 1: Get API Key

Use `shell.get_env(name="API_KEY")` to retrieve the API key.

If `found` is false, inform the user to set the environment variable.
```

### For New Skills

1. Add `required_functions: ["shell.get_env"]` to skill metadata
2. Document the required environment variables in Prerequisites
3. Show example usage of `shell.get_env` in "How to Use" section
4. Include function call in example usage flow

## Files Modified

1. **`alphaseek/functions/shell.py`** (NEW)
   - Created shell functions module
   - Implemented `get_env` function
   - 84 lines of code

2. **`alphaseek/functions/manager.py`**
   - Lines 53-59: Updated docstring and imports
   - Lines 232-251: Registered `shell.get_env` function

3. **`skills/weather/SKILL.md`**
   - Line 3: Updated version to 2.1.0
   - Line 9: Added `required_functions` field
   - Lines 17-27: Updated overview with required functions
   - Lines 29-43: Added prerequisites
   - Lines 47-64: Updated "How to Use" with shell.get_env
   - Lines 72-78: Updated API schema section
   - Lines 177-195: Updated usage instructions with example flow
   - Lines 234-237: Updated version history

## References

- **Function Manager:** `alphaseek/functions/manager.py`
- **Shell Functions:** `alphaseek/functions/shell.py`
- **Weather Skill:** `skills/weather/SKILL.md`
- **HTTP Functions:** `alphaseek/functions/http.py`
- **Filesystem Functions:** `alphaseek/functions/filesystem.py`

## Related Documentation

- **Skills Update (2026-02-02):** `docs/design/SKILLS_UPDATE_2026-02-02.md`
- **Function Implementation:** `docs/design/IMPLEMENTATION_SUMMARY.md`
- **Provider Implementation:** `docs/design/PROVIDER_IMPLEMENTATION.md`

## Author

AI Assistant (Cursor)

## Date

2026-02-02
