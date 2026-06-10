"""Unit tests for alphaseek.skills.executor.SkillExecutor."""

from __future__ import annotations

import json
from pathlib import Path

from alphaseek.skills.executor import SkillExecutor


class TestSkillExecutorInit:
    def test_init_sets_attributes(self, tmp_path: Path) -> None:
        executor = SkillExecutor(tmp_path)
        assert executor.skills_dir == tmp_path
        assert isinstance(executor._loaded_modules, dict)
        assert executor._loaded_modules == {}


class TestParseFunctionCalls:
    def test_parse_function_calls_valid(self, tmp_path: Path) -> None:
        executor = SkillExecutor(tmp_path)
        func = "<function name=\"get_weather\" args=\"{'city': 'Paris'}\">"
        response = f'<skill id="weather_skill">context</skill> {func}'

        calls = executor.parse_function_calls(response)

        assert len(calls) == 1
        call = calls[0]
        assert call["skill_id"] == "weather_skill"
        assert call["function_name"] == "get_weather"
        assert call["args"] == {"city": "Paris"}
        assert call["full_match"] == func

    def test_parse_function_calls_invalid_json(self, tmp_path: Path) -> None:
        executor = SkillExecutor(tmp_path)
        func = '<function name="get_weather" args="{\'city\': Paris}">'
        response = f'<skill id="weather_skill">context</skill> {func}'

        calls = executor.parse_function_calls(response)
        assert calls == []

    def test_parse_function_calls_no_matches(self, tmp_path: Path) -> None:
        executor = SkillExecutor(tmp_path)
        response = "No function calls here."
        calls = executor.parse_function_calls(response)
        assert calls == []


class TestLoadSkillModule:
    def test_load_skill_module_from_example(self, tmp_path: Path) -> None:
        skill_dir = tmp_path / "weather_skill"
        skill_dir.mkdir()
        module_code = (
            "class WeatherAPI:\n"
            "    def __init__(self):\n"
            "        pass\n"
            "    def get_weather(self, city):\n"
            '        return {"city": city, "temp": "20C"}\n'
        )
        (skill_dir / "example.py").write_text(module_code, encoding="utf-8")

        executor = SkillExecutor(tmp_path)
        module = executor.load_skill_module(skill_dir)
        assert module is not None
        assert hasattr(module, "WeatherAPI")

        # Ensure caching works
        module2 = executor.load_skill_module(skill_dir)
        assert module2 is module

    def test_load_skill_module_missing(self, tmp_path: Path) -> None:
        skill_dir = tmp_path / "missing_skill"
        skill_dir.mkdir()
        executor = SkillExecutor(tmp_path)
        module = executor.load_skill_module(skill_dir)
        assert module is None


class TestExecuteFunction:
    def _write_skill(self, base: Path, name: str, class_code: str) -> Path:
        skill_dir = base / name
        skill_dir.mkdir()
        (skill_dir / "example.py").write_text(class_code, encoding="utf-8")
        return skill_dir

    def test_execute_function_success(self, tmp_path: Path) -> None:
        code = (
            "class WeatherAPI:\n"
            "    def __init__(self):\n"
            "        pass\n"
            "    def get_weather(self, city):\n"
            '        return {"city": city, "temp": "22C"}\n'
        )
        self._write_skill(tmp_path, "weather_skill", code)

        executor = SkillExecutor(tmp_path)
        ok, result = executor.execute_function("weather_skill", "get_weather", {"city": "Paris"})
        assert ok is True
        data = json.loads(result)
        assert data["city"] == "Paris"
        assert data["temp"] == "22C"

    def test_execute_function_skill_not_found(self, tmp_path: Path) -> None:
        executor = SkillExecutor(tmp_path)
        ok, err = executor.execute_function("unknown_skill", "f", {})
        assert ok is False
        assert "Skill directory not found" in err

    def test_execute_function_module_not_loaded(self, tmp_path: Path) -> None:
        skill_dir = tmp_path / "bad_skill"
        skill_dir.mkdir()
        (skill_dir / "example.py").write_text("def oops(:\\n", encoding="utf-8")

        executor = SkillExecutor(tmp_path)
        ok, err = executor.execute_function("bad_skill", "anything", {})
        assert ok is False
        assert "Could not load Python module" in err

    def test_execute_function_function_not_in_class(self, tmp_path: Path) -> None:
        code = 'class WeatherAPI:\n    def existing(self):\n        return {"ok": True}\n'
        self._write_skill(tmp_path, "weather_skill2", code)
        executor = SkillExecutor(tmp_path)
        ok, err = executor.execute_function("weather_skill2", "missing_func", {})
        assert ok is False
        assert "not found" in err

    def test_execute_function_init_failure(self, tmp_path: Path) -> None:
        code = (
            "class WeatherAPI:\n    def __init__(self):\n        raise ValueError('No API key')\n"
        )
        self._write_skill(tmp_path, "init_fail_skill", code)
        executor = SkillExecutor(tmp_path)
        ok, err = executor.execute_function("init_fail_skill", "get_weather", {})
        assert ok is False
        assert "No API key" in err

    def test_execute_function_execution_error(self, tmp_path: Path) -> None:
        code = (
            "class WeatherAPI:\n"
            "    def __init__(self):\n"
            "        pass\n"
            "    def get_weather(self, city):\n"
            "        raise RuntimeError('boom')\n"
        )
        self._write_skill(tmp_path, "err_skill", code)
        executor = SkillExecutor(tmp_path)
        ok, err = executor.execute_function("err_skill", "get_weather", {"city": "Paris"})
        assert ok is False
        assert "boom" in err


class TestProcessResponse:
    def test_process_response_no_calls(self, tmp_path: Path) -> None:
        skill_dir = tmp_path / "weather_skill_proc"
        skill_dir.mkdir()
        code = (
            "class WeatherAPI:\n"
            "    def __init__(self):\n"
            "        pass\n"
            "    def get_weather(self, city):\n"
            '        return {"city": city, "temp": "20C"}\n'
        )
        (skill_dir / "example.py").write_text(code, encoding="utf-8")

        executor = SkillExecutor(tmp_path)
        ok, out = executor.process_response("Hello world")
        assert ok is False
        assert out == "Hello world"

    def test_process_response_multiple_calls(self, tmp_path: Path) -> None:
        skill_dir = tmp_path / "weather_skill_proc2"
        skill_dir.mkdir()
        code = (
            "class WeatherAPI:\n"
            "    def __init__(self):\n"
            "        pass\n"
            "    def get_weather(self, city):\n"
            "        if city == 'Paris':\n"
            '            return {"city": city, "temp": "21C"}\n'
            "        else:\n"
            "            raise RuntimeError('boom')\n"
        )
        (skill_dir / "example.py").write_text(code, encoding="utf-8")

        executor = SkillExecutor(tmp_path)
        response = (
            '<skill id="weather_skill_proc2">ctx</skill>'
            "<function name=\"get_weather\" args=\"{'city': 'Paris'}\">"
            "<function name=\"get_weather\" args=\"{'city': 'Rome'}\">"
        )
        ok, modified = executor.process_response(response)
        assert ok is True
        assert "function_result" in modified
        assert 'success="true"' in modified or 'success="false"' in modified
