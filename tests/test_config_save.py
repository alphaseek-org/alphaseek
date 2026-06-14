"""Test config saving and loading, especially API key persistence."""

import tempfile
from pathlib import Path

import pytest

from alphaseek.config import Config
from alphaseek.models import DEFAULT_MODEL_TAG, ModelConfig


def test_config_save_with_api_key():
    """Test that API key is saved to config file when set."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"

        # Create config with API key
        config = Config()
        config.provider = "openai"
        config.model_configs = [
            ModelConfig(
                name="GPT-4",
                model="gpt-4",
                endpoint="/v1/chat/completions",
                tags=[DEFAULT_MODEL_TAG],
            )
        ]
        config.api_key = "sk-test-key-12345"

        # Save config
        assert config.save(config_path), "Config save should succeed"
        assert config_path.exists(), "Config file should exist"

        # Load config back
        loaded_config = Config.load(config_path)

        # Verify all fields
        assert loaded_config.provider == "openai"
        assert len(loaded_config.model_configs) == 1
        assert loaded_config.model_configs[0].model == "gpt-4"
        assert loaded_config.api_key == "sk-test-key-12345", "API key should be loaded from file"


def test_config_save_without_api_key():
    """Test that config can be saved without API key."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"

        # Create config without API key
        config = Config()
        config.provider = "openai"
        config.model_configs = [
            ModelConfig(
                name="GPT-4",
                model="gpt-4",
                endpoint="/v1/chat/completions",
                tags=[DEFAULT_MODEL_TAG],
            )
        ]
        config.api_key = ""  # Explicitly empty

        # Save config
        assert config.save(config_path), "Config save should succeed"

        # Load config back
        loaded_config = Config.load(config_path)

        # Verify fields
        assert loaded_config.provider == "openai"
        assert len(loaded_config.model_configs) == 1
        assert loaded_config.model_configs[0].model == "gpt-4"
        assert loaded_config.api_key == "", "API key should be empty"


def test_config_save_with_base_url():
    """Test that base_url is saved for custom providers."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"

        # Create config with custom provider
        config = Config()
        config.provider = "custom"
        config.model_configs = [
            ModelConfig(
                name="Custom Model",
                model="custom-model",
                endpoint="/v1/chat/completions",
                tags=[DEFAULT_MODEL_TAG],
            )
        ]
        config.api_key = "sk-custom-key"
        config.base_url = "http://localhost:11434/v1"

        # Save config
        assert config.save(config_path), "Config save should succeed"

        # Load config back
        loaded_config = Config.load(config_path)

        # Verify all fields
        assert loaded_config.provider == "custom"
        assert len(loaded_config.model_configs) == 1
        assert loaded_config.model_configs[0].model == "custom-model"
        assert loaded_config.api_key == "sk-custom-key"
        assert loaded_config.base_url == "http://localhost:11434/v1"


def test_config_option2_workflow():
    """Test the exact workflow when user selects option 2 (config file)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"

        # Simulate setup wizard flow
        config = Config()
        config.provider = "kimi"
        config.model_configs = [
            ModelConfig(
                name="Moonshot",
                model="moonshot-v1-8k",
                endpoint="/v1/chat/completions",
                tags=[DEFAULT_MODEL_TAG],
            )
        ]
        config.api_key = "sk-kimi-test-key"

        # Save to config file (option 2)
        success = config.save(config_path)
        assert success, "Saving with option 2 should succeed"

        # Verify file was created
        assert config_path.exists(), "Config file should be created"

        # Read the file content
        content = config_path.read_text()
        assert "sk-kimi-test-key" in content, "API key should be in file"
        assert "kimi" in content, "Provider should be in file"
        assert "moonshot-v1-8k" in content, "Model should be in file"

        # Simulate loading config on next run
        new_config = Config.load(config_path)
        assert new_config.api_key == "sk-kimi-test-key", "API key should persist"
        assert new_config.provider == "kimi"
        assert len(new_config.model_configs) == 1
        assert new_config.model_configs[0].model == "moonshot-v1-8k"


def test_config_model_tags():
    """Test that model tags are saved and loaded correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"

        # Create config with multiple models and tags
        config = Config()
        config.provider = "openai"
        config.model_configs = [
            ModelConfig(
                name="GPT-4o",
                model="gpt-4o",
                endpoint="/v1/chat/completions",
                tags=["coding", "reasoning"],
            ),
            ModelConfig(name="o3", model="o3", endpoint="/v1/responses", tags=["reasoning"]),
        ]
        config.api_key = "sk-test-key"

        # Save config
        assert config.save(config_path), "Config save should succeed"

        # Load config back
        loaded_config = Config.load(config_path)

        # Verify model configs with tags
        assert len(loaded_config.model_configs) == 2

        gpt4o = next(m for m in loaded_config.model_configs if m.model == "gpt-4o")
        assert gpt4o.tags == ["coding", "reasoning"]
        assert gpt4o.endpoint == "/v1/chat/completions"

        o3 = next(m for m in loaded_config.model_configs if m.model == "o3")
        assert o3.tags == ["reasoning"]
        assert o3.endpoint == "/v1/responses"


def test_config_max_tool_turns_round_trip_and_provider_config(monkeypatch):
    """Test max tool-turn budget is persisted and passed to provider config."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"

        config = Config()
        config.provider = "openai"
        config.model_configs = [
            ModelConfig(
                name="GPT-4",
                model="gpt-4",
                endpoint="/v1/chat/completions",
                tags=[DEFAULT_MODEL_TAG],
            )
        ]
        config.max_tool_turns = 33

        assert config.save(config_path)

        loaded_config = Config.load(config_path)
        assert loaded_config.max_tool_turns == 33
        assert loaded_config.get_provider_config().extra_params["max_tool_turns"] == 33

        restored_config = Config.from_dict(config.to_serializable_dict())
        assert restored_config.max_tool_turns == 33

    monkeypatch.setenv("ALPHASEEK_MAX_TOOL_TURNS", "44")
    env_config = Config()
    env_config._apply_env_vars()
    assert env_config.max_tool_turns == 44


