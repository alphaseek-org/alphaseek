"""Command-line interface and main entry point for Alphaseek."""

import argparse
import json
import logging
import os
import signal
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from alphaseek.bridges import (
    BridgeManager,
    CliBridge,
)
from alphaseek.config import Config
from alphaseek.logging_config import (
    LogLevel,
    cleanup_old_logs,
    get_log_dir,
    get_log_file_path,
)
from alphaseek.logging_config import (
    setup_logging as setup_logging_system,
)
from alphaseek.providers.factory import get_default_models
from alphaseek.session import SessionManager
from alphaseek.setup_cli import run_setup

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

TRUE_ENV_VALUES = {"1", "true", "yes", "on"}
FALSE_ENV_VALUES = {"0", "false", "no", "off", ""}


# Check symbols based on console encoding
def get_check_symbol() -> str:
    """Get appropriate check symbol based on console encoding."""
    try:
        "✓".encode(sys.stdout.encoding or "utf-8")
        return "✓"
    except (UnicodeEncodeError, AttributeError):
        return "[OK]"


def get_cross_symbol() -> str:
    """Get appropriate cross symbol based on console encoding."""
    try:
        "✗".encode(sys.stdout.encoding or "utf-8")
        return "✗"
    except (UnicodeEncodeError, AttributeError):
        return "[X]"


CHECK = get_check_symbol()
CROSS = get_cross_symbol()


def _env_flag_enabled(name: str, default: bool = False) -> bool:
    """Read a boolean-like environment flag."""
    value = os.getenv(name)
    if value is None:
        return default

    normalized = value.strip().lower()
    if normalized in TRUE_ENV_VALUES:
        return True
    if normalized in FALSE_ENV_VALUES:
        return False

    logger.warning("Invalid boolean value for %s=%r; using default %s", name, value, default)
    return default


def _debug_mode_enabled(args: argparse.Namespace) -> bool:
    """Return whether CLI bridge debug mode is enabled."""
    return bool(getattr(args, "debug", False)) or _env_flag_enabled("ALPHASEEK_DEBUG")


# =============================================================================
# Session Management Commands
# =============================================================================


def cmd_list_sessions(args: argparse.Namespace) -> int:
    """Handle --list-sessions command."""
    config = Config.load()
    manager = SessionManager(config)
    sessions = manager.list_sessions()

    if not sessions:
        print("No sessions found.")
        return 0

    print(f"Found {len(sessions)} session(s):\n")
    print(
        f"{'ID':<38} | {'Title':<28} | {'Provider':<8} | {'Model':<18} | {'Updated':<16} | {'Msgs':>4}"
    )
    print("-" * 140)

    for session in sessions:
        title = session.title[:28] if len(session.title) <= 28 else session.title[:25] + "..."
        model = session.model[:18] if len(session.model) <= 18 else session.model[:15] + "..."
        updated = session.updated_at.strftime("%b %d %H:%M")
        print(
            f"{session.id:<38} | {title:<28} | {session.provider:<8} | "
            f"{model:<18} | {updated:<16} | {session.message_count:>4}"
        )
    return 0


def cmd_clean_sessions(args: argparse.Namespace) -> int:
    """Handle --clean-sessions command."""
    config = Config.load()
    manager = SessionManager(config)
    older_than = getattr(args, "older_than", None)
    print(f"Cleaning up sessions older than {older_than or config.retention_days} days...")
    deleted, bytes_freed = manager.cleanup_old_sessions(older_than_days=older_than)
    if deleted > 0:
        print(f"✓ Cleaned up {deleted} session(s), freed {bytes_freed / 1024:.1f} KB")
    else:
        print("No sessions to clean up.")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """Handle --export command."""
    if not args.session or not args.output:
        print("Error: --export requires --session <id> and --output <file>")
        return 1
    config = Config.load()
    manager = SessionManager(config)
    output_path = Path(args.output)
    if manager.export_session(args.session, output_path):
        print(f"✓ Exported session to {output_path}")
        return 0
    print("✗ Failed to export session")
    return 1


