"""Configuration management for Alphaseek."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import ModelConfig, ProviderConfig

logger = logging.getLogger(__name__)

# Try to import optional dependencies
try:
    import tomllib  # Python 3.11+
except ImportError:
    try:
        import tomli as tomllib  # Fallback for Python < 3.11
    except ImportError:
        tomllib = None  # type: ignore

try:
    import tomli_w
except ImportError:
    tomli_w = None  # type: ignore

try:
    import keyring
except ImportError:
    keyring = None  # type: ignore


@dataclass
class RagConfig:
    """Shared RAG/Webhub runtime configuration."""

    redis_url: str = "redis://localhost:6379"
    qdrant_url: str = "http://localhost:6333"
    collection_name: str = "alphaseek_knowledge"
    crawl_interval_seconds: int = 3600
    max_results_per_query: int = 10
    score_threshold: float = 0.7
    max_return_chars_per_result: int = 4000
    queries: list[str] = field(default_factory=list)
    max_queries: int = 0

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> RagConfig:
        if not data:
            return cls()

        raw_queries = data.get("queries", [])
        queries: list[str] = []
        if isinstance(raw_queries, list):
            for item in raw_queries:
                if isinstance(item, str):
                    query = item
                elif isinstance(item, dict):
                    query = item.get("query", "")
                else:
                    continue
                query = query.strip()
                if query:
                    queries.append(query)

        return cls(
            redis_url=data.get("redis_url", cls.redis_url),
            qdrant_url=data.get("qdrant_url", cls.qdrant_url),
            collection_name=data.get("collection_name", cls.collection_name),
            crawl_interval_seconds=int(
                data.get("crawl_interval_seconds", cls.crawl_interval_seconds)
            ),
            max_results_per_query=int(data.get("max_results_per_query", cls.max_results_per_query)),
            score_threshold=float(data.get("score_threshold", cls.score_threshold)),
            max_return_chars_per_result=int(
                data.get("max_return_chars_per_result", cls.max_return_chars_per_result)
            ),
            queries=queries,
            max_queries=int(data.get("max_queries", cls.max_queries)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "redis_url": self.redis_url,
            "qdrant_url": self.qdrant_url,
            "collection_name": self.collection_name,
            "crawl_interval_seconds": self.crawl_interval_seconds,
            "max_results_per_query": self.max_results_per_query,
            "score_threshold": self.score_threshold,
            "max_return_chars_per_result": self.max_return_chars_per_result,
            "queries": [{"query": query} for query in self.queries],
        }


@dataclass
class Config:
    """Alphaseek configuration."""

    # Session settings
    data_dir: Path = field(default_factory=lambda: Path.home() / ".alphaseek" / "sessions")
    session_format: str = "json"
    max_sessions: int = 100
    auto_save: bool = True
    retention_days: int = 30

    # Agent/Provider settings
    provider: str = "openai"  # openai, kimi, anthropic, custom
    api_key: str = ""
    model_configs: list[ModelConfig] = field(default_factory=list)  # [[agent.models]]
    base_url: str | None = None  # For custom providers
    temperature: float = 0.7
    max_tokens: int = 2000
    max_tool_turns: int = 12
    system_prompt: str = (
        "CRITICAL OUTPUT RULES:\n"
        "- Output ONLY the final deliverable content\n"
        "- NEVER include status updates, progress commentary, or meta-narration\n"
        '- FORBIDDEN phrases: "Let me...", "I\'ll now...", "Research complete", "Now delegating...", "Task finished"\n'
        "- When delegating to team members, do NOT announce the delegation - just do it silently\n"
        "- Your response must contain ONLY the actual report/analysis content\n"
        "- If reading a file to publish, output ONLY that file's content verbatim"
    )

    # Skills settings
    skills_discovery_paths: list[Path] = field(
        default_factory=lambda: [Path.cwd() / "skills"]  # Default: ./skills only
    )
    skills_max_size_mb: int = 100
    skills_load_timeout: int = 30  # Timeout in seconds for loading a skill
    # Team settings
    team_path: Path = field(default_factory=lambda: Path.cwd() / "team")
    # Team assignment settings
    # Maps role name to count of members to assign
    # Example: {"tpm": 1, "arch": 1, "dev": 2, "qa": 1}
    team_assignment: dict[str, int] = field(
        default_factory=lambda: {
            "tpm": 1,
            "arch": 1,
            "dev": 2,
            "qa": 1,
        }
    )

    # Logging settings
    log_dir: Path = field(default_factory=lambda: Path.home() / ".alphaseek" / "logs")
    log_level: str = "WARNING"  # Console log level
    file_log_level: str = "DEBUG"  # File log level (more verbose)
    enable_file_logging: bool = True
    log_max_size_mb: int = 10  # Max size per log file
    log_backup_count: int = 5  # Number of backup files to keep
    log_retention_days: int = 30  # Auto-cleanup logs older than this

    # Built-in functions settings
    filesystem_base_path: Path = field(default_factory=Path.cwd)
    filesystem_allowed_paths: list[Path] = field(
        default_factory=lambda: [
            Path.cwd(),  # Current working directory (project root) only
        ]
    )
    filesystem_read_only: bool = False

    # HTTP functions settings
    http_allowed_domains: list[str] = field(default_factory=list)  # Empty = allow all
    http_timeout: int = 30  # Default timeout in seconds

    # Bridge settings
    # Note: bridge_enabled removed - bridges are always enabled when configured
    bridge_check_interval: int = 300
    bridge_data_dir: Path = field(default_factory=lambda: Path.home() / ".alphaseek" / "bridges")

    # RAG/Webhub settings
    rag: RagConfig = field(default_factory=RagConfig)

    # Internal: bridge configs passed through session context (not loaded from file)
    _bridge_configs: list[dict] = field(default_factory=list)

    # Internal: token registry for authenticated requests (populated from bridge configs)
    _token_registry: dict = field(default_factory=dict)

    def __post_init__(self):
        """Initialize default allowed paths if empty."""
        if not self.filesystem_allowed_paths:
            self.filesystem_allowed_paths = [
                Path.cwd(),  # Current working directory (project root) only
            ]

    @classmethod
    def load(cls, config_path: Path | None = None) -> Config:
        """Load configuration from file and environment variables.

        Args:
            config_path: Path to config file. If None, uses default location.

        Returns:
            Config object
        """
        if config_path is None:
            config_path = Path.home() / ".alphaseek" / "config.toml"

        logger.debug(f"Loading configuration from {config_path}")
        config = cls()

        # Load from config file if it exists
        if config_path.exists():
            logger.debug(f"Config file exists: {config_path}")
            if tomllib:
                try:
                    with open(config_path, "rb") as f:
                        toml_data = tomllib.load(f)
                    logger.debug(f"Parsing TOML data (keys: {list(toml_data.keys())})")
                    config._apply_toml_data(toml_data)
                    logger.debug(f"Successfully loaded configuration from {config_path}")
                except Exception as e:
                    logger.warning(f"Failed to load config file: {e}", exc_info=True)
            else:
                logger.warning("tomllib not available, cannot load config file")
        else:
            logger.debug(f"Config file does not exist: {config_path}, using defaults")

        # Override with environment variables
        logger.debug("Applying environment variable overrides")
        config._apply_env_vars()

        # Load API key from keyring if not set (after provider is loaded from config)
        if not config.api_key:
            logger.debug("No API key set, checking keyring")
            if keyring:
                try:
                    # Try provider-specific key first
                    keyring_key = f"{config.provider}_api_key"
                    logger.debug(f"Looking for keyring entry: {keyring_key}")
                    stored_key = keyring.get_password("alphaseek", keyring_key)

                    # Fall back to legacy openai_api_key for backward compatibility
                    if not stored_key and config.provider == "openai":
                        logger.debug("Trying legacy openai_api_key")
                        stored_key = keyring.get_password("alphaseek", "openai_api_key")

                    if stored_key:
                        config.api_key = stored_key
                        logger.debug(f"Loaded API key from keyring for {config.provider}")
                    else:
                        logger.debug("No API key found in keyring")
                except Exception as e:
                    logger.warning(f"Failed to load API key from keyring: {e}")
            else:
                logger.debug("keyring not available")
        else:
            logger.debug("API key already set from config or environment")

        logger.info(
            f"Configuration loaded (provider: {config.provider}, models: {len(config.model_configs)})"
        )
        return config

    def _apply_toml_data(self, data: dict[str, Any]) -> None:
        """Apply TOML configuration data."""
        # Session settings
        if "session" in data:
            session = data["session"]
            if "data_dir" in session:
                self.data_dir = Path(session["data_dir"]).expanduser()
            if "format" in session:
                self.session_format = session["format"]
            if "max_sessions" in session:
                self.max_sessions = session["max_sessions"]
            if "auto_save" in session:
                self.auto_save = session["auto_save"]
            if "retention_days" in session:
                self.retention_days = session["retention_days"]

        # Agent settings
        if "agent" in data:
            agent = data["agent"]
            if "provider" in agent:
                self.provider = agent["provider"]
            if "api_key" in agent:
                self.api_key = agent["api_key"]
                if self.api_key:
                    logger.warning(
                        "API key found in config file. "
                        f"Consider using environment variable {self.provider.upper()}_API_KEY or ALPHASEEK_API_KEY instead for better security."
                    )
            if "models" in agent:
                from alphaseek.models import ModelConfig

                models_data = agent["models"]
                self.model_configs = []
                for item in models_data:
                    if isinstance(item, dict):
                        self.model_configs.append(ModelConfig.from_dict(item))
                    else:
                        raise ValueError(
                            f"Invalid model config format: {item}. "
                            "Expected dict with name, model, url, tags fields."
                        )

            if "base_url" in agent:
                self.base_url = agent["base_url"]
            if "temperature" in agent:
                self.temperature = agent["temperature"]
            if "max_tokens" in agent:
                self.max_tokens = agent["max_tokens"]
            if "max_tool_turns" in agent:
                try:
                    max_tool_turns = int(agent["max_tool_turns"])
                    if max_tool_turns > 0:
                        self.max_tool_turns = max_tool_turns
                    else:
                        logger.warning(
                            f"Invalid agent.max_tool_turns value: {agent['max_tool_turns']}"
                        )
                except (TypeError, ValueError):
                    logger.warning(f"Invalid agent.max_tool_turns value: {agent['max_tool_turns']}")
            if "system_prompt" in agent:
                self.system_prompt = agent["system_prompt"]

        # Skills settings
        if "skills" in data:
            skills = data["skills"]
            # Note: skills_enabled removed - skills are always enabled
            if "discovery_paths" in skills:
                self.skills_discovery_paths = [
                    Path(p).expanduser() for p in skills["discovery_paths"]
                ]
            if "max_skill_size" in skills:
                self.skills_max_size_mb = skills["max_skill_size"]
            if "load_timeout" in skills:
                self.skills_load_timeout = skills["load_timeout"]

        # Team settings
        if "team" in data:
            team = data["team"]
            # Note: team_enabled removed - team is always enabled
            if "path" in team:
                self.team_path = Path(team["path"]).expanduser()

            # Team assignment settings - simple dict format
            # [team.assignment]
            # tpm = 1
            # architect = 1
            # developer = 2
            # qa = 1
            if "assignment" in team:
                assignment_cfg = team["assignment"]
                # Filter to only int values (role = count pairs)
                self.team_assignment = {
                    k: v for k, v in assignment_cfg.items() if isinstance(v, int)
                }

        # Logging settings
        if "logging" in data:
            logging_config = data["logging"]
            if "directory" in logging_config:
                self.log_dir = Path(logging_config["directory"]).expanduser()
            if "level" in logging_config:
                self.log_level = logging_config["level"].upper()
            if "file_level" in logging_config:
                self.file_log_level = logging_config["file_level"].upper()
            if "enable_file_logging" in logging_config:
                self.enable_file_logging = logging_config["enable_file_logging"]
            if "max_size_mb" in logging_config:
                self.log_max_size_mb = logging_config["max_size_mb"]
            if "backup_count" in logging_config:
                self.log_backup_count = logging_config["backup_count"]
            if "retention_days" in logging_config:
                self.log_retention_days = logging_config["retention_days"]

        # Built-in functions settings
        if "functions" in data:
            functions_config = data["functions"]
            # Note: builtin_functions_enabled removed - functions are always enabled
            if "filesystem" in functions_config:
                fs_config = functions_config["filesystem"]
                if "base_path" in fs_config:
                    self.filesystem_base_path = Path(fs_config["base_path"]).expanduser()
                if "allowed_paths" in fs_config:
                    self.filesystem_allowed_paths = [
                        Path(p).expanduser() for p in fs_config["allowed_paths"]
                    ]
                if "read_only" in fs_config:
                    self.filesystem_read_only = fs_config["read_only"]

            # If still empty after config, set default
            if not self.filesystem_allowed_paths:
                self.filesystem_allowed_paths = [
                    Path.cwd(),
                ]

            if "http" in functions_config:
                http_config = functions_config["http"]
                if "allowed_domains" in http_config:
                    self.http_allowed_domains = http_config["allowed_domains"]
                if "timeout" in http_config:
                    self.http_timeout = http_config["timeout"]

        # Bridge settings
        if "bridge" in data:
            bridge = data["bridge"]
            # Note: bridge.enabled removed - bridges are always enabled when configured
            if "check_interval" in bridge:
                self.bridge_check_interval = bridge["check_interval"]
            if "data_dir" in bridge:
                self.bridge_data_dir = Path(bridge["data_dir"]).expanduser()

        # RAG/Webhub settings
        if "rag" in data:
            self.rag = RagConfig.from_dict(data["rag"])

    def _apply_env_vars(self) -> None:
        """Apply environment variable overrides."""
        # Provider-specific API keys (highest priority)
        provider_key = os.getenv(f"{self.provider.upper()}_API_KEY")
        if provider_key:
            self.api_key = provider_key
        # Generic API keys (backward compatibility and fallback)
        elif generic_key := os.getenv("ALPHASEEK_API_KEY"):
            self.api_key = generic_key
        elif deepseek_key := os.getenv("DEEPSEEK_API_KEY"):
            self.api_key = deepseek_key
        elif openai_key := os.getenv("OPENAI_API_KEY"):
            self.api_key = openai_key

        if data_dir := os.getenv("ALPHASEEK_DATA_DIR"):
            self.data_dir = Path(data_dir).expanduser()

        if session_format := os.getenv("ALPHASEEK_SESSION_FORMAT"):
            self.session_format = session_format

        if max_sessions := os.getenv("ALPHASEEK_MAX_SESSIONS"):
            try:
                self.max_sessions = int(max_sessions)
            except ValueError:
                logger.warning(f"Invalid ALPHASEEK_MAX_SESSIONS value: {max_sessions}")

        if auto_save := os.getenv("ALPHASEEK_AUTO_SAVE"):
            self.auto_save = auto_save.lower() in ("true", "1", "yes")

        if retention_days := os.getenv("ALPHASEEK_SESSION_RETENTION_DAYS"):
            try:
                self.retention_days = int(retention_days)
            except ValueError:
                logger.warning(f"Invalid ALPHASEEK_SESSION_RETENTION_DAYS value: {retention_days}")

        if max_tool_turns := os.getenv("ALPHASEEK_MAX_TOOL_TURNS"):
            try:
                parsed_max_tool_turns = int(max_tool_turns)
                if parsed_max_tool_turns > 0:
                    self.max_tool_turns = parsed_max_tool_turns
                else:
                    logger.warning(f"Invalid ALPHASEEK_MAX_TOOL_TURNS value: {max_tool_turns}")
            except ValueError:
                logger.warning(f"Invalid ALPHASEEK_MAX_TOOL_TURNS value: {max_tool_turns}")

        # Skills environment variables (removed - config file only)

        # Team environment variables
        # Note: ALPHASEEK_TEAM_ENABLED removed - team is always enabled
        if team_path := os.getenv("ALPHASEEK_TEAM_PATH"):
            self.team_path = Path(team_path).expanduser()

        # Logging environment variables
        if log_dir := os.getenv("ALPHASEEK_LOG_DIR"):
            self.log_dir = Path(log_dir).expanduser()

        if log_level := os.getenv("ALPHASEEK_LOG_LEVEL"):
            self.log_level = log_level.upper()

        if file_log_level := os.getenv("ALPHASEEK_FILE_LOG_LEVEL"):
            self.file_log_level = file_log_level.upper()

        if enable_file_logging := os.getenv("ALPHASEEK_ENABLE_FILE_LOGGING"):
            self.enable_file_logging = enable_file_logging.lower() in ("true", "1", "yes")

        if log_max_size := os.getenv("ALPHASEEK_LOG_MAX_SIZE_MB"):
            try:
                self.log_max_size_mb = int(log_max_size)
            except ValueError:
                logger.warning(f"Invalid ALPHASEEK_LOG_MAX_SIZE_MB value: {log_max_size}")

        if log_backup_count := os.getenv("ALPHASEEK_LOG_BACKUP_COUNT"):
            try:
                self.log_backup_count = int(log_backup_count)
            except ValueError:
                logger.warning(f"Invalid ALPHASEEK_LOG_BACKUP_COUNT value: {log_backup_count}")

        if log_retention_days := os.getenv("ALPHASEEK_LOG_RETENTION_DAYS"):
            try:
                self.log_retention_days = int(log_retention_days)
            except ValueError:
                logger.warning(f"Invalid ALPHASEEK_LOG_RETENTION_DAYS value: {log_retention_days}")

        # Built-in functions environment variables
        # Note: ALPHASEEK_FUNCTIONS_ENABLED removed - functions are always enabled
        if filesystem_base_path := os.getenv("ALPHASEEK_FILESYSTEM_BASE_PATH"):
            self.filesystem_base_path = Path(filesystem_base_path).expanduser()

        if filesystem_read_only := os.getenv("ALPHASEEK_FILESYSTEM_READ_ONLY"):
            self.filesystem_read_only = filesystem_read_only.lower() in ("true", "1", "yes")

        # HTTP functions environment variables
        if http_timeout := os.getenv("ALPHASEEK_HTTP_TIMEOUT"):
            try:
                self.http_timeout = int(http_timeout)
            except ValueError:
                logger.warning(f"Invalid ALPHASEEK_HTTP_TIMEOUT value: {http_timeout}")

        # Bridge environment variables
        # Note: ALPHASEEK_BRIDGE_ENABLED removed - bridges are always enabled when configured
        if bridge_check_interval := os.getenv("ALPHASEEK_BRIDGE_CHECK_INTERVAL"):
            try:
                self.bridge_check_interval = int(bridge_check_interval)
            except ValueError:
                logger.warning(
                    f"Invalid ALPHASEEK_BRIDGE_CHECK_INTERVAL value: {bridge_check_interval}"
                )

        if bridge_data_dir := os.getenv("ALPHASEEK_BRIDGE_DATA_DIR"):
            self.bridge_data_dir = Path(bridge_data_dir).expanduser()

        if rag_redis_url := os.getenv("ALPHASEEK_RAG_REDIS_URL") or os.getenv(
            "ALPHASEEK_REDIS_URL"
        ):
            self.rag.redis_url = rag_redis_url

        if rag_qdrant_url := os.getenv("ALPHASEEK_RAG_QDRANT_URL") or os.getenv(
            "ALPHASEEK_QDRANT_URL"
        ):
            self.rag.qdrant_url = rag_qdrant_url

    def save(self, config_path: Path | None = None) -> bool:
        """Save configuration to TOML file.

        Args:
            config_path: Path to save config. If None, uses default location.

        Returns:
            True if saved successfully, False otherwise
        """
        if config_path is None:
            config_path = Path.home() / ".alphaseek" / "config.toml"

        logger.debug(f"Saving configuration to {config_path}")

        if not tomli_w:
            logger.error("tomli_w not available, cannot save config")
            return False

        if not config_path.parent.exists():
            logger.debug(f"Creating config directory: {config_path.parent}")
        config_path.parent.mkdir(parents=True, exist_ok=True)

        toml_data = {
            "session": {
                "data_dir": str(self.data_dir),
                "format": self.session_format,
                "max_sessions": self.max_sessions,
                "auto_save": self.auto_save,
                "retention_days": self.retention_days,
            },
            "agent": {
                "provider": self.provider,
                "models": [m.to_dict() for m in self.model_configs],
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "max_tool_turns": self.max_tool_turns,
            },
            "skills": {
                "discovery_paths": [str(p) for p in self.skills_discovery_paths],
                "max_skill_size": self.skills_max_size_mb,
                "load_timeout": self.skills_load_timeout,
            },
            "team": {
                "path": str(self.team_path),
                "assignment": self.team_assignment,
            },
            "logging": {
                "directory": str(self.log_dir),
                "level": self.log_level,
                "file_level": self.file_log_level,
                "enable_file_logging": self.enable_file_logging,
                "max_size_mb": self.log_max_size_mb,
                "backup_count": self.log_backup_count,
                "retention_days": self.log_retention_days,
            },
            "functions": {
                "filesystem": {
                    "base_path": str(self.filesystem_base_path),
                    "allowed_paths": [str(p) for p in self.filesystem_allowed_paths],
                    "read_only": self.filesystem_read_only,
                },
                "http": {
                    "allowed_domains": self.http_allowed_domains,
                    "timeout": self.http_timeout,
                },
            },
            "bridge": {
                "check_interval": self.bridge_check_interval,
                "data_dir": str(self.bridge_data_dir),
            },
            "rag": self.rag.to_dict(),
        }

        if self.api_key:
            toml_data["agent"]["api_key"] = self.api_key

        # Add base_url if set (for custom providers)
        if self.base_url:
            toml_data["agent"]["base_url"] = self.base_url

        try:
            logger.debug("Writing TOML data to file")
            with open(config_path, "wb") as f:
                tomli_w.dump(toml_data, f)

            file_size = config_path.stat().st_size
            logger.debug(f"Wrote {file_size} bytes to config file")

            # Set restrictive permissions
            try:
                config_path.chmod(0o600)
                logger.debug("Set config file permissions to 0o600")
            except Exception as e:
                logger.warning(f"Could not set config file permissions: {e}")

            logger.info(f"Saved configuration to {config_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to save config: {e}", exc_info=True)
            return False

    def store_api_key_in_keyring(self) -> bool:
        """Store API key in system keyring for the configured provider.

        Returns:
            True if stored successfully, False otherwise
        """
        if not keyring:
            logger.error("keyring not available")
            return False

        if not self.api_key:
            logger.error("No API key to store")
            return False

        try:
            # Store with provider-specific key name
            keyring_key = f"{self.provider}_api_key"
            keyring.set_password("alphaseek", keyring_key, self.api_key)
            logger.info(f"Stored API key in keyring for {self.provider}")
            return True
        except Exception as e:
            logger.error(f"Failed to store API key in keyring: {e}")
            return False

    def validate_api_key(self) -> bool:
        """Validate that an API key is configured.

        Returns:
            True if API key is set, False otherwise
        """
        return bool(self.api_key and self.api_key.startswith("sk-"))

    def get_random_model(self) -> ModelConfig:
        """Get a model from the configured models list, preferring 'default' tagged models.

        Selection logic:
            1. If models with 'default' tag exist, select randomly from those
            2. Otherwise, select randomly from all models

        Returns:
            ModelConfig, preferring default-tagged models

        Raises:
            ValueError: If no models are configured
        """
        import random

        if not self.model_configs:
            raise ValueError(
                "No models configured. Please run 'alphaseek --setup' to configure models."
            )

        from alphaseek.models import DEFAULT_MODEL_TAG

        # Prefer models with 'default' tag
        defaults = [m for m in self.model_configs if DEFAULT_MODEL_TAG in m.tags]
        if defaults:
            return random.choice(defaults)

        # Fallback to any model
        return random.choice(self.model_configs)

    def get_models_by_tags(self, tags: list[str]) -> list[ModelConfig]:
        """Get models matching any of the specified tags.

        Args:
            tags: List of tags to match (any intersection)

        Returns:
            List of ModelConfig objects that have at least one matching tag.
            If tags is empty, returns all models.
        """
        if not tags:
            return self.model_configs
        tag_set = set(tags)
        return [m for m in self.model_configs if set(m.tags) & tag_set]

    def get_random_model_for_tags(self, tags: list[str]) -> ModelConfig:
        """Get random model matching tags, with fallback.

        Selection logic:
            1. Filter models with ANY matching tag
            2. If matches found, select randomly
            3. If no matches, fall back to models with "default" tag
            4. If still no matches, select randomly from all models

        Args:
            tags: List of tags to match

        Returns:
            Selected ModelConfig

        Raises:
            ValueError: If no models are configured
        """
        import random

        from alphaseek.models import DEFAULT_MODEL_TAG

        if not self.model_configs:
            raise ValueError(
                "No models configured. Please run 'alphaseek --setup' to configure models."
            )

        if tags:
            matching = self.get_models_by_tags(tags)
            if matching:
                return random.choice(matching)

            # Fall back to default-tagged models
            defaults = [m for m in self.model_configs if DEFAULT_MODEL_TAG in m.tags]
            if defaults:
                return random.choice(defaults)

        # Final fallback: random selection
        return random.choice(self.model_configs)

    def to_dict(self) -> dict[str, Any]:
        """Convert config to dictionary."""
        agent_dict = {
            "provider": self.provider,
            "api_key": "***" if self.api_key else "",  # Don't expose full key
            "models": [m.to_dict() for m in self.model_configs],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "max_tool_turns": self.max_tool_turns,
        }

        if self.base_url:
            agent_dict["base_url"] = self.base_url

        return {
            "session": {
                "data_dir": str(self.data_dir),
                "format": self.session_format,
                "max_sessions": self.max_sessions,
                "auto_save": self.auto_save,
                "retention_days": self.retention_days,
            },
            "agent": agent_dict,
            "skills": {
                "discovery_paths": [str(p) for p in self.skills_discovery_paths],
                "max_skill_size": self.skills_max_size_mb,
                "load_timeout": self.skills_load_timeout,
            },
            "team": {
                "path": str(self.team_path),
                "assignment": self.team_assignment,
            },
            "logging": {
                "directory": str(self.log_dir),
                "level": self.log_level,
                "file_level": self.file_log_level,
                "enable_file_logging": self.enable_file_logging,
                "max_size_mb": self.log_max_size_mb,
                "backup_count": self.log_backup_count,
                "retention_days": self.log_retention_days,
            },
            "functions": {
                "filesystem": {
                    "base_path": str(self.filesystem_base_path),
                    "allowed_paths": [str(p) for p in self.filesystem_allowed_paths],
                    "read_only": self.filesystem_read_only,
                },
                "http": {
                    "allowed_domains": self.http_allowed_domains,
                    "timeout": self.http_timeout,
                },
            },
            "bridge": {
                "check_interval": self.bridge_check_interval,
                "data_dir": str(self.bridge_data_dir),
            },
            "rag": self.rag.to_dict(),
        }

    def to_serializable_dict(self) -> dict[str, Any]:
        """Convert config to dictionary for secure cache storage.

        Unlike to_dict(), this preserves the full API key for internal use.
        Only use this for secure internal storage (Flame cache), never for logs/display.
        """
        return {
            "provider": self.provider,
            "api_key": self.api_key,
            "base_url": self.base_url,
            "model_configs": [m.to_dict() for m in self.model_configs],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "max_tool_turns": self.max_tool_turns,
            "data_dir": str(self.data_dir),
            "session_format": self.session_format,
            "max_sessions": self.max_sessions,
            "auto_save": self.auto_save,
            "retention_days": self.retention_days,
            "skills_discovery_paths": [str(p) for p in self.skills_discovery_paths],
            "skills_max_size_mb": self.skills_max_size_mb,
            "skills_load_timeout": self.skills_load_timeout,
            "team_path": str(self.team_path),
            "team_assignment": self.team_assignment,
            "filesystem_base_path": str(self.filesystem_base_path),
            "filesystem_allowed_paths": [str(p) for p in self.filesystem_allowed_paths],
            "filesystem_read_only": self.filesystem_read_only,
            "http_allowed_domains": self.http_allowed_domains,
            "http_timeout": self.http_timeout,
            "rag": self.rag.to_dict(),
            "bridge_configs": self._bridge_configs,
            "token_registry": self._token_registry,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        """Create Config from dictionary (loaded from Flame cache)."""
        from alphaseek.models import ModelConfig

        config = cls()
        config.provider = data.get("provider", config.provider)
        config.api_key = data.get("api_key", config.api_key)
        config.base_url = data.get("base_url", config.base_url)
        config.temperature = data.get("temperature", config.temperature)
        config.max_tokens = data.get("max_tokens", config.max_tokens)
        config.max_tool_turns = data.get("max_tool_turns", config.max_tool_turns)

        if "model_configs" in data:
            config.model_configs = [ModelConfig.from_dict(m) for m in data["model_configs"]]

        if "data_dir" in data:
            config.data_dir = Path(data["data_dir"])
        config.session_format = data.get("session_format", config.session_format)
        config.max_sessions = data.get("max_sessions", config.max_sessions)
        config.auto_save = data.get("auto_save", config.auto_save)
        config.retention_days = data.get("retention_days", config.retention_days)

        if "skills_discovery_paths" in data:
            config.skills_discovery_paths = [Path(p) for p in data["skills_discovery_paths"]]
        config.skills_max_size_mb = data.get("skills_max_size_mb", config.skills_max_size_mb)
        config.skills_load_timeout = data.get("skills_load_timeout", config.skills_load_timeout)

        if "team_path" in data:
            config.team_path = Path(data["team_path"])
        config.team_assignment = data.get("team_assignment", config.team_assignment)

        if "filesystem_base_path" in data:
            config.filesystem_base_path = Path(data["filesystem_base_path"])
        if "filesystem_allowed_paths" in data:
            config.filesystem_allowed_paths = [Path(p) for p in data["filesystem_allowed_paths"]]
        config.filesystem_read_only = data.get("filesystem_read_only", config.filesystem_read_only)

        config.http_allowed_domains = data.get("http_allowed_domains", config.http_allowed_domains)
        config.http_timeout = data.get("http_timeout", config.http_timeout)
        config.rag = RagConfig.from_dict(data.get("rag"))

        config._bridge_configs = data.get("bridge_configs", [])
        config._token_registry = data.get("token_registry", {})

        return config

    def get_bridge_configs(self) -> list[dict]:
        """Get bridge configurations.

        First checks if bridge configs were passed directly through session context,
        then falls back to loading from TOML file.

        Returns:
            List of bridge configuration dictionaries
        """
        # If bridge configs were passed directly, use those
        if self._bridge_configs:
            return self._bridge_configs

        # Otherwise load from TOML file
        config_path = Path.home() / ".alphaseek" / "config.toml"

        if not config_path.exists():
            return []

        if not tomllib:
            logger.warning("tomllib not available, cannot load bridge configs")
            return []

        try:
            with open(config_path, "rb") as f:
                toml_data = tomllib.load(f)

            # Look for [[bridge.github]] sections
            if "bridge" not in toml_data:
                return []

            bridge_configs = []

            # GitHub bridges
            if "github" in toml_data["bridge"]:
                github_configs = toml_data["bridge"]["github"]
                if isinstance(github_configs, dict):
                    github_configs = [github_configs]

                for config in github_configs:
                    config["bridge_type"] = "github"
                    bridge_configs.append(config)

            # Feishu bridges
            if "feishu" in toml_data["bridge"]:
                feishu_configs = toml_data["bridge"]["feishu"]
                if isinstance(feishu_configs, dict):
                    feishu_configs = [feishu_configs]

                for config in feishu_configs:
                    config["bridge_type"] = "feishu"
                    bridge_configs.append(config)

            # Gitea bridges
            if "gitea" in toml_data["bridge"]:
                gitea_configs = toml_data["bridge"]["gitea"]
                if isinstance(gitea_configs, dict):
                    gitea_configs = [gitea_configs]

                for config in gitea_configs:
                    config["bridge_type"] = "gitea"
                    bridge_configs.append(config)

            return bridge_configs

        except Exception as e:
            logger.error(f"Failed to load bridge configs: {e}")
            return []

    def get_provider_config(self, model_config: ModelConfig | None = None) -> ProviderConfig:
        """Get ProviderConfig from this config.

        Args:
            model_config: Optional specific ModelConfig to use. If None, selects randomly.

        Returns:
            ProviderConfig object
        """
        from alphaseek.models import ProviderConfig

        if model_config is None:
            model_config = self.get_random_model()

        return ProviderConfig(
            provider=self.provider,  # type: ignore
            model=model_config.model,
            api_key=self.api_key,
            base_url=self.base_url,
            endpoint_url=model_config.endpoint,  # Use model's endpoint
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            extra_params={"max_tool_turns": self.max_tool_turns},
        )
