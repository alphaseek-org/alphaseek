"""Skill function executor for Alphaseek."""

import importlib.util
import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class SkillExecutor:
    """Executes skill functions from model responses."""

    def __init__(self, skills_dir: Path):
        """Initialize skill executor.

        Args:
            skills_dir: Directory containing skills
        """
        self.skills_dir = skills_dir
        self._loaded_modules: dict[str, Any] = {}

    def parse_function_calls(self, response: str) -> list[dict[str, Any]]:
        """Parse function calls from model response.

        Args:
            response: Model response potentially containing function calls

        Returns:
            List of function call dictionaries with keys: skill_id, function_name, args
        """
        # Pattern: <function name="function_name" args="{'arg': 'value'}">
        pattern = r'<function\s+name="([^"]+)"\s+args="({[^"]*})"\s*>'

        calls = []
        for match in re.finditer(pattern, response):
            function_name = match.group(1)
            args_str = match.group(2)

            try:
                # Parse args JSON
                args = json.loads(args_str.replace("'", '"'))

                # Extract skill ID from context (look for <skill id="..."> before the function call)
                skill_pattern = r'<skill\s+id="([^"]+)"[^>]*>.*?' + re.escape(match.group(0))
                skill_match = re.search(skill_pattern, response[: match.end()], re.DOTALL)
                skill_id = skill_match.group(1) if skill_match else None

                calls.append(
                    {
                        "skill_id": skill_id,
                        "function_name": function_name,
                        "args": args,
                        "full_match": match.group(0),
                    }
                )
                logger.debug(f"[EXECUTOR] Parsed function call: {function_name}({args})")
            except (json.JSONDecodeError, AttributeError) as e:
                logger.warning(f"[EXECUTOR] Failed to parse function call: {e}")
                continue

        return calls

    def load_skill_module(self, skill_path: Path) -> Any:
        """Load Python module from skill directory.

        Args:
            skill_path: Path to skill directory

        Returns:
            Loaded module object or None if not found
        """
        # Look for example.py or main.py in skill directory
        for filename in ["example.py", "main.py", "__init__.py"]:
            module_path = skill_path / filename
            if module_path.exists():
                if str(module_path) in self._loaded_modules:
                    return self._loaded_modules[str(module_path)]

                try:
                    spec = importlib.util.spec_from_file_location(
                        f"skill_{skill_path.name}", module_path
                    )
                    if spec and spec.loader:
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        self._loaded_modules[str(module_path)] = module
                        logger.info(f"[EXECUTOR] Loaded module from {module_path}")
                        return module
                except Exception as e:
                    logger.error(f"[EXECUTOR] Failed to load module {module_path}: {e}")
                    continue

        return None

    def execute_function(
        self, skill_id: str, function_name: str, args: dict[str, Any]
    ) -> tuple[bool, str]:
        """Execute a skill function.

        Args:
            skill_id: Skill identifier
            function_name: Name of function to call
            args: Function arguments as dictionary

        Returns:
            Tuple of (success: bool, result: str)
        """
        logger.info(f"[EXECUTOR] Executing {skill_id}.{function_name}({args})")

        # Find skill directory
        skill_path = None
        if self.skills_dir.exists():
            for item in self.skills_dir.iterdir():
                if item.is_dir() and skill_id in item.name:
                    skill_path = item
                    break

        if not skill_path:
            error = f"Skill directory not found for: {skill_id}"
            logger.error(f"[EXECUTOR] {error}")
            return (False, error)

        # Load skill module
        module = self.load_skill_module(skill_path)
        if not module:
            error = f"Could not load Python module for skill: {skill_id}"
            logger.error(f"[EXECUTOR] {error}")
            return (False, error)

        try:
            # Look for the function in the module
            # Try different class names (WeatherAPI, API, Main, etc.)
            for class_name in ["WeatherAPI", "API", "SkillAPI", "Main"]:
                if hasattr(module, class_name):
                    api_class = getattr(module, class_name)

                    # Try to instantiate the class
                    try:
                        api_instance = api_class()
                    except (ValueError, TypeError) as init_error:
                        # Class initialization failed (e.g., missing API key)
                        error_msg = str(init_error)
                        logger.warning(
                            f"[EXECUTOR] Failed to initialize {class_name}: {error_msg[:100]}..."
                        )
                        return (False, error_msg)

                    if hasattr(api_instance, function_name):
                        func = getattr(api_instance, function_name)
                        logger.debug(f"[EXECUTOR] Found {function_name} in {class_name}")

                        # Call the function
                        result = func(**args)
                        logger.info("[EXECUTOR] ✓ Function executed successfully")

                        # Format result as JSON string
                        result_str = json.dumps(result, indent=2)
                        return (True, result_str)

            # Function not found in any class
            error = f"Function '{function_name}' not found in skill module"
            logger.error(f"[EXECUTOR] {error}")
            return (False, error)

        except Exception as e:
            error = f"Error executing function: {e}"
            logger.error(f"[EXECUTOR] {error}", exc_info=True)
            return (False, error)

    def process_response(self, response: str) -> tuple[bool, str]:
        """Process model response and execute any function calls.

        Args:
            response: Model response text

        Returns:
            Tuple of (has_calls: bool, modified_response: str)
            If has_calls is True, modified_response has function results inserted
        """
        # Parse function calls
        function_calls = self.parse_function_calls(response)

        if not function_calls:
            logger.debug("[EXECUTOR] No function calls found in response")
            return (False, response)

        logger.info(f"[EXECUTOR] Found {len(function_calls)} function call(s) to execute")

        # Execute each function and collect results
        modified_response = response
        for call in function_calls:
            success, result = self.execute_function(
                call["skill_id"], call["function_name"], call["args"]
            )

            # Replace function call markup with result
            if success:
                replacement = f"""<function_result success="true">
```json
{result}
```
</function_result>"""
            else:
                # Format error message nicely
                replacement = f"""<function_result success="false">
{result}
</function_result>"""

            modified_response = modified_response.replace(call["full_match"], replacement)

        logger.info(f"[EXECUTOR] Executed {len(function_calls)} function(s)")
        return (True, modified_response)