def cmd_show_session(args: argparse.Namespace) -> int:
    """Handle --show-session command."""
    session_id = args.show_session
    if not session_id:
        print("Error: --show-session requires a session ID")
        return 1

    config = Config.load()
    manager = SessionManager(config)

    session = manager.load_session(session_id)
    if not session:
        sessions = manager.list_sessions()
        matches = [s for s in sessions if s.id.startswith(session_id)]
        if len(matches) == 1:
            session = manager.load_session(matches[0].id)
        elif len(matches) > 1:
            print(f"Error: Ambiguous session ID '{session_id}'. Matches:")
            for m in matches:
                print(f"  - {m.id}")
            return 1

    if not session:
        print(f"Error: Session '{session_id}' not found.")
        return 1

    export_file = getattr(args, "export_tasks", None)
    if not export_file and getattr(args, "export", False):
        export_file = getattr(args, "output", None)
    if export_file:
        return _export_session_data(session, export_file)

    print("=" * 80)
    print(f"Session: {session.id}")
    print("=" * 80)
    print(f"Title:      {session.title}")
    print(f"Provider:   {session.provider_config.provider}")
    print(f"Model:      {session.provider_config.model}")
    print(f"Created:    {session.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Updated:    {session.updated_at.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Messages:   {len(session.messages)}")
    if session.active_skills:
        print(f"Skills:     {', '.join(session.active_skills)}")
    print()

    if not session.messages:
        print("No messages in this session.")
        return 0

    print("Messages:")
    print("-" * 80)

    for i, msg in enumerate(session.messages, 1):
        role_display = msg.role.upper()
        member = msg.metadata.get("member")
        member_role = msg.metadata.get("member_role")
        if member:
            if member_role:
                role_display = f"{role_display} [{member} ({member_role})]"
            else:
                role_display = f"{role_display} [{member}]"

        timestamp = msg.timestamp.strftime("%H:%M:%S")

        print(f"\n[{i}] {role_display} @ {timestamp}")

        content = msg.content
        max_content_lines = getattr(args, "max_lines", 20)
        lines = content.split("\n")
        if len(lines) > max_content_lines:
            displayed_lines = lines[:max_content_lines]
            print("\n".join(displayed_lines))
            print(
                f"\n... ({len(lines) - max_content_lines} more lines, use --max-lines to show more)"
            )
        else:
            print(content)

        other_metadata = {
            k: v for k, v in msg.metadata.items() if k not in ("member", "member_role")
        }
        if other_metadata:
            print(f"  [metadata: {other_metadata}]")

    print()
    print("-" * 80)
    print(f"Total: {len(session.messages)} message(s)")

    if getattr(args, "full", False):
        print()
        print("=" * 80)
        print("Flame Tasks")
        print("=" * 80)
        _display_flame_tasks(session.id, args)

    return 0


def _export_session_data(session, export_file: str) -> int:
    from pathlib import Path

    messages_data = []
    for msg in session.messages:
        messages_data.append(
            {
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat(),
                "metadata": msg.metadata,
            }
        )

    tasks_data = []
    try:
        from flamepy.core import get_session as get_flame_session
        from flamepy.runner import RunnerError, get_data

        flame_session = get_flame_session(session.id)
        tasks = list(flame_session.list_tasks())
        tasks.sort(key=lambda t: t.creation_time)

        for task in tasks:
            tasks_data.append(
                {
                    "id": task.id,
                    "state": task.state.name,
                    "creation_time": task.creation_time.isoformat(),
                    "completion_time": task.completion_time.isoformat()
                    if task.completion_time
                    else None,
                    "input": _decode_task_data_for_export(task.input, get_data, RunnerError),
                    "output": _decode_task_data_for_export(task.output, get_data, RunnerError),
                }
            )
    except ImportError:
        print("Warning: flamepy not available, exporting without Flame tasks.")
    except Exception as e:
        print(f"Warning: Could not fetch Flame tasks: {e}")

    export_data = {
        "session": {
            "id": session.id,
            "title": session.title,
            "provider": session.provider_config.provider,
            "model": session.provider_config.model,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "active_skills": session.active_skills,
        },
        "messages": messages_data,
        "tasks": tasks_data,
    }

    output_path = Path(export_file).expanduser()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(export_data, indent=2, default=str))
    print(
        f"Exported session with {len(messages_data)} message(s) and {len(tasks_data)} task(s) to {output_path}"
    )
    return 0


def _display_flame_tasks(session_id: str, args: argparse.Namespace) -> None:
    try:
        from flamepy.core import get_session as get_flame_session
    except ImportError:
        print("Error: flamepy not available. Cannot fetch Flame tasks.")
        return

    try:
        from tabulate import tabulate
    except ImportError:
        print("Error: tabulate not available. Run: pip install tabulate")
        return

    try:
        flame_session = get_flame_session(session_id)
    except Exception as e:
        print(f"Error: Could not get Flame session: {e}")
        return

    try:
        tasks = list(flame_session.list_tasks())
    except Exception as e:
        print(f"Error: Could not list tasks: {e}")
        return

    if not tasks:
        print("No tasks found in this Flame session.")
        return

    tasks.sort(key=lambda t: t.creation_time)

    print(f"Found {len(tasks)} task(s):\n")

    max_content_lines = getattr(args, "max_lines", 20)

    table_data = []
    for i, task in enumerate(tasks, 1):
        meta_lines = [
            f"[{i}] {task.id}",
            f"State: {task.state.name}",
            f"Created: {task.creation_time.strftime('%Y-%m-%d %H:%M:%S')}",
        ]
        if task.completion_time:
            meta_lines.append(f"Done: {task.completion_time.strftime('%Y-%m-%d %H:%M:%S')}")
        if task.events:
            meta_lines.append(f"Events: {len(task.events)}")

        input_str = _format_task_data(task.input, max_content_lines) if task.input else ""
        output_str = _format_task_data(task.output, max_content_lines) if task.output else ""

        table_data.append(["\n".join(meta_lines), input_str, output_str])

    print(tabulate(table_data, headers=["Task", "Input", "Output"], tablefmt="grid"))


