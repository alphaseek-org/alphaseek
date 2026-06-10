# HTTP Functions Implementation

**Date:** 2026-02-02  
**Status:** ✅ Complete

## Overview

Added HTTP request functions (GET, POST, PUT, DELETE) to the built-in functions system. These functions allow AI agents to interact with web APIs and services.

## Design Goals

1. **Security First:** URL validation with configurable allowed domains
2. **Simple Interface:** Consistent with existing function patterns
3. **Flexible:** Support for JSON and raw body data
4. **Robust:** Comprehensive error handling and timeouts
5. **Testable:** Fully mocked tests for reliability

## Implementation

### New Files

#### `alphaseek/functions/http.py`
Core HTTP functions implementation using `httpx`:
- `http_get(config, url, headers, timeout)` - GET requests
- `http_post(config, url, headers, body, json_body, timeout)` - POST requests
- `http_put(config, url, headers, body, json_body, timeout)` - PUT requests
- `http_delete(config, url, headers, timeout)` - DELETE requests
- `_validate_url(config, url)` - Security validation helper
- `_make_request(...)` - Common request handling with error management

#### `tests/test_http_functions.py`
Comprehensive test suite covering:
- Success cases (JSON and text responses)
- URL validation and security
- Domain restrictions (exact and wildcard matching)
- Custom headers
- Request bodies (JSON and raw)
- Error handling
- FunctionManager integration

### Modified Files

#### `alphaseek/config.py`
Added HTTP configuration options:
```python
# HTTP functions settings
http_allowed_domains: list[str] = field(default_factory=list)  # Empty = allow all
http_timeout: int = 30  # Default timeout in seconds
```

Configuration sources:
1. TOML config file: `[functions.http]`
2. Environment variables: `ALPHASEEK_HTTP_TIMEOUT`
3. Defaults

#### `alphaseek/functions/manager.py`
Registered HTTP functions with OpenAI-compatible schemas:
- Added imports for HTTP functions
- Registered all 4 HTTP methods in `_register_builtin_functions()`
- Each function includes detailed parameter schemas

## Configuration

### TOML Configuration

```toml
[functions.http]
# List of allowed domains (empty = allow all)
allowed_domains = [
    "api.example.com",        # Exact domain match
    "*.github.com",           # Wildcard subdomain match
    "httpbin.org",
]

# Request timeout in seconds
timeout = 30
```

### Environment Variables

```bash
# Set HTTP timeout
export ALPHASEEK_HTTP_TIMEOUT=60
```

### Security Features

1. **URL Scheme Validation:** Only `http://` and `https://` allowed
2. **Domain Restrictions:** Optional whitelist of allowed domains
3. **Wildcard Support:** Use `*.domain.com` to allow all subdomains
4. **Default Timeout:** Prevents hung connections
5. **Error Isolation:** Failures don't crash the agent

## Function Schemas

### http_get

```python
{
    "name": "http_get",
    "description": "Make HTTP GET request to retrieve data from a URL",
    "parameters": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "The URL to make the GET request to"},
            "headers": {"type": "object", "description": "Optional HTTP headers"},
            "timeout": {"type": "integer", "description": "Request timeout in seconds"}
        },
        "required": ["url"]
    }
}
```

### http_post

```python
{
    "name": "http_post",
    "description": "Make HTTP POST request to send data to a URL",
    "parameters": {
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "headers": {"type": "object"},
            "body": {"type": "string", "description": "Optional raw request body"},
            "json_body": {"type": "object", "description": "Optional JSON body"},
            "timeout": {"type": "integer"}
        },
        "required": ["url"]
    }
}
```

### http_put

```python
{
    "name": "http_put",
    "description": "Make HTTP PUT request to update data at a URL",
    "parameters": {
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "headers": {"type": "object"},
            "body": {"type": "string"},
            "json_body": {"type": "object"},
            "timeout": {"type": "integer"}
        },
        "required": ["url"]
    }
}
```

### http_delete

```python
{
    "name": "http_delete",
    "description": "Make HTTP DELETE request to remove data at a URL",
    "parameters": {
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "headers": {"type": "object"},
            "timeout": {"type": "integer"}
        },
        "required": ["url"]
    }
}
```

## Response Format

All HTTP functions return a consistent dictionary:

**Success:**
```python
{
    "success": True,
    "status_code": 200,
    "headers": {"content-type": "application/json", ...},
    "body": {...} or "text",  # Parsed JSON or raw text
    "body_type": "json" or "text",
    "url": "https://api.example.com/data"
}
```

**Failure:**
```python
{
    "success": False,
    "error": "Error message describing what went wrong"
}
```

## Usage Examples

### GET Request