def test_config_rag_round_trip_and_env_overrides(monkeypatch):
    """Test RAG/Webhub runtime config is saved, loaded, and env-overridden."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.toml"

        config = Config()
        config.rag.redis_url = "redis://redis.internal:6379"
        config.rag.qdrant_url = "http://qdrant.internal:6333"
        config.rag.collection_name = "custom_knowledge"
        config.rag.crawl_interval_seconds = 120
        config.rag.max_results_per_query = 7
        config.rag.score_threshold = 0.8
        config.rag.max_return_chars_per_result = 1234
        config.rag.queries = ["AI industry news", "semiconductor policy China"]

        assert config.save(config_path)

        loaded = Config.load(config_path)
        assert loaded.rag.redis_url == "redis://redis.internal:6379"
        assert loaded.rag.qdrant_url == "http://qdrant.internal:6333"
        assert loaded.rag.collection_name == "custom_knowledge"
        assert loaded.rag.crawl_interval_seconds == 120
        assert loaded.rag.max_results_per_query == 7
        assert loaded.rag.score_threshold == 0.8
        assert loaded.rag.max_return_chars_per_result == 1234
        assert loaded.rag.queries == ["AI industry news", "semiconductor policy China"]

        restored = Config.from_dict(loaded.to_serializable_dict())
        assert restored.rag.redis_url == loaded.rag.redis_url
        assert restored.rag.queries == loaded.rag.queries

    monkeypatch.setenv("ALPHASEEK_RAG_REDIS_URL", "redis://env-redis:6379")
    monkeypatch.setenv("ALPHASEEK_RAG_QDRANT_URL", "http://env-qdrant:6333")
    env_config = Config()
    env_config._apply_env_vars()
    assert env_config.rag.redis_url == "redis://env-redis:6379"
    assert env_config.rag.qdrant_url == "http://env-qdrant:6333"


def test_config_get_models_by_tags():
    """Test filtering models by tags."""
    config = Config()
    config.model_configs = [
        ModelConfig(
            name="GPT-4o",
            model="gpt-4o",
            endpoint="/v1/chat/completions",
            tags=["coding", "reasoning"],
        ),
        ModelConfig(
            name="GPT-4o Mini", model="gpt-4o-mini", endpoint="/v1/chat/completions", tags=["fast"]
        ),
        ModelConfig(name="o3", model="o3", endpoint="/v1/responses", tags=["reasoning"]),
    ]

    # Filter by coding tag
    coding_models = config.get_models_by_tags(["coding"])
    assert len(coding_models) == 1
    assert coding_models[0].model == "gpt-4o"

    # Filter by reasoning tag
    reasoning_models = config.get_models_by_tags(["reasoning"])
    assert len(reasoning_models) == 2
    assert {m.model for m in reasoning_models} == {"gpt-4o", "o3"}

    # Filter by multiple tags (OR logic)
    multi_models = config.get_models_by_tags(["coding", "fast"])
    assert len(multi_models) == 2
    assert {m.model for m in multi_models} == {"gpt-4o", "gpt-4o-mini"}

    # Empty tags returns all models
    all_models = config.get_models_by_tags([])
    assert len(all_models) == 3


def test_config_get_random_model_for_tags():
    """Test random model selection with tag fallback."""
    config = Config()
    config.model_configs = [
        ModelConfig(
            name="GPT-4o",
            model="gpt-4o",
            endpoint="/v1/chat/completions",
            tags=["coding", DEFAULT_MODEL_TAG],
        ),
        ModelConfig(name="o3", model="o3", endpoint="/v1/responses", tags=["reasoning"]),
    ]

    # Match existing tag
    model = config.get_random_model_for_tags(["reasoning"])
    assert model.model == "o3"

    # No match - should fall back to default
    model = config.get_random_model_for_tags(["nonexistent"])
    assert model.model == "gpt-4o"  # Has "default" tag

    # Empty tags - random selection
    model = config.get_random_model_for_tags([])
    assert model.model in ["gpt-4o", "o3"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


if __name__ == "__main__":
    # Run tests manually
    test_config_save_with_api_key()
    print("[PASS] test_config_save_with_api_key")

    test_config_save_without_api_key()
    print("[PASS] test_config_save_without_api_key")

    test_config_save_with_base_url()
    print("[PASS] test_config_save_with_base_url")

    test_config_option2_workflow()
    print("[PASS] test_config_option2_workflow")

    test_config_model_tags()
    print("[PASS] test_config_model_tags")

    test_config_get_models_by_tags()
    print("[PASS] test_config_get_models_by_tags")

    test_config_get_random_model_for_tags()
    print("[PASS] test_config_get_random_model_for_tags")

    print("\n[SUCCESS] All tests passed!")