def _decode_task_data_for_export(data: Any, get_data_fn, runner_error_cls) -> dict | None:
    if data is None:
        return None

    if isinstance(data, bytes):
        try:
            decoded = get_data_fn(data)
            return {
                "bytes": len(data),
                "decoded": decoded,
            }
        except runner_error_cls as e:
            return {"bytes": len(data), "error": e.error_type.value}
        except Exception as e:
            return {"bytes": len(data), "error": str(e)}

    return {"raw": str(data)}


def _format_task_data(data: Any, max_lines: int) -> str:
    if isinstance(data, bytes):
        return f"<{len(data)} bytes>"
    elif isinstance(data, str):
        content = data
    else:
        content = str(data)

    lines = content.split("\n")
    if len(lines) > max_lines:
        return "\n".join(lines[:max_lines]) + f"\n... ({len(lines) - max_lines} more)"
    return content


# =============================================================================
# Configuration Commands
# =============================================================================


def cmd_show_config(args: argparse.Namespace) -> int:
    """Handle --show-config command."""
    config = Config.load()
    print("Current Alphaseek Configuration:")
    print("=" * 50)
    print(json.dumps(config.to_dict(), indent=2))
    return 0


def cmd_validate_api_key(args: argparse.Namespace) -> int:
    """Handle --validate-api-key command."""
    config = Config.load()
    if not config.api_key:
        print("✗ No API key configured")
        print("Run 'alphaseek --setup' to configure")
        return 1
    if not config.validate_api_key():
        print("✗ API key format invalid")
        return 1
    print(f"✓ API key format valid for {config.provider}")
    print("Note: Key format is valid, but not tested against provider API")
    return 0


def cmd_list_models(args: argparse.Namespace) -> int:
    """Handle --list-models command."""
    config = Config.load()
    provider = getattr(args, "provider", None) or config.provider
    print(f"Available models for {provider}:")
    print("-" * 40)
    for model in get_default_models(provider):
        print(f"  • {model}")
    return 0


# =============================================================================
# Skills Commands
# =============================================================================


def cmd_skills_list(args: argparse.Namespace) -> int:
    """List discovered skills."""
    from alphaseek.skills.manager import SkillManager

    try:
        config = Config.load()
        skill_manager = SkillManager(
            discovery_paths=config.skills_discovery_paths,
            max_skill_size_mb=config.skills_max_size_mb,
        )
        skills = skill_manager.list_skills(enabled_only=getattr(args, "enabled_only", False))

        if not skills:
            print("No skills discovered.")
            print("\nDiscovery paths:")
            for path in config.skills_discovery_paths:
                exists = " ✓" if path.exists() else " ✗ (not found)"
                print(f"  {path}{exists}")
            return 0

        print(f"\nDiscovered skills ({len(skills)}):\n")
        for skill in skills:
            status = CHECK if skill.enabled else CROSS
            print(f"{status} {skill.metadata.name} ({skill.id}, v{skill.metadata.version})")
            print(f"  {skill.metadata.description}")
            print(f"  Path: {skill.path}")
            if skill.metadata.tags:
                print(f"  Tags: {', '.join(skill.metadata.tags)}")
            print()
        return 0
    except Exception as e:
        print(f"Error listing skills: {e}", file=sys.stderr)
        return 1


def cmd_skills_info(args: argparse.Namespace) -> int:
    """Show skill information."""
    from alphaseek.skills.manager import SkillManager

    try:
        skill_id = getattr(args, "skill_id", None)
        if not skill_id:
            print("Error: skill ID required", file=sys.stderr)
            return 1

        config = Config.load()
        skill_manager = SkillManager(
            discovery_paths=config.skills_discovery_paths,
            max_skill_size_mb=config.skills_max_size_mb,
        )
        skill = skill_manager.get_skill(skill_id)

        if not skill:
            print(f"Skill '{skill_id}' not found", file=sys.stderr)
            print("\nTry 'alphaseek --list-skills' to see available skills")
            return 1

        print(f"\nSkill: {skill.id}")
        print(f"Name: {skill.metadata.name}")
        print(f"Version: {skill.metadata.version}")
        print(f"Description: {skill.metadata.description}")
        print(f"Path: {skill.path}")
        if skill.metadata.author:
            print(f"Author: {skill.metadata.author}")
        if skill.metadata.license:
            print(f"License: {skill.metadata.license}")
        if skill.metadata.repository:
            print(f"Repository: {skill.metadata.repository}")
        print(f"Status: {'Enabled' if skill.enabled else 'Disabled'}")
        if skill.metadata.tags:
            print(f"Tags: {', '.join(skill.metadata.tags)}")
        if skill.source:
            print(f"Source: {skill.source}")
        print()
        return 0
    except Exception as e:
        print(f"Error getting skill info: {e}", file=sys.stderr)
        return 1


# =============================================================================
# Team Commands
# =============================================================================


