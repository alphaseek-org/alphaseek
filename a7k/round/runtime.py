"""Hermes CLI invocation and run-relative file contracts shared by both processes."""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import yaml


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("invalid identifier")
    return value


def read_artifact(root, ref):
    path = root / ref
    if not path.resolve(strict=True).is_relative_to(root.resolve()) or path.is_symlink() or not path.is_file():
        raise ValueError(f"invalid artifact {ref}")
    text = path.read_text()
    if not text.strip():
        raise ValueError(f"empty artifact {ref}")
    return text


def hermes(config, system, prompt, seconds, *, work=None, skills=None):
    """Every call gets a private home. Only remote research needs terminal and MCP tools."""
    with tempfile.TemporaryDirectory(prefix="a7k-") as directory:
        home = Path(directory)
        cwd = work or home
        settings = yaml.safe_load(config)
        settings["terminal"] = {"backend": "local", "cwd": str(cwd)}
        if not work:
            settings.pop("mcp_servers", None)
            settings["platform_toolsets"] = {"cli": ["todo"]}
        # Use stdin for the coordinator's evidence and skill bundles, which can
        # exceed the operating system's per-argument limit.
        args = ["hermes", "-z", prompt] if work else ["hermes", "chat", "-Q", "--query-file", "-"]
        if skills:
            settings.setdefault("skills", {})["external_dirs"] = [str(skills)]
            args.extend(["--skills", ",".join(sorted(p.name for p in skills.iterdir() if p.name != "research-round"))])
        (home / "config.yaml").write_text(yaml.safe_dump(settings))
        env = dict(
            os.environ,
            HERMES_HOME=directory,
            XDG_RUNTIME_DIR=directory,
            HERMES_WRITE_SAFE_ROOT=str(cwd),
            HERMES_EPHEMERAL_SYSTEM_PROMPT=system,
            TMPDIR=directory,
        )
        try:
            result = subprocess.run(
                args,
                input=None if work else prompt,
                cwd=cwd,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                timeout=seconds,
                check=True,
            )
            return result.stdout.strip()
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f"Hermes failed ({type(exc).__name__})") from None
        finally:
            # One-shot CLI releases may leave a gateway serving this home.
            if (home / "gateway.sock").exists() or (home / "gateway.sock.path").exists():
                subprocess.run(["hermes", "gateway", "stop"], env=env, stdout=subprocess.DEVNULL, timeout=15)


def json_response(text):
    return json.loads(text.strip().removeprefix("```json").removesuffix("```").strip())
