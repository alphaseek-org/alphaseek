"""Validate an improvement's phase inventory (methods and capabilities) and effective intent-local scripts and skills."""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import stat
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from declared_skills import parse_skill_list  # noqa: E402

NAME = re.compile(r"(?=.{1,64}\Z)[a-z0-9]+(?:-[a-z0-9]+)*\Z")
SCRIPT = re.compile(r"scripts/[A-Za-z0-9][A-Za-z0-9._-]*\.(?:py|sh)\Z")


def unfenced_lines(text: str) -> Iterator[str]:
    """Yield Markdown outside backtick/tilde fences, including indented and longer fences."""
    opening = ""
    for line in text.splitlines():
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if opening:
            if match and match[1][0] == opening[0] and len(match[1]) >= len(opening) and not match[2].strip():
                opening = ""
            continue
        if match and (match[1][0] != "`" or "`" not in match[2]):
            opening = match[1]
            continue
        yield line


def validate(run: Path, intent_dir: Path) -> list[str]:
    """Read only: return every detected problem with the manifest, practice and skill proposals."""
    run, intent_dir = Path(run), Path(intent_dir)
    issues: list[str] = []

    def confined(path: Path, root: Path) -> bool:
        try:
            if path.resolve().is_relative_to(root.resolve()):
                return True
        except (OSError, RuntimeError, ValueError):
            pass
        issues.append(f"{path}: path escapes {root}")
        return False

    def read(path: Path, root: Path) -> str | None:
        if not confined(path, root):
            return None
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError) as exc:
            issues.append(f"{path}: cannot read file: {exc}")
            return None

    def front(text: str, path: Path) -> dict[str, str]:
        lines = text.splitlines()
        if not lines or lines[0] != "---" or "---" not in lines[1:]:
            issues.append(f"{path}: missing front matter")
            return {}
        values = {}
        header = lines[1 : lines.index("---", 1)]
        for index, line in enumerate(header):
            if not line.strip() or line.lstrip().startswith("#") or line != line.lstrip():
                continue  # nested metadata is not part of the package contract
            key, separator, value = line.partition(":")
            if not separator:
                issues.append(f"{path}: expected a top-level front matter field: {line}")
                continue
            key, value = key.strip(), value.strip()
            if key in values:
                issues.append(f"{path}: duplicate front matter field {key}")
            if value in ("|", ">", "|-", ">-", "|+", ">+"):
                content = []
                for continuation in header[index + 1 :]:
                    if continuation.strip() and continuation == continuation.lstrip():
                        break
                    content.append(continuation.strip())
                value = "\n".join(content)
            values[key] = value
        return values

    def scalar(value: str, path: Path) -> str:
        if value.startswith(("'", '"')):
            try:
                parsed = ast.literal_eval(value)
                if isinstance(parsed, str):
                    return parsed
            except (ValueError, SyntaxError):
                pass
            issues.append(f"{path}: invalid quoted field {value}")
            return ""
        return value

    def present(path: Path) -> bool:
        return path.exists() or path.is_symlink()

    proposed = run / "proposals" / "intents" / intent_dir.name
    if not confined(proposed, run):
        return issues
    practice = proposed / "practice.md" if present(proposed / "practice.md") else intent_dir / "practice.md"
    practice_text = read(practice, proposed if practice.parent == proposed else intent_dir)
    declarations: list[str] = []
    steps: list[str] = []
    if practice_text is not None:
        fields = front(practice_text, practice)
        try:
            declarations = parse_skill_list(fields.get("skills", "[]"))
        except ValueError as exc:
            issues.append(f"{practice}: {exc}")
        procedure = False
        for line in unfenced_lines(practice_text):
            if line.startswith("## "):
                procedure = line.strip() == "## Procedure"
            elif procedure and re.match(r"^### Step \d+\b", line):
                steps.append(line[4:].strip())
        if not steps:
            issues.append(f"{practice}: Procedure has no Step headings")
        if len(set(steps)) != len(steps):
            issues.append(f"{practice}: duplicate Procedure Step headings")

    skill_roots = (intent_dir / "skills", proposed / "skills")
    roots_safe = [confined(root, parent) for root, parent in zip(skill_roots, (intent_dir, proposed))]
    proposed_names = []
    if roots_safe[1]:
        try:
            proposed_names = [path.parent.name for path in skill_roots[1].glob("*/SKILL.md")]
        except OSError as exc:
            issues.append(f"{skill_roots[1]}: cannot list skills: {exc}")
    checked: set[str] = set()

    def check_skill(name: str) -> None:
        if name in checked:
            return
        checked.add(name)
        if not NAME.fullmatch(name):
            issues.append(f"invalid portable skill name: {name!r}")
            return
        live, proposal = [root / name / "SKILL.md" for root in skill_roots]
        for path, root in zip((live, proposal), skill_roots):
            if present(path) and not confined(path, root):
                return
        use_proposal = present(proposal)
        if not roots_safe[int(use_proposal)]:
            return
        path = proposal if use_proposal else live
        text = read(path, skill_roots[int(use_proposal)])
        if text is None:
            return
        fields = front(text, path)
        if scalar(fields.get("name", ""), path) != name:
            issues.append(f"{path}: front matter name must match directory {name}")
        description = scalar(fields.get("description", ""), path)
        if not description.strip() or description in ("|", ">", "null", "~"):
            issues.append(f"{path}: description must be nonempty")
        body = "\n".join(unfenced_lines(text))
        for section in ("Inputs", "Outputs", "Procedure"):
            if not re.search(rf"^## {section}\s*$", body, re.MULTILINE):
                issues.append(f"{path}: missing ## {section}")

    for name in [*declarations, *proposed_names]:
        check_skill(name)

    script_dirs = (intent_dir / "scripts", proposed / "scripts")
    proposed_scripts: list[str] = []
    if confined(script_dirs[1], proposed):
        try:
            proposed_scripts = sorted(
                f"scripts/{path.relative_to(script_dirs[1]).as_posix()}"
                for path in script_dirs[1].rglob("*")
                if path.is_file()
                and path.suffix in (".py", ".sh")
                and not path.name.startswith("test_")
                and "__pycache__" not in path.parts
            )
        except OSError as exc:
            issues.append(f"{script_dirs[1]}: cannot list scripts: {exc}")

    def check_script(script: str, action: object, label: str) -> None:
        if not SCRIPT.fullmatch(script) or ".." in script:
            issues.append(f"{label}: script must be a path like scripts/<name>.py or .sh: {script!r}")
            return
        live, proposal = intent_dir / script, proposed / script
        for path, root in ((live, intent_dir), (proposal, proposed)):
            if present(path) and not confined(path, root):
                return
        if action == "create" and (present(live) or not present(proposal)):
            issues.append(f"{label}: create requires a new proposed script and no live script: {script}")
        elif action == "extend" and (not present(live) or not present(proposal)):
            issues.append(f"{label}: extend requires both a live and proposed script: {script}")
        elif action == "reuse" and (not present(live) or present(proposal)):
            issues.append(f"{label}: reuse requires a live script without a proposed replacement: {script}")
        if practice_text is not None and script not in practice_text:
            issues.append(f"{label}: script {script} is not used by the effective practice")

    def references(value: object, label: str, noun: str, required: bool = True) -> set[tuple[Path, int]]:
        found: set[tuple[Path, int]] = set()
        if not isinstance(value, list) or (required and not value):
            issues.append(f"{label}: {noun}s must be a {'nonempty ' if required else ''}list")
            return found
        for reference in value:
            if not isinstance(reference, dict):
                issues.append(f"{label}: {noun} must be an object")
                continue
            filename, line = reference.get("file"), reference.get("line")
            if (
                not isinstance(filename, str)
                or not filename.strip()
                or not isinstance(line, int)
                or isinstance(line, bool)
                or line < 1
            ):
                issues.append(f"{label}: {noun} requires a relative file and positive integer line")
                continue
            relative = Path(filename)
            if relative.is_absolute() or ".." in relative.parts or len(relative.parts) < 2:
                issues.append(f"{label}: {noun} path must be relative to {run.parent}: {filename}")
                continue
            evidence = read(run.parent / relative, run.parent)
            if evidence is None:
                continue
            if line > len(evidence.splitlines()):
                issues.append(f"{label}: {filename} has no line {line}")
                continue
            location = ((run.parent / relative).resolve(), line)
            if location in found:
                issues.append(f"{label}: duplicate {noun} {filename}:{line}")
            found.add(location)
        return found

    def check_capability(capability: object, label: str) -> None:
        """What the phase needs from the deployment: the tools seen in the run, whether they work, their limits, a fallback."""
        if not isinstance(capability, dict):
            issues.append(f"{label}: capability must be an object")
            return
        label = f"{label}.capability"
        availability = capability.get("availability")
        if not isinstance(availability, str) or availability not in ("available", "unavailable", "unknown"):
            issues.append(f"{label}: invalid availability {availability!r}")
        runtime_tools = capability.get("tools")
        if not isinstance(runtime_tools, list) or any(
            not isinstance(tool, str) or not tool.strip() for tool in runtime_tools
        ):
            issues.append(f"{label}: tools must be a list of nonempty runtime IDs")
        elif availability == "available" and not runtime_tools:
            issues.append(f"{label}: available capability requires at least one runtime tool ID")
        references(capability.get("evidence"), label, "evidence reference", required=availability != "unknown")
        constraints = capability.get("constraints")
        if (
            not isinstance(constraints, list)
            or not constraints
            or any(not isinstance(limit, str) or not limit.strip() for limit in constraints)
        ):
            issues.append(f"{label}: constraints must explicitly state limits or that they are unknown")
        if not isinstance(capability.get("fallback"), str) or not capability["fallback"].strip():
            issues.append(f"{label}: fallback must be a nonempty string")

    manifest = run / "improve_phases.json"
    text = read(manifest, run)
    if text is None:
        return issues
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as exc:
        issues.append(f"{manifest}: invalid JSON: {exc}")
        return issues
    if not isinstance(data, dict) or not isinstance(data.get("phases"), list) or not data["phases"]:
        issues.append(f"{manifest}: phases must be a nonempty list")
        return issues
    found_steps: list[str] = []
    used_skills: set[str] = set()
    used_scripts: set[str] = set()
    for index, phase in enumerate(data["phases"]):
        label = f"{manifest}: phases[{index}]"
        if not isinstance(phase, dict):
            issues.append(f"{label}: phase must be an object")
            continue
        if "skill" not in phase:
            issues.append(f"{label}: skill is required (null for inline phases)")
        check_capability(phase.get("capability"), label)
        step = phase.get("step")
        if not isinstance(step, str) or step not in steps:
            issues.append(f"{label}: unknown phase step {step!r}")
        else:
            found_steps.append(step)
        kind, action, skill, script = phase.get("kind"), phase.get("action"), phase.get("skill"), phase.get("script")
        if not isinstance(kind, str) or kind not in ("research", "coordination", "validation"):
            issues.append(f"{label}: invalid phase kind {kind!r}")
        if not isinstance(action, str) or action not in ("create", "extend", "reuse", "inline"):
            issues.append(f"{label}: invalid action {action!r}")
        if not isinstance(phase.get("reason"), str) or not phase["reason"].strip():
            issues.append(f"{label}: reason must be a nonempty string")
        for key in ("inputs", "outputs"):
            value = phase.get(key)
            if not isinstance(value, list) or not value or any(not isinstance(v, str) or not v.strip() for v in value):
                issues.append(f"{label}: {key} must be a nonempty list of nonempty strings")
        valid_occurrences = references(phase.get("occurrences"), label, "occurrence")
        if action == "inline":
            if skill is not None or script is not None:
                issues.append(f"{label}: inline phases must have null skill and no script")
            if kind == "research" and len(valid_occurrences) >= 2:
                issues.append(
                    f"{label}: repeated research must create, extend or reuse a script "
                    "(or a skill, with why_not_script)"
                )
        elif script is not None and skill is not None:
            issues.append(f"{label}: name a script or a skill, not both")
        elif isinstance(script, str):
            used_scripts.add(script)
            check_script(script, action, label)
        elif isinstance(skill, str) and NAME.fullmatch(skill):
            used_skills.add(skill)
            why = phase.get("why_not_script")
            if not isinstance(why, str) or not why.strip():
                issues.append(f"{label}: a skill needs why_not_script: why code cannot carry this phase")
            if skill not in declarations:
                issues.append(f"{label}: skill {skill} is not declared in effective practice")
            check_skill(skill)
            live, proposal = [root / skill / "SKILL.md" for root in skill_roots]
            if action == "create" and (present(live) or not present(proposal)):
                issues.append(f"{label}: create requires a new proposed skill and no live skill: {skill}")
            elif action == "extend" and (not present(live) or not present(proposal)):
                issues.append(f"{label}: extend requires both a live and proposed skill: {skill}")
            elif action == "reuse" and (not present(live) or present(proposal)):
                issues.append(f"{label}: reuse requires a live skill without a proposed replacement: {skill}")
        else:
            issues.append(f"{label}: non-inline phases require a script path or a portable skill name")
    for step in steps:
        if found_steps.count(step) != 1:
            issues.append(f"{manifest}: phase {step!r} must appear exactly once")
    for name in declarations:
        if name not in used_skills:
            issues.append(f"{practice}: declared skill {name} is unreferenced by phases")
    for script in proposed_scripts:
        if script not in used_scripts:
            issues.append(f"{manifest}: proposed script {script} is unreferenced by phases")
    for name in proposed_names:
        if name not in used_skills:
            issues.append(f"{manifest}: proposed skill {name} is unreferenced by phases")
        if name not in declarations:
            issues.append(f"{practice}: proposed skill {name} is not declared")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--intent-dir", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        issues = validate(args.run, args.intent_dir)
    except (OSError, ValueError, TypeError, RuntimeError, RecursionError) as exc:
        issues = [f"validation failed: {exc}"]
    result = {"ok": not issues, "issues": issues}
    destination = args.out or args.run / "improve_validation.json"
    temporary = None
    try:
        try:
            existing = destination.lstat()
            mode = stat.S_IMODE(existing.st_mode) if stat.S_ISREG(existing.st_mode) else 0o644
        except FileNotFoundError:
            mode = 0o644
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as output:
            temporary = Path(output.name)
            output.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        temporary.chmod(mode)
        os.replace(temporary, destination)
        temporary = None
    except (OSError, ValueError) as exc:
        result["issues"].append(f"cannot write validation result {destination}: {exc}")
        result["ok"] = False
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as exc:
                result["issues"].append(f"cannot remove temporary validation result {temporary}: {exc}")
                result["ok"] = False
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
