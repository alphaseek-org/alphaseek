"""HTTP Functions Demo

Demonstrates how to use the built-in HTTP functions for making web requests.
"""

from alphaseek.config import Config
from alphaseek.functions.manager import FunctionManager
from alphaseek.models import AgentSessionContext


def main():
    """Run HTTP functions demo."""
    print("=== Alphaseek HTTP Functions Demo ===\n")

    # Load configuration
    config = Config()
    config.http_timeout = 10
    # For security, you can restrict domains:
    # config.http_allowed_domains = ["httpbin.org", "*.github.com"]

    # Create function manager
    context = AgentSessionContext(config=config)
    manager = FunctionManager(context)
    print(f"Registered functions: {manager.list_functions()}\n")

    # Example 1: Simple GET request
    print("1. GET Request - Fetch public API data")
    print("-" * 50)
    result = manager.execute("http_get", {"url": "https://httpbin.org/get"})

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
        print(f"[OK] Body type: {result['body_type']}")
        print(f"[OK] Response: {result['body']}\n")
    else:
        print(f"[ERROR] Error: {result['error']}\n")

    # Example 2: GET with custom headers
    print("2. GET Request with Headers")
    print("-" * 50)
    result = manager.execute(
        "http_get",
        {
            "url": "https://httpbin.org/headers",
            "headers": {"User-Agent": "Alphaseek/1.0", "X-Custom-Header": "demo-value"},
        },
    )

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
        print(f"[OK] Server received our headers: {result['body'].get('headers', {})}\n")
    else:
        print(f"[ERROR] Error: {result['error']}\n")

    # Example 3: POST with JSON body
    print("3. POST Request with JSON Body")
    print("-" * 50)
    result = manager.execute(
        "http_post",
        {
            "url": "https://httpbin.org/post",
            "json_body": {
                "name": "Alphaseek Demo",
                "type": "HTTP Function Test",
                "timestamp": "2026-02-02",
            },
        },
    )

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
        print(f"[OK] Server received JSON: {result['body'].get('json', {})}\n")
    else:
        print(f"[ERROR] Error: {result['error']}\n")

    # Example 4: POST with raw body
    print("4. POST Request with Raw Body")
    print("-" * 50)
    result = manager.execute(
        "http_post",
        {
            "url": "https://httpbin.org/post",
            "body": "This is raw text data",
            "headers": {"Content-Type": "text/plain"},
        },
    )

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
        print(f"[OK] Server received data: {result['body'].get('data', '')}\n")
    else:
        print(f"[ERROR] Error: {result['error']}\n")

    # Example 5: PUT request
    print("5. PUT Request to Update Data")
    print("-" * 50)
    result = manager.execute(
        "http_put",
        {"url": "https://httpbin.org/put", "json_body": {"status": "updated", "value": 42}},
    )

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
        print(f"[OK] PUT response: {result['body'].get('json', {})}\n")
    else:
        print(f"[ERROR] Error: {result['error']}\n")

    # Example 6: DELETE request
    print("6. DELETE Request")
    print("-" * 50)
    result = manager.execute("http_delete", {"url": "https://httpbin.org/delete"})

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
        print("[OK] DELETE successful\n")
    else:
        print(f"[ERROR] Error: {result['error']}\n")

    # Example 7: Error handling - Invalid URL
    print("7. Error Handling - Invalid URL Scheme")
    print("-" * 50)
    result = manager.execute("http_get", {"url": "ftp://example.com"})

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
    else:
        print(f"[ERROR] Expected error: {result['error']}\n")

    # Example 8: Domain restriction (if configured)
    if config.http_allowed_domains:
        print("8. Domain Restriction Check")
        print("-" * 50)
        result = manager.execute("http_get", {"url": "https://forbidden-domain.com/api"})

        if result["success"]:
            print(f"[OK] Status: {result['status_code']}")
        else:
            print(f"[ERROR] Expected error (domain not allowed): {result['error']}\n")

    # Example 9: GitHub API Example (real-world use case)
    print("9. Real-World Example - GitHub API")
    print("-" * 50)
    result = manager.execute(
        "http_get",
        {
            "url": "https://api.github.com/repos/python/cpython",
            "headers": {"Accept": "application/vnd.github.v3+json"},
        },
    )

    if result["success"]:
        print(f"[OK] Status: {result['status_code']}")
        body = result["body"]
        if isinstance(body, dict):
            print(f"[OK] Repository: {body.get('full_name', 'N/A')}")
            print(f"[OK] Description: {body.get('description', 'N/A')}")
            print(f"[OK] Stars: {body.get('stargazers_count', 0)}")
            print(f"[OK] Language: {body.get('language', 'N/A')}\n")
        else:
            print(f"[OK] Response: {body}\n")
    else:
        print(f"[ERROR] Error: {result['error']}\n")

    print("=== Demo Complete ===")
    print("\nHTTP functions can be used by:")
    print("1. AI agents via function calling")
    print("2. Custom skills for workflows")
    print("3. Direct Python code integration")
    print("\nSecurity tips:")
    print("- Configure http_allowed_domains for production")
    print("- Set appropriate timeouts")
    print("- Use HTTPS when possible")
    print("- Never log sensitive headers (tokens, API keys)")


if __name__ == "__main__":
    main()
