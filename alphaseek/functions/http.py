from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext
logger = logging.getLogger(__name__)


def _validate_url(context: AgentSessionContext, url: str) -> str:
    """Validate URL against allowed domains.

    Security checks:
    1. Check URL scheme (http/https only)
    2. Check against allowed_domains list if configured
    3. Raise ValueError if not allowed

    Args:
        config: Configuration object
        url: URL to validate

    Returns:
        Validated URL

    Raises:
        ValueError: If URL is not allowed
    """
    # Basic URL validation
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"Invalid URL scheme. Only http:// and https:// are allowed: {url}")

    # Check against allowed domains if configured
    config = context.get_config()
    if config and config.http_allowed_domains and config.http_allowed_domains != ["*"]:
        from urllib.parse import urlparse

        parsed = urlparse(url)
        domain = parsed.netloc

        # Check if domain matches any allowed pattern
        allowed = False
        for allowed_pattern in config.http_allowed_domains:
            if allowed_pattern == "*":
                allowed = True
                break
            # Simple pattern matching (exact or wildcard prefix)
            if allowed_pattern.startswith("*."):
                # Wildcard subdomain matching
                base_domain = allowed_pattern[2:]
                if domain == base_domain or domain.endswith(f".{base_domain}"):
                    allowed = True
                    break
            elif domain == allowed_pattern:
                # Exact domain match
                allowed = True
                break

        if not allowed:
            raise ValueError(
                f"Domain '{domain}' is not in allowed domains: {config.http_allowed_domains}"
            )

    return url


async def _make_request(
    context: AgentSessionContext,
    method: str,
    url: str,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,
) -> dict[str, Any]:
    """Make HTTP request with common error handling.

    Args:
        config: Configuration object
        method: HTTP method (GET, POST, PUT, DELETE)
        url: Request URL
        headers: Optional request headers
        body: Optional request body (raw string)
        json_body: Optional JSON request body (will be serialized)
        timeout: Request timeout in seconds (default from config)

    Returns:
        Result dictionary with success, status, headers, body
    """
    try:
        # Validate URL
        url = _validate_url(context, url)

        if token_name:
            from alphaseek.functions.tokens import resolve_token

            token = resolve_token(context, token_name)
            if not token:
                config = context.get_config()
                available = list(getattr(config, "_token_registry", {}).keys()) if config else []
                return {
                    "success": False,
                    "error": f"Token '{token_name}' not found. Available: {available}. "
                    f"Use list_tokens() to see available tokens.",
                }
            headers, url = token.apply_to_request(headers, url)
            logger.debug(f"[{method}] Applied token '{token_name}' authentication")

        # Use config timeout if not specified
        if timeout is None:
            config = context.get_config()
            timeout = config.http_timeout if config else 30

        logger.debug(f"[{method}] Making request to: {url}")

        # Prepare request kwargs
        request_kwargs: dict[str, Any] = {
            "method": method,
            "url": url,
            "headers": headers or {},
            "timeout": timeout,
        }

        # Add body if provided
        # Handle case where LLM passes dict to body instead of json_body
        # Also handle case where LLM passes JSON string instead of dict
        if json_body is not None:
            request_kwargs["json"] = json_body
        elif body is not None:
            if isinstance(body, dict):
                # LLM passed dict to body instead of json_body - auto-convert
                logger.debug(f"[{method}] Auto-converting dict body to json")
                request_kwargs["json"] = body
            elif isinstance(body, str):
                # Check if it's a JSON string that should be parsed
                try:
                    parsed = json.loads(body)
                    if isinstance(parsed, dict):
                        # LLM passed JSON string instead of dict - auto-convert
                        logger.debug(f"[{method}] Auto-converting JSON string body to json")
                        request_kwargs["json"] = parsed
                    else:
                        # Valid JSON but not a dict (e.g., array, string) - send as-is
                        request_kwargs["content"] = body
                        request_kwargs["headers"]["Content-Type"] = "application/json"
                except json.JSONDecodeError:
                    # Not valid JSON - send as raw content
                    request_kwargs["content"] = body
            else:
                request_kwargs["content"] = body

        # Make request
        async with httpx.AsyncClient() as client:
            response = await client.request(**request_kwargs)

        # Parse response
        response_headers = dict(response.headers)

        # Try to parse as JSON, fall back to text
        try:
            response_body = response.json()
            body_type = "json"
        except (ValueError, json.JSONDecodeError):
            response_body = response.text
            body_type = "text"

        logger.info(
            f"[{method}] Request completed: {url} -> {response.status_code} "
            f"({len(response.content)} bytes)"
        )

        return {
            "success": True,
            "status_code": response.status_code,
            "headers": response_headers,
            "body": response_body,
            "body_type": body_type,
            "url": url,
        }

    except ValueError as e:
        # URL validation error
        error = str(e)
        logger.error(f"[{method}] URL validation error: {error}")
        return {
            "success": False,
            "error": error,
        }
    except httpx.TimeoutException as e:
        error = f"Request timeout after {timeout}s: {e}"
        logger.error(f"[{method}] {error}")
        return {
            "success": False,
            "error": error,
        }
    except httpx.HTTPError as e:
        error = f"HTTP error: {e}"
        logger.error(f"[{method}] {error}")
        return {
            "success": False,
            "error": error,
        }
    except Exception as e:
        error = f"Request failed: {e}"
        logger.error(f"[{method}] {error}", exc_info=True)
        return {
            "success": False,
            "error": error,
        }


