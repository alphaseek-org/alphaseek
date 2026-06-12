"""Simple CLI setup wizard for Alphaseek."""

import os
import shutil
from pathlib import Path

import questionary
from questionary import Style

from alphaseek.config import Config
from alphaseek.models import ModelConfig

STYLE = Style(
    [
        ("qmark", "fg:cyan bold"),
        ("question", "fg:white bold"),
        ("answer", "fg:green bold"),
        ("pointer", "fg:cyan bold"),
        ("highlighted", "fg:cyan bold"),
        ("selected", "fg:green"),
    ]
)

DEFAULT_MODELS = {
    "openai": [
        ModelConfig(
            name="GPT-4o", model="gpt-4o", endpoint="/v1/chat/completions", tags=["default"]
        ),
        ModelConfig(
            name="GPT-4 Turbo",
            model="gpt-4-turbo",
            endpoint="/v1/chat/completions",
            tags=["coding"],
        ),
        ModelConfig(name="o3", model="o3", endpoint="/v1/chat/completions", tags=["reasoning"]),
    ],
    "anthropic": [
        ModelConfig(
            name="Claude Sonnet 4",
            model="claude-sonnet-4-20250514",
            endpoint="/v1/chat/completions",
            tags=["default"],
        ),
        ModelConfig(
            name="Claude Opus 4",
            model="claude-opus-4-20250514",
            endpoint="/v1/chat/completions",
            tags=["reasoning"],
        ),
    ],
    "kimi": [
        ModelConfig(
            name="Kimi K2.5", model="kimi-k2.5", endpoint="/v1/chat/completions", tags=["default"]
        ),
    ],
    "custom": [
        ModelConfig(
            name="Custom Model",
            model="custom-model",
            endpoint="/v1/chat/completions",
            tags=["default"],
        ),
    ],
}


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def get_terminal_size():
    return shutil.get_terminal_size((80, 24))


def print_header(title: str):
    cols, _ = get_terminal_size()
    clear_screen()
    print("=" * cols)
    print("ALPHASEEK SETUP".center(cols))
    print("=" * cols)
    print()
    print(title.center(cols))
    print("-" * cols)
    print()


def print_summary(config: Config):
    cols, _ = get_terminal_size()
    clear_screen()
    print("=" * cols)
    print("ALPHASEEK SETUP COMPLETE".center(cols))
    print("=" * cols)
    print()

    models_display = (
        ", ".join(m.name for m in config.model_configs) if config.model_configs else "(not set)"
    )

    print(f"  Provider:  {config.provider}")
    print(f"  Models:    {models_display}")
    print(f"  API Key:   {'configured' if config.api_key else '(not set)'}")
    print()
    print("-" * cols)
    print()


def run_setup(config: Config | None = None) -> Config:
    if config is None:
        config = Config.load()

    print_header("Select LLM Provider")

    provider_choices = [
        questionary.Choice("OpenAI (GPT-4o, o3)", value="openai"),
        questionary.Choice("Anthropic (Claude 4)", value="anthropic"),
        questionary.Choice("Kimi/Moonshot AI", value="kimi"),
        questionary.Choice("Custom (OpenAI-compatible API)", value="custom"),
    ]

    provider = questionary.select(
        "Which AI provider?",
        choices=provider_choices,
        default=config.provider or "openai",
        style=STYLE,
    ).ask()

    if provider is None:
        print("\n  Setup cancelled.\n")
        return config

    config.provider = provider

    if provider == "custom":
        print_header("Custom API Configuration")

        base_url = questionary.text(
            "API Base URL:",
            default=config.base_url or "https://api.example.com/v1",
            style=STYLE,
        ).ask()

        if base_url is None:
            print("\n  Setup cancelled.\n")
            return config

        config.base_url = base_url

    print_header("API Key")

    print(f"  Enter your {provider.upper()} API key.\n")

    api_key = questionary.password(
        "API Key:",
        style=STYLE,
    ).ask()

    if api_key is None:
        print("\n  Setup cancelled.\n")
        return config

    config.api_key = api_key

    print_header("Model Selection")

    default_models = DEFAULT_MODELS.get(provider, DEFAULT_MODELS["custom"])
    model_choices = [questionary.Choice(m.name, value=m) for m in default_models]

    selected_models = questionary.checkbox(
        "Select models to enable:",
        choices=model_choices,
        style=STYLE,
    ).ask()

    if selected_models is None:
        print("\n  Setup cancelled.\n")
        return config

    config.model_configs = selected_models if selected_models else default_models

    save_config(config)
    print_summary(config)
    print("  Run 'alphaseek' to start!\n")

    return config


def save_config(config: Config):
    import tomli_w

    config_path = Path.home() / ".alphaseek" / "config.toml"
    config_path.parent.mkdir(parents=True, exist_ok=True)

    toml_data = {
        "agent": {
            "provider": config.provider,
            "models": [m.to_dict() for m in config.model_configs],
        },
    }

    if config.api_key:
        toml_data["agent"]["api_key"] = config.api_key

    if config.base_url:
        toml_data["agent"]["base_url"] = config.base_url

    with open(config_path, "wb") as f:
        tomli_w.dump(toml_data, f)

    config_path.chmod(0o600)


if __name__ == "__main__":
    run_setup()