def cmd_team_list_roles(args: argparse.Namespace) -> int:
    """List discovered roles."""
    from alphaseek.team import TeamManager

    try:
        config = Config.load()
        # Team features are always enabled
        team_manager = TeamManager(discovery_paths=[config.team_path], config=config)
        roles = team_manager.list_roles()

        if not roles:
            print("No roles discovered.")
            print(f"\nTeam path: {config.team_path}")
            if not config.team_path.exists():
                print("  (directory does not exist)")
            return 0

        print(f"\nDiscovered roles ({len(roles)}):\n")
        for role in roles:
            print(f"  {CHECK} {role['name']}")
            print(f"      {role['description']}")
        print()
        return 0
    except Exception as e:
        print(f"Error listing roles: {e}", file=sys.stderr)
        return 1


def cmd_team_list_members(args: argparse.Namespace) -> int:
    """List team members."""
    from alphaseek.team import TeamManager

    try:
        config = Config.load()
        # Team features are always enabled
        team_manager = TeamManager(discovery_paths=[config.team_path], config=config)
        members = team_manager.list_members()

        if not members:
            print("No team members discovered.")
            print(f"\nTeam path: {config.team_path}")
            if not config.team_path.exists():
                print("  (directory does not exist)")
            return 0

        print(f"\nTeam members ({len(members)}):\n")
        for member in members:
            print(f"  {CHECK} {member['name']} ({member['role']})")
            print(f"      {member['description']}")
        print()
        return 0
    except Exception as e:
        print(f"Error listing members: {e}", file=sys.stderr)
        return 1


def cmd_team_show_role(args: argparse.Namespace) -> int:
    """Show role specification."""
    from alphaseek.team import TeamManager

    try:
        role_name = getattr(args, "role_name", None)
        if not role_name:
            print("Error: role name required", file=sys.stderr)
            return 1

        config = Config.load()
        # Team features are always enabled
        team_manager = TeamManager(discovery_paths=[config.team_path], config=config)
        role = team_manager.get_role(role_name)

        if not role:
            print(f"Role '{role_name}' not found", file=sys.stderr)
            print("\nTry 'alphaseek --list-roles' to see available roles")
            return 1

        # Print full SPEC.md content
        try:
            spec = role.get_spec()
            print(spec)
        except FileNotFoundError:
            print(f"SPEC.md not found for role '{role_name}'", file=sys.stderr)
            return 1

        return 0
    except Exception as e:
        print(f"Error showing role: {e}", file=sys.stderr)
        return 1


def cmd_team_show_member(args: argparse.Namespace) -> int:
    """Show member introduction (includes role spec)."""
    from alphaseek.team import TeamManager

    try:
        member_name = getattr(args, "member_name", None)
        if not member_name:
            print("Error: member name required", file=sys.stderr)
            return 1

        config = Config.load()
        # Team features are always enabled
        team_manager = TeamManager(discovery_paths=[config.team_path], config=config)
        member = team_manager.get_member(member_name)

        if not member:
            print(f"Member '{member_name}' not found", file=sys.stderr)
            print("\nTry 'alphaseek --list-members' to see available members")
            return 1

        # Print full introduction including role spec
        try:
            intro = member.get_full_intro()
            print(intro)
        except FileNotFoundError:
            print(f"INTRO.md not found for member '{member_name}'", file=sys.stderr)
            return 1

        return 0
    except Exception as e:
        print(f"Error showing member: {e}", file=sys.stderr)
        return 1


# =============================================================================
# Logging Commands
# =============================================================================


def cmd_show_logs(args: argparse.Namespace) -> int:
    """Handle --show-logs command."""
    log_file = get_log_file_path()
    if not log_file or not log_file.exists():
        print("No log file found. File logging may be disabled.")
        return 1

    num_lines = getattr(args, "log_lines", 50)
    try:
        with open(log_file, encoding="utf-8") as f:
            lines = f.readlines()
        display_lines = lines[-num_lines:] if len(lines) > num_lines else lines
        print(
            f"Showing {'last ' + str(num_lines) if len(lines) > num_lines else 'all ' + str(len(lines))} lines of {log_file}:"
        )
        print("=" * 80)
        for line in display_lines:
            print(line.rstrip())
        return 0
    except Exception as e:
        print(f"Error reading log file: {e}")
        return 1


def cmd_log_path(args: argparse.Namespace) -> int:
    """Handle --log-path command."""
    log_dir = get_log_dir()
    log_file = get_log_file_path()

    if not log_dir:
        print("Log directory not configured or file logging disabled.")
        return 0

    print(f"Logs directory: {log_dir}")
    if log_file:
        print(f"Current log file: {log_file}")
        if log_file.exists():
            size_mb = log_file.stat().st_size / (1024 * 1024)
            print(f"Log file size: {size_mb:.2f} MB")

    if log_dir.exists():
        log_files = list(log_dir.glob("*.log*"))
        if log_files:
            print(f"\nLog files ({len(log_files)}):")
            for lf in sorted(log_files):
                size_kb = lf.stat().st_size / 1024
                print(f"  {lf.name} ({size_kb:.1f} KB)")
    return 0


def cmd_clean_logs(args: argparse.Namespace) -> int:
    """Handle --clean-logs command."""
    config = Config.load()
    older_than = getattr(args, "log_older_than", None) or config.log_retention_days
    print(f"Cleaning up log files older than {older_than} days...")
    removed = cleanup_old_logs(days=older_than)
    if removed > 0:
        print(f"✓ Removed {removed} old log file(s)")
    else:
        print("No log files to clean up.")
    return 0