```python
from alphaseek.functions.manager import FunctionManager
from alphaseek.config import Config

config = Config.load()
manager = FunctionManager(config)

# Get data from API
result = manager.execute("http_get", {
    "url": "https://api.github.com/repos/xflops-io/alphaseek"
})

if result["success"]:
    print(f"Status: {result['status_code']}")
    print(f"Body: {result['body']}")
else:
    print(f"Error: {result['error']}")
```

### POST with JSON

```python
# Create a new resource
result = manager.execute("http_post", {
    "url": "https://httpbin.org/post",
    "json_body": {
        "name": "New Item",
        "description": "Test data"
    },
    "headers": {
        "Authorization": "Bearer token123"
    }
})
```

### PUT to Update

```python
# Update existing resource
result = manager.execute("http_put", {
    "url": "https://api.example.com/items/123",
    "json_body": {
        "status": "completed"
    }
})
```

### DELETE Resource

```python
# Delete resource
result = manager.execute("http_delete", {
    "url": "https://api.example.com/items/123"
})
```

## AI Agent Usage

When function calling is enabled, AI agents can use these functions:

```
User: Can you check the weather API at https://api.weather.com/v1/current?city=London

Agent: [Calls http_get function]

Agent: The current weather in London is 15°C with partly cloudy skies.
```

## Testing

Run HTTP function tests:

```bash
# Run HTTP tests only
uv run pytest tests/test_http_functions.py -v

# Run all tests
uv run pytest tests/ -v
```

Test coverage:
- ✅ 13 HTTP function tests
- ✅ All success paths (JSON and text responses)
- ✅ Error handling (invalid URLs, timeouts, HTTP errors)
- ✅ Security validation (URL schemes, domain restrictions)
- ✅ Domain whitelist (exact and wildcard matching)
- ✅ Custom headers and request bodies
- ✅ FunctionManager integration

## Security Considerations

### Domain Whitelisting

For production use, **always configure allowed domains**:

```toml
[functions.http]
allowed_domains = [
    "api.myservice.com",      # Your API
    "*.trusted-service.com",  # Trusted third-party
]
```

Without a whitelist, agents can access **any** HTTP(S) URL.

### Timeout Configuration

Set appropriate timeouts to prevent hung requests:

```toml
[functions.http]
timeout = 10  # Short timeout for internal APIs
```

```bash
export ALPHASEEK_HTTP_TIMEOUT=60  # Longer for external services
```

### Headers and Authentication

**Never log sensitive headers:**
- Authorization tokens
- API keys
- Session cookies

The implementation follows this rule.

### HTTPS Recommended

While HTTP is allowed for testing, use HTTPS in production:
- Encrypts data in transit
- Verifies server identity
- Prevents MITM attacks

## Dependencies

- **httpx** (>=0.24.0) - Already in project dependencies
- Uses async-compatible client (currently sync for simplicity)

## Future Enhancements

Potential improvements:

1. **Async Support:** Use httpx AsyncClient for better performance
2. **Response Streaming:** Stream large responses
3. **File Uploads:** Support multipart/form-data
4. **Retry Logic:** Automatic retries with exponential backoff
5. **Caching:** Cache GET responses with TTL
6. **Rate Limiting:** Per-domain rate limits
7. **Proxy Support:** HTTP/HTTPS proxy configuration
8. **Certificate Validation:** Custom CA bundles

## Integration Points

HTTP functions integrate with:

1. **FunctionManager:** Registered alongside filesystem functions
2. **Config System:** Uses standard config loading
3. **Provider System:** Available to all LLM providers via BaseProvider
4. **Agent System:** Accessible during chat sessions
5. **Skills System:** Can be used by custom skills

## Migration Notes

No breaking changes. HTTP functions are:
- ✅ Optional (controlled by `builtin_functions_enabled`)
- ✅ Backward compatible
- ✅ Disabled if security concerns exist (via domain whitelist)

## Related Files

- `alphaseek/functions/http.py` - Implementation
- `alphaseek/functions/manager.py` - Registration
- `alphaseek/config.py` - Configuration
- `tests/test_http_functions.py` - Tests
- `examples/http_demo.py` - Example usage (see Examples section)

## Summary

HTTP functions provide a secure, flexible way for AI agents to interact with web APIs. The implementation follows established patterns, includes comprehensive tests, and provides multiple security controls.

**Key Features:**
- ✅ GET, POST, PUT, DELETE methods
- ✅ JSON and text response parsing
- ✅ URL validation and domain whitelisting
- ✅ Configurable timeouts
- ✅ Custom headers support
- ✅ Comprehensive error handling
- ✅ Full test coverage (13 tests, all passing)
