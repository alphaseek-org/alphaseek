#!/usr/bin/env python3
"""The models of the workflow, from a7k/config.json.

  plan.py names STEP [CONFIG]       a JSON list: the names of the models STEP runs on, or ["-"] to run it once on the environment's model
  plan.py row STEP NAME [CONFIG]    the tab separated model, API mode and base URL of that model for that step ("-" for none)
  plan.py check [CONFIG]            validates the config

CONFIG is a path, "none" for no config, or empty for a7k/config.json when it exists. Exit status 2 for a config that is not valid.
"""

import json
import re
import sys
from pathlib import Path

STEPS = ("exec", "epsilon", "eval", "oppo", "improve")
FAN = ("eval", "oppo", "epsilon")  # the steps that run once per model, each with a private copy of the reports
MODES = ("chat_completions", "codex_responses", "anthropic_messages")


def config_path(given):
    if given == "none":
        return ""
    if given:
        if not Path(given).is_file():
            sys.exit(f"the config {given} is not a file")
        return given
    default = Path(__file__).resolve().parents[1] / "config.json"
    return str(default) if default.is_file() else ""


def load(given):
    """The workflow as {step: [(name, model, api_mode, base_url)]}."""
    path = config_path(given)
    if not path:
        return {}
    config = json.load(open(path))
    models = {}
    for row in config["models"]:
        if row.get("enabled", True) is False:
            continue
        name = row.get("name") or re.sub(r"[^a-z0-9]+", "-", row["model"].lower()).strip("-")
        assert re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) and name not in models, f"bad or repeated model name: {name}"
        mode = row.get("api_mode") or "-"
        assert mode == "-" or mode in MODES, f"bad api_mode: {mode}"
        models[name] = (row["model"], mode, row.get("base_url") or config.get("base_url") or "-")
    workflow = {}
    for step, names in config.get("workflow", {}).items():
        assert step in STEPS, f"unknown step {step}"
        names = [names] if isinstance(names, str) else names
        assert isinstance(names, list) and names and len(set(names)) == len(names), (
            f"{step}: a list of different model names"
        )
        assert step in FAN or len(names) == 1, f"{step} runs once: name one model"
        for name in names:
            assert name in models, f"{step}: unknown model {name} (not listed, or not enabled)"
        workflow[step] = [(name, *models[name]) for name in names]
    return workflow


def main(argv):
    given = ""
    try:
        if argv[1:2] == ["names"]:
            given = argv[3] if len(argv) > 3 else ""
        elif argv[1:2] == ["row"]:
            given = argv[4] if len(argv) > 4 else ""
        elif len(argv) > 2:
            given = argv[2]
        workflow = load(given)
    except (AssertionError, KeyError, ValueError, OSError) as error:
        print(f"the config is not valid: {error!r}", file=sys.stderr)
        return 2
    command = argv[1] if len(argv) > 1 else "check"
    if command == "names" and len(argv) in (3, 4):
        print(json.dumps([row[0] for row in workflow.get(argv[2], [])] or ["-"]))
    elif command == "row" and len(argv) in (4, 5):
        rows = [row for row in workflow.get(argv[2], []) if row[0] == argv[3]]
        print("\t".join(rows[0][1:]) if rows else "-\t-\t-")
    elif command != "check":
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