# =============================================================================
# Bridge Commands
# =============================================================================


def cmd_run_bridge(args: argparse.Namespace) -> int:
    """Run the specified bridge(s).

    This is the main entry point for starting bridge(s). The bridge type(s)
    are determined by the --bridge argument (default: cli).
    Supports comma-separated values for multiple bridges: --bridge cli,feishu
    """
    bridge_arg = getattr(args, "bridge", "cli") or "cli"
    bridge_types = [b.strip() for b in bridge_arg.split(",") if b.strip()]
    config = Config.load()

    valid_bridges = {"cli", "feishu"}
    invalid = [b for b in bridge_types if b not in valid_bridges]
    if invalid:
        print(f"{CROSS} Unknown bridge type(s): {', '.join(invalid)}")
        print(f"Available bridges: {', '.join(sorted(valid_bridges))}")
        return 1

    if len(bridge_types) == 1:
        bridge_type = bridge_types[0]
        if bridge_type == "cli":
            return _run_cli_bridge(args, config)
        elif bridge_type == "feishu":
            return _run_feishu_bridge(args, config)

    return _run_multi_bridge(args, config, bridge_types)


def _run_cli_bridge(args: argparse.Namespace, config: Config) -> int:
    daemon_mode = getattr(args, "daemon", False)
    if daemon_mode and not _daemonize(config):
        return 1

    bridge = CliBridge(config, debug_mode=_debug_mode_enabled(args))
    try:
        return bridge.run()
    finally:
        if daemon_mode:
            pid_file = config.bridge_data_dir / "bridge.pid"
            if pid_file.exists():
                pid_file.unlink()
                logger.info("PID file removed")


def _run_multi_bridge(args: argparse.Namespace, config: Config, bridge_types: list[str]) -> int:
    daemon_mode = getattr(args, "daemon", False)
    if daemon_mode and not _daemonize(config):
        return 1

    bridge_manager = BridgeManager(config.bridge_data_dir)
    bridge_configs = config.get_bridge_configs()

    for bridge_type in bridge_types:
        try:
            if bridge_type == "cli":
                msg = "CLI bridge cannot run in multi-bridge mode (use --bridge cli alone)"
                if daemon_mode:
                    logger.warning(msg)
                else:
                    print(f"{CROSS} {msg}")
                continue

            elif bridge_type == "feishu":
                from alphaseek.bridges.feishu import FeishuBridge, FeishuBridgeConfig

                feishu_configs = [c for c in bridge_configs if c.get("bridge_type") == "feishu"]
                if not feishu_configs:
                    print(f"{CROSS} No Feishu bridges configured, skipping")
                    continue

                for fc in feishu_configs:
                    feishu_config = FeishuBridgeConfig(
                        name=fc["name"],
                        app_id=os.getenv("FEISHU_APP_ID") or fc.get("app_id", ""),
                        app_secret=os.getenv("FEISHU_APP_SECRET") or fc.get("app_secret", ""),
                        bot_name=fc.get("bot_name", "Alphaseek Bot"),
                        verification_token=os.getenv("FEISHU_VERIFICATION_TOKEN")
                        or fc.get("verification_token"),
                        encrypt_key=fc.get("encrypt_key"),
                        auto_reply=fc.get("auto_reply", True),
                        reply_in_thread=fc.get("reply_in_thread", True),
                        idle_timeout_hours=fc.get("idle_timeout_hours", 24),
                    )
                    bridge = FeishuBridge(
                        config=feishu_config,
                        alphaseek_config=config,
                        data_dir=config.bridge_data_dir,
                        check_interval=fc.get("check_interval", 5),
                    )
                    bridge_manager.register_bridge(f"feishu-{feishu_config.name}", bridge)
                    if daemon_mode:
                        logger.info(f"Registered Feishu bridge: {feishu_config.name}")
                    else:
                        print(f"{CHECK} Registered Feishu bridge: {feishu_config.name}")

        except Exception as e:
            msg = f"Failed to register {bridge_type} bridge: {e}"
            if daemon_mode:
                logger.error(msg)
            else:
                print(f"{CROSS} {msg}")
            return 1

    if not bridge_manager.list_bridges():
        print(f"{CROSS} No bridges were registered")
        return 1

    try:
        bridge_manager.start_all()
        if daemon_mode:
            logger.info(f"Started {len(bridge_manager.list_bridges())} bridges in daemon mode")
        else:
            print(f"\n{CHECK} Started {len(bridge_manager.list_bridges())} bridges")
            print("Press Ctrl+C to stop...")
        bridge_manager.wait()
    except KeyboardInterrupt:
        if not daemon_mode:
            print("\n\nStopping bridges...")
        logger.info("Received interrupt signal, stopping bridges...")
        bridge_manager.stop_all()
        if daemon_mode:
            logger.info("All bridges stopped")
        else:
            print(f"{CHECK} All bridges stopped")
    except Exception as e:
        logger.error(f"Bridge error: {e}", exc_info=True)
        if not daemon_mode:
            print(f"{CROSS} Bridge error: {e}")
        return 1
    finally:
        if daemon_mode:
            pid_file = config.bridge_data_dir / "bridge.pid"
            if pid_file.exists():
                pid_file.unlink()
                logger.info("PID file removed")
    return 0