async def http_get(
    context: AgentSessionContext,
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,
) -> dict[str, Any]:
    """Make HTTP GET request.
    Args:
        config: Configuration object
        url: Request URL
        headers: Optional request headers
        timeout: Request timeout in seconds (default: from config)
        token_name: If provided, inject auth from token registry
    Returns:
        Result dictionary:
        - success: bool
        - status_code: int (HTTP status code, if success)
        - headers: dict (response headers, if success)
        - body: str|dict (response body, if success)
        - body_type: str ("json" or "text", if success)
        - url: str (requested URL, if success)
        - error: str (error message, if not success)
        >>> result = http_get(config, "https://api.example.com/data")
        >>> if result["success"]:
        ...     print(result["body"])
    """
    return await _make_request(
        context=context,
        method="GET",
        url=url,
        headers=headers,
        timeout=timeout,
        token_name=token_name,
    )


async def http_post(
    context: AgentSessionContext,
    url: str,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,
) -> dict[str, Any]:
    """Make HTTP POST request.
    Args:
        config: Configuration object
        url: Request URL
        headers: Optional request headers
        body: Optional request body (raw string)
        json_body: Optional JSON request body (will be serialized)
        timeout: Request timeout in seconds (default: from config)
        token_name: If provided, inject auth from token registry
    Returns:
        Result dictionary:
        - success: bool
        - status_code: int (HTTP status code, if success)
        - headers: dict (response headers, if success)
        - body: str|dict (response body, if success)
        - body_type: str ("json" or "text", if success)
        - url: str (requested URL, if success)
        - error: str (error message, if not success)
        >>> result = http_post(
        ...     config,
        ...     "https://api.example.com/data",
        ...     json_body={"key": "value"}
        ... )
        >>> if result["success"]:
        ...     print(f"Created: {result['status_code']}")
    """
    return await _make_request(
        context=context,
        method="POST",
        url=url,
        headers=headers,
        body=body,
        json_body=json_body,
        timeout=timeout,
        token_name=token_name,
    )


async def http_put(
    context: AgentSessionContext,
    url: str,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,
) -> dict[str, Any]:
    """Make HTTP PUT request.
    Args:
        config: Configuration object
        url: Request URL
        headers: Optional request headers
        body: Optional request body (raw string)
        json_body: Optional JSON request body (will be serialized)
        timeout: Request timeout in seconds (default: from config)
        token_name: If provided, inject auth from token registry
    Returns:
        Result dictionary:
        - success: bool
        - status_code: int (HTTP status code, if success)
        - headers: dict (response headers, if success)
        - body: str|dict (response body, if success)
        - body_type: str ("json" or "text", if success)
        - url: str (requested URL, if success)
        - error: str (error message, if not success)
        >>> result = http_put(
        ...     config,
        ...     "https://api.example.com/data/123",
        ...     json_body={"key": "new_value"}
        ... )
        >>> if result["success"]:
        ...     print(f"Updated: {result['status_code']}")
    """
    return await _make_request(
        context=context,
        method="PUT",
        url=url,
        headers=headers,
        body=body,
        json_body=json_body,
        timeout=timeout,
        token_name=token_name,
    )


async def http_delete(
    context: AgentSessionContext,
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,
) -> dict[str, Any]:
    """Make HTTP DELETE request.
    Args:
        config: Configuration object
        url: Request URL
        headers: Optional request headers
        timeout: Request timeout in seconds (default: from config)
        token_name: If provided, inject auth from token registry
    Returns:
        Result dictionary:
        - success: bool
        - status_code: int (HTTP status code, if success)
        - headers: dict (response headers, if success)
        - body: str|dict (response body, if success)
        - body_type: str ("json" or "text", if success)
        - url: str (requested URL, if success)
        - error: str (error message, if not success)
        >>> result = http_delete(config, "https://api.example.com/data/123")
        >>> if result["success"]:
        ...     print(f"Deleted: {result['status_code']}")
    """
    return await _make_request(
        context=context,
        method="DELETE",
        url=url,
        headers=headers,
        timeout=timeout,
        token_name=token_name,
    )


async def http_patch(
    context: AgentSessionContext,
    url: str,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,
) -> dict[str, Any]:
    """Make HTTP PATCH request.
    Args:
        config: Configuration object
        url: Request URL
        headers: Optional request headers
        body: Optional request body (raw string)
        json_body: Optional JSON request body (will be serialized)
        timeout: Request timeout in seconds (default: from config)
        token_name: If provided, inject auth from token registry
    Returns:
        Result dictionary:
        - success: bool
        - status_code: int (HTTP status code, if success)
        - headers: dict (response headers, if success)
        - body: str|dict (response body, if success)
        - body_type: str ("json" or "text", if success)
        - url: str (requested URL, if success)
        - error: str (error message, if not success)
        >>> result = http_patch(
        ...     config,
        ...     "https://api.example.com/data/123",
        ...     json_body={"state": "closed"}
        ... )
        >>> if result["success"]:
        ...     print(f"Updated: {result['status_code']}")
    """
    return await _make_request(
        context=context,
        method="PATCH",
        url=url,
        headers=headers,
        body=body,
        json_body=json_body,
        timeout=timeout,
        token_name=token_name,
    )
