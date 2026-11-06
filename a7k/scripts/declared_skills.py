"""Read the portable skill names declared in a practice's inline front-matter list."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

NAME = re.compile(r"(?=.{1,64}\Z)[a-z0-9]+(?:-[a-z0-9]+)*\Z")


def parse_skill_list(value: str) -> list[str]:
    match = re.fullmatch(r"\[(.*?)\][ \t]*(?:#.*)?", value)
    if not match:
        raise ValueError("skills must be an inline list")
    names = []
    for item in match.group(1).split(",") if match.group(1).strip() else []:
        name = item.strip()
        if name.startswith(("'", '"')):
            try:
                name = ast.literal_eval(name)
            except (ValueError, SyntaxError) as exc:
                raise ValueError(f"invalid quoted skill name: {item}") from exc
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError(f"invalid portable skill name: {name!r}")
        names.append(name)
    if len(names) != len(set(names)):
        raise ValueError("duplicate skill declarations")
    return names


def declared_skills(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        return []
    for line in lines[1:]:
        if line == "---":
            return []
        if line.startswith("skills:"):
            return parse_skill_list(line.partition(":")[2].strip())
    return []


if __name__ == "__main__":
    try:
        print(",".join(declared_skills(Path(sys.argv[1]))))
    except (OSError, UnicodeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