def _run_feishu_bridge(args: argparse.Namespace, config: Config) -> int:
    """Run the Feishu bridge."""
    bridge_configs = config.get_bridge_configs()
    feishu_configs = [c for c in bridge_configs if c.get("bridge_type") == "feishu"]

    if not feishu_configs:
        print(f"{CROSS} No Feishu bridges configured")
        print("Add Feishu bridge configuration to ~/.alphaseek/config.toml:")
        print("")
        print("[[bridge.feishu]]")
        print('name = "my-feishu-bot"')
        print('app_id = "${FEISHU_APP_ID}"')
        print('app_secret = "${FEISHU_APP_SECRET}"')
        return 2

    daemon_mode = getattr(args, "daemon", False)
    if daemon_mode and not _daemonize(config):
        return 1

    from alphaseek.bridges.feishu import FeishuBridge, FeishuBridgeConfig

    bridge_manager = BridgeManager(config.bridge_data_dir)

    for bridge_config in feishu_configs:
        try:
            feishu_config = FeishuBridgeConfig(
                name=bridge_config["name"],
                app_id=os.getenv("FEISHU_APP_ID") or bridge_config.get("app_id", ""),
                app_secret=os.getenv("FEISHU_APP_SECRET") or bridge_config.get("app_secret", ""),
                bot_name=bridge_config.get("bot_name", "Alphaseek Bot"),
                verification_token=os.getenv("FEISHU_VERIFICATION_TOKEN")
                or bridge_config.get("verification_token"),
                encrypt_key=bridge_config.get("encrypt_key"),
                auto_reply=bridge_config.get("auto_reply", True),
                reply_in_thread=bridge_config.get("reply_in_thread", True),
                idle_timeout_hours=bridge_config.get("idle_timeout_hours", 24),
            )
            bridge = FeishuBridge(
                config=feishu_config,
                alphaseek_config=config,
                data_dir=config.bridge_data_dir,
                check_interval=bridge_config.get("check_interval", 5),
            )
            bridge_manager.register_bridge(f"feishu-{feishu_config.name}", bridge)

            if daemon_mode:
                logger.info(f"Registered Feishu bridge: {feishu_config.name}")
            else:
                print(f"{CHECK} Registered Feishu bridge: {feishu_config.name}")
        except Exception as e:
            msg = f"Failed to register bridge {bridge_config['name']}: {e}"
            if daemon_mode:
                logger.error(msg)
            else:
                print(f"{CROSS} {msg}")
            return 1

    try:
        bridge_manager.start_all()
        if daemon_mode:
            logger.info("Feishu bridges started in daemon mode")
        else:
            print(f"\n{CHECK} Feishu bridges started")
            print("Press Ctrl+C to stop...")
        bridge_manager.wait()
    except KeyboardInterrupt:
        if not daemon_mode:
            print("\n\nStopping bridges...")
        logger.info("Received interrupt signal, stopping bridges...")
        bridge_manager.stop_all()
        if daemon_mode:
            logger.info("All bridges stopped")
        else:
            print(f"{CHECK} All bridges stopped")
    except Exception as e:
        logger.error(f"Bridge error: {e}", exc_info=True)
        if not daemon_mode:
            print(f"{CROSS} Bridge error: {e}")
        return 1
    finally:
        if daemon_mode:
            pid_file = config.bridge_data_dir / "bridge.pid"
            if pid_file.exists():
                pid_file.unlink()
                logger.info("PID file removed")
    return 0


def _daemonize(config: Config) -> bool:
    if sys.platform == "win32":
        print(
            f"{CROSS} Daemon mode not supported on Windows. "
            "Run in background using 'start /B alphaseek --bridge feishu'"
        )
        return False

    print("Starting in daemon mode...")
    print(f"Logs will be written to: {config.log_dir / 'alphaseek.log'}")
    pid_file = config.bridge_data_dir / "bridge.pid"
    print(f"PID file will be written to: {pid_file}")

    try:
        # First fork
        pid = os.fork()
        if pid > 0:
            sys.exit(0)

        # Keep current working directory for flamepy Runner to package correctly
        # (Runner packages cwd, so changing to "/" would try to package entire filesystem)
        os.setsid()
        os.umask(0)

        # Second fork
        pid = os.fork()
        if pid > 0:
            sys.exit(0)

        # Redirect standard file descriptors
        sys.stdout.flush()
        sys.stderr.flush()

        with open("/dev/null") as devnull_in:
            os.dup2(devnull_in.fileno(), sys.stdin.fileno())
        with open("/dev/null", "a+") as devnull_out:
            os.dup2(devnull_out.fileno(), sys.stdout.fileno())
            os.dup2(devnull_out.fileno(), sys.stderr.fileno())

        # Re-setup logging for daemon mode
        setup_logging_system(
            log_dir=config.log_dir,
            log_level=cast(LogLevel, config.log_level),
            file_log_level=cast(LogLevel, config.file_log_level),
            verbose=False,
            enable_file_logging=True,
            max_bytes=config.log_max_size_mb * 1024 * 1024,
            backup_count=config.log_backup_count,
        )
        logger.info("Bridge daemon started")

        # Ensure bridge data directory exists and write PID file
        pid_file.parent.mkdir(parents=True, exist_ok=True)
        with open(pid_file, "w") as f:
            f.write(str(os.getpid()))
        logger.info(f"PID file written: {pid_file}")

        return True
    except Exception as e:
        logger.error(f"Failed to daemonize: {e}", exc_info=True)
        return False


