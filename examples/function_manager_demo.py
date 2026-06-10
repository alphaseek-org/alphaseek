"""Demo of FunctionManager usage.

This example demonstrates:
1. Creating a FunctionManager
2. Using built-in functions (read_fs, write_fs)
3. Registering custom functions
"""

from pathlib import Path

from alphaseek.config import Config
from alphaseek.functions.manager import FunctionManager
from alphaseek.models import AgentSessionContext


def main():
    """Demonstrate FunctionManager usage."""
    print("=== FunctionManager Demo ===\n")

    # Create config with current directory as base
    config = Config()
    config.filesystem_base_path = Path.cwd()
    config.filesystem_allowed_paths = [Path.cwd()]

    # Create FunctionManager
    context = AgentSessionContext(config=config)
    manager = FunctionManager(context)
    print(f"   Registered functions: {manager.list_functions()}")
    print()

    # Demo 1: Write a file
    print("2. Writing a test file...")
    result = manager.execute(
        "write_fs",
        {
            "path": "demo_output.txt",
            "content": "Hello from FunctionManager!\nThis is a test file.\n",
        },
    )
    if result["success"]:
        print(f"   [OK] Wrote {result['size']} bytes to {result['path']}")
    else:
        print(f"   [ERROR] {result['error']}")
    print()

    # Demo 2: Read the file back
    print("3. Reading the file back...")
    result = manager.execute("read_fs", {"path": "demo_output.txt"})
    if result["success"]:
        print(f"   [OK] Read {result['size']} bytes")
        print(f"   Content preview: {result['content'][:50]}...")
    else:
        print(f"   [ERROR] {result['error']}")
    print()

    # Demo 3: Register a custom function
    print("4. Registering custom function...")

    def reverse_text(config, text: str) -> dict:
        """Reverse text function."""
        return {
            "success": True,
            "original": text,
            "reversed": text[::-1],
        }

    manager.register(
        name="reverse",
        description="Reverse text",
        parameters={
            "type": "object",
            "properties": {"text": {"type": "string", "description": "Text to reverse"}},
            "required": ["text"],
        },
        implementation=reverse_text,
    )
    print("   [OK] Registered 'reverse' function")
    print(f"   All functions: {manager.list_functions()}")
    print()

    # Demo 4: Execute custom function
    print("5. Executing custom function...")
    result = manager.execute("reverse", {"text": "Hello World"})
    if result["success"]:
        print(f"   Original: {result['original']}")
        print(f"   Reversed: {result['reversed']}")
    print()

    # Demo 5: Get function schemas (for OpenAI API)
    print("6. Getting function schemas (OpenAI format)...")
    schemas = manager.get_schemas()
    print(f"   [OK] Got {len(schemas)} function schemas")
    for schema in schemas[:2]:  # Show first 2
        print(f"     - {schema['name']}: {schema['description']}")
    print()

    # Demo 6: Security - try to access outside allowed paths
    print("7. Testing security (access outside allowed paths)...")
    result = manager.execute("read_fs", {"path": "../../etc/passwd"})
    if not result["success"]:
        print(f"   [OK] Correctly blocked: {result['error']}")
    else:
        print("   [ERROR] Security failed!")
    print()

    # Cleanup
    print("8. Cleaning up...")
    Path("demo_output.txt").unlink(missing_ok=True)
    print("   [OK] Removed test file")
    print()

    print("=== Demo Complete ===")


if __name__ == "__main__":
    main()