def cmd_bridge_stop(args: argparse.Namespace) -> int:
    """Handle --stop-bridge command."""
    config = Config.load()
    pid_file = config.bridge_data_dir / "bridge.pid"

    if not pid_file.exists():
        print(f"{CROSS} No bridge daemon running (PID file not found)")
        print(f"PID file location: {pid_file}")
        return 1

    try:
        with open(pid_file) as f:
            pid = int(f.read().strip())

        # Check if process exists
        try:
            os.kill(pid, 0)
        except OSError:
            print(f"{CROSS} Bridge daemon (PID {pid}) is not running")
            print("Removing stale PID file...")
            pid_file.unlink()
            return 1

        print(f"Stopping bridge daemon (PID {pid})...")
        os.kill(pid, signal.SIGTERM)

        # Wait for graceful shutdown
        for _ in range(10):
            time.sleep(0.5)
            try:
                os.kill(pid, 0)
            except OSError:
                print(f"{CHECK} Bridge daemon stopped")
                if pid_file.exists():
                    pid_file.unlink()
                return 0

        # Force kill if still running
        print("Process still running, forcing shutdown...")
        if sys.platform != "win32":
            os.kill(pid, signal.SIGKILL)
        time.sleep(0.5)
        print(f"{CHECK} Bridge daemon forcefully stopped")

        if pid_file.exists():
            pid_file.unlink()
        return 0
    except ValueError:
        print(f"{CROSS} Invalid PID in file: {pid_file}")
        return 1
    except Exception as e:
        print(f"{CROSS} Error stopping bridge daemon: {e}")
        return 1


def cmd_bridge_status(args: argparse.Namespace) -> int:
    """Handle --show-bridge-status command."""
    config = Config.load()
    pid_file = config.bridge_data_dir / "bridge.pid"

    if not pid_file.exists():
        print("Bridge daemon: Not running")
        print(f"PID file location: {pid_file}")
        return 0

    try:
        with open(pid_file) as f:
            pid = int(f.read().strip())

        try:
            os.kill(pid, 0)
            print(f"Bridge daemon: Running (PID {pid})")
            print(f"PID file: {pid_file}")
            print(f"Logs: {config.log_dir / 'alphaseek.log'}")
            return 0
        except OSError:
            print("Bridge daemon: Not running (stale PID file)")
            print(f"Stale PID: {pid}")
            return 1
    except Exception as e:
        print(f"{CROSS} Error checking bridge status: {e}")
        return 1


def cmd_list_bridges(args: argparse.Namespace) -> int:
    """Handle --list-bridges command."""
    config = Config.load()
    bridge_configs = config.get_bridge_configs()

    if not bridge_configs:
        print("No bridges configured.")
        return 0

    print(f"Found {len(bridge_configs)} configured bridge(s):\n")
    for bridge_config in bridge_configs:
        print(f"Name: {bridge_config['name']}")
        print(f"  Type: {bridge_config['bridge_type']}")
        if bridge_config.get("watch_labels"):
            print(f"  Watch labels: {', '.join(bridge_config['watch_labels'])}")
        print()
    return 0


# =============================================================================
# Argument Parsing
# =============================================================================


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="alphaseek",
        description="Alphaseek - An Open AI Assistant with Flame",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  alphaseek                          Run daily AI industry analysis daemon
  alphaseek --setup                  Interactive setup wizard
  alphaseek --list-sessions          List all saved sessions
  alphaseek --show-session <ID>      Show session details and messages
  alphaseek --show-session <ID> --full  Show session with all Flame tasks
  alphaseek --provider kimi          Use Kimi provider
  alphaseek -v                       Run with verbose logging (DEBUG)
        """,
    )

    parser.add_argument(
        "--bridge",
        type=str,
        default="cli",
        help="Bridge(s) to use, comma-separated: cli, feishu (e.g., --bridge cli,feishu)",
    )

    # Configuration commands
    config_group = parser.add_argument_group("configuration")
    config_group.add_argument(
        "--setup",
        action="store_true",
        help="Interactive setup wizard",
    )
    config_group.add_argument("--show-config", action="store_true", help="Show current config")
    config_group.add_argument(
        "--validate-api-key", action="store_true", help="Validate API key configuration"
    )

    # Session management
    session_group = parser.add_argument_group("session management")
    session_group.add_argument("--session", metavar="ID", help="Session ID for export commands")
    session_group.add_argument("--list-sessions", action="store_true", help="List all sessions")
    session_group.add_argument(
        "--show-session", metavar="ID", help="Show session details and messages"
    )
    session_group.add_argument(
        "--max-lines",
        type=int,
        default=20,
        metavar="N",
        help="Max lines per message in --show-session (default: 20)",
    )
    session_group.add_argument(
        "--full",
        action="store_true",
        help="Show all task input/output from Flame session (use with --show-session)",
    )
    session_group.add_argument(
        "--export-tasks",
        metavar="FILE",
        help="Export session messages and decoded Flame tasks to JSON (use with --show-session)",
    )
    session_group.add_argument("--clean-sessions", action="store_true", help="Delete old sessions")
    session_group.add_argument("--older-than", type=int, metavar="DAYS", help="Age threshold")
    session_group.add_argument("--export", action="store_true", help="Export session to JSON")
    session_group.add_argument("--output", metavar="FILE", help="Output file for --export")

    # Provider and model
    provider_group = parser.add_argument_group("provider and model")
    provider_group.add_argument(
        "--provider", choices=["openai", "kimi", "anthropic", "custom"], help="LLM provider"
    )
    provider_group.add_argument("--list-models", action="store_true", help="List available models")

    # Skills
    skills_group = parser.add_argument_group("skills management")
    skills_group.add_argument("--list-skills", action="store_true", help="List discovered skills")
    skills_group.add_argument("--show-skill", metavar="ID", dest="skill_id", help="Show skill info")
    skills_group.add_argument("--skills-enabled-only", action="store_true", dest="enabled_only")

    # Team
    team_group = parser.add_argument_group("team management")
    team_group.add_argument("--list-roles", action="store_true", help="List discovered roles")
    team_group.add_argument("--list-members", action="store_true", help="List team members")
    team_group.add_argument("--show-role", metavar="ROLE", dest="role_name", help="Show role spec")
    team_group.add_argument(
        "--show-member", metavar="MEMBER", dest="member_name", help="Show member introduction"
    )

    # Logging
    logs_group = parser.add_argument_group("logging management")
    logs_group.add_argument("--show-logs", action="store_true", help="Display recent log entries")
    logs_group.add_argument("--log-lines", type=int, default=50, metavar="N", help="Lines to show")
    logs_group.add_argument("--log-path", action="store_true", help="Show log file locations")
    logs_group.add_argument("--clean-logs", action="store_true", help="Remove old log files")
    logs_group.add_argument("--log-older-than", type=int, metavar="DAYS")

    # Bridge management
    bridge_group = parser.add_argument_group("bridge management")
    bridge_group.add_argument("--daemon", action="store_true", help="Run bridge as daemon")
    bridge_group.add_argument(
        "--debug",
        action="store_true",
        help="Run CLI bridge in debug mode: remove and regenerate today's report",
    )
    bridge_group.add_argument("--stop-bridge", action="store_true", help="Stop bridge daemon")
    bridge_group.add_argument(
        "--show-bridge-status", action="store_true", help="Show bridge status"
    )
    bridge_group.add_argument("--list-bridges", action="store_true", help="List configured bridges")

    # General
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose logging (DEBUG)")

    return parser.parse_args()


# =============================================================================
# Main Entry Point
# =============================================================================


def main() -> int:
    """Main CLI entry point."""
    args = parse_args()
    config = Config.load()

    # Setup logging
    setup_logging_system(
        log_dir=config.log_dir,
        log_level=cast(LogLevel, config.log_level),
        file_log_level=cast(LogLevel, config.file_log_level),
        verbose=args.verbose,
        enable_file_logging=config.enable_file_logging,
        max_bytes=config.log_max_size_mb * 1024 * 1024,
        backup_count=config.log_backup_count,
    )

    # Handle utility commands (non-bridge operations)
    if args.setup:
        try:
            run_setup(config)
            return 0
        except KeyboardInterrupt:
            print("\nSetup cancelled.")
            return 0

    if args.list_sessions:
        return cmd_list_sessions(args)
    if getattr(args, "show_session", None):
        return cmd_show_session(args)
    if args.clean_sessions:
        return cmd_clean_sessions(args)
    if args.export:
        return cmd_export(args)
    if args.show_config:
        return cmd_show_config(args)
    if args.validate_api_key:
        return cmd_validate_api_key(args)
    if args.list_models:
        return cmd_list_models(args)

    # Skills commands
    if args.list_skills:
        return cmd_skills_list(args)
    if args.skill_id:
        return cmd_skills_info(args)

    # Team commands
    if args.list_roles:
        return cmd_team_list_roles(args)
    if args.list_members:
        return cmd_team_list_members(args)
    if args.role_name:
        return cmd_team_show_role(args)
    if args.member_name:
        return cmd_team_show_member(args)

    # Logging commands
    if args.show_logs:
        return cmd_show_logs(args)
    if args.log_path:
        return cmd_log_path(args)
    if args.clean_logs:
        return cmd_clean_logs(args)

    # Bridge management commands
    if args.stop_bridge:
        return cmd_bridge_stop(args)
    if args.show_bridge_status:
        return cmd_bridge_status(args)
    if args.list_bridges:
        return cmd_list_bridges(args)

    # Default: run the selected bridge
    return cmd_run_bridge(args)


if __name__ == "__main__":
    sys.exit(main())
