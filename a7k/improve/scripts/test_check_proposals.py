"""Regression tests for improvement phase inventories and actual proposed skill files."""

import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_proposals  # noqa: E402


class Proposals(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.intent = self.root / "intents" / "subject"
        self.intent.mkdir(parents=True)
        self.run = self.root / "report" / "subject" / "20261105-010000"
        self.run.mkdir(parents=True)
        (self.run / "notes.md").write_text("Read the inputs.\nRead another input.\nCombine the findings.\n")
        self.proposed = self.run / "proposals" / "intents" / "subject"
        self.proposed.mkdir(parents=True)
        self.step = "Step 1: Read the inputs (5 minutes)"
        self.practice()
        self.phase = {
            "step": self.step,
            "kind": "research",
            "inputs": ["source documents"],
            "outputs": ["verified observations"],
            "occurrences": [{"file": f"{self.run.name}/notes.md", "line": 1}],
            "action": "inline",
            "skill": None,
            "reason": "A single bounded check has no repeated method to extract.",
        }
        self.capability = {
            "tools": ["file"],
            "availability": "available",
            "evidence": [{"file": f"{self.run.name}/notes.md", "line": 1}],
            "constraints": ["Read-only access; throughput limits are unknown."],
            "fallback": "Record unreadable files as gaps.",
        }
        self.phase["capability"] = self.capability
        self.manifest()

    def practice(self, skills=(), steps=None, proposed=False):
        target = self.proposed if proposed else self.intent
        text = f"---\nskills: [{', '.join(skills)}]\n---\n\n# Practice\n\n## Procedure\n\n"
        text += "\n\n".join(f"### {step}\nRead the inputs." for step in (steps or [self.step]))
        (target / "practice.md").write_text(text + "\n\n## Failure handling\nKeep the gaps explicit.\n")

    def skill(self, name="source-check", proposed=False, **fields):
        target = (self.proposed if proposed else self.intent) / "skills" / name / "SKILL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        values = {"name": name, "description": "Check a source against its stated claim.", **fields}
        target.write_text(
            "---\n"
            + "".join(f"{key}: {value}\n" for key, value in values.items())
            + "---\n\n# Source check\n\n## Inputs\nA source and a claim.\n\n## Outputs\nA check.\n\n## Procedure\nRead and compare.\n"
        )
        return target

    def manifest(self, phases=None):
        (self.run / "improve_phases.json").write_text(json.dumps({"phases": phases or [self.phase]}))

    def with_capability(self, **changes):
        """Write the inventory with the phase's capability changed (a key set to None is removed)."""
        capability = {**self.capability, **changes}
        self.phase["capability"] = {key: value for key, value in capability.items() if value is not None}
        self.manifest()

    def check(self):
        return check_proposals.validate(self.run, self.intent)

    def assert_issue(self, fragment):
        issues = self.check()
        self.assertTrue(any(fragment in issue for issue in issues), issues)

    def use_skill(self, action="create", name="source-check"):
        self.phase.update(action=action, skill=name, why_not_script="The method is a judgment no script can make.")
        self.practice([name], proposed=True)
        self.manifest()

    def script(self, path="scripts/check_source.py", proposed=False):
        target = (self.proposed if proposed else self.intent) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("print('checked')\n")
        return target

    def use_script(self, action="create", path="scripts/check_source.py"):
        self.phase.update(action=action, skill=None, script=path)
        second = {"file": f"{self.run.name}/notes.md", "line": 2}
        if second not in self.phase["occurrences"]:
            self.phase["occurrences"].append(second)
        # the effective practice names the script in a step
        practice = self.proposed / "practice.md"
        self.practice(proposed=True)
        practice.write_text(practice.read_text().replace("Read the inputs.", f"Run {path} on the inputs.", 1))
        self.manifest()

    def test_old_improvement_without_a_manifest_is_rejected(self):
        (self.run / "improve_phases.json").unlink()
        (self.run / "improve.md").write_text("A proposed practice, but no phase inventory.\n")
        self.assert_issue("improve_phases.json")

    def test_one_off_research_and_coordination_can_remain_inline_without_skills(self):
        self.assertEqual(self.check(), [])
        self.phase.update(kind="coordination", reason="Combine the bounded outputs once.")
        self.phase["occurrences"].append({"file": f"{self.run.name}/notes.md", "line": 2})
        self.manifest()
        self.assertEqual(self.check(), [])

    def test_repeated_research_requires_an_actual_declared_skill(self):
        self.phase["occurrences"].append({"file": f"{self.run.name}/notes.md", "line": 2})
        self.manifest()
        self.assert_issue("repeated research")
        self.use_skill()
        self.assert_issue("cannot read file")
        self.skill(proposed=True)
        self.assertEqual(self.check(), [])
        self.practice(proposed=True)
        self.assert_issue("not declared")

    def test_create_extend_and_reuse_have_distinct_file_requirements(self):
        self.use_skill("create")
        proposed = self.skill(proposed=True)
        self.assertEqual(self.check(), [])
        live = self.skill()
        self.assert_issue("create requires")
        self.phase["action"] = "extend"
        self.manifest()
        self.assertEqual(self.check(), [])
        live.unlink()
        self.assert_issue("extend requires")
        self.skill()
        self.phase["action"] = "reuse"
        self.manifest()
        self.assert_issue("reuse requires")
        proposed.unlink()
        self.assertEqual(self.check(), [])
        live.unlink()
        self.assert_issue("reuse requires")

    def test_effective_proposed_practice_replaces_live_step_inventory(self):
        self.practice(steps=["Step 1: An obsolete procedure"])
        self.practice(proposed=True)
        self.assertEqual(self.check(), [])
        (self.proposed / "practice.md").unlink()
        self.assert_issue("unknown phase step")

    def test_every_procedure_step_must_appear_once_and_unknown_steps_are_rejected(self):
        second = "Step 2: Combine the findings"
        self.practice(steps=[self.step, second])
        self.assert_issue("must appear exactly once")
        extra = {**self.phase, "step": second, "kind": "coordination"}
        self.manifest([self.phase, extra])
        self.assertEqual(self.check(), [])
        self.manifest([self.phase, self.phase, extra])
        self.assert_issue("must appear exactly once")
        self.manifest([{**self.phase, "step": "Step 99: Unknown"}, extra])
        self.assert_issue("unknown phase step")

    def test_fenced_step_and_section_examples_do_not_change_the_real_procedure(self):
        second = "Step 2: Combine the findings"
        self.practice(steps=[self.step, second])
        self.manifest([self.phase, {**self.phase, "step": second, "kind": "coordination"}])
        path = self.intent / "practice.md"
        original = path.read_text()
        for opening, closing in (("```markdown", "```"), ("   ~~~markdown", "  ~~~")):
            with self.subTest(opening=opening):
                example = f"{opening}\n## Example section\n### Step 99: Literal example\n{closing}\n\n"
                path.write_text(original.replace(f"### {second}", example + f"### {second}"))
                self.assertEqual(self.check(), [])

    def test_shorter_inner_fences_cannot_end_a_longer_fenced_example(self):
        path = self.intent / "practice.md"
        original = path.read_text()
        for marker in ("`", "~"):
            with self.subTest(marker=marker):
                example = f" {marker * 4}markdown\n{marker * 3}\n### Step 99: Still in the example\n   {marker * 5}\n\n"
                path.write_text(original.replace("## Failure handling", example + "## Failure handling"))
                self.assertEqual(self.check(), [])

    def test_real_phases_after_a_fence_still_require_inventory_coverage(self):
        path = self.intent / "practice.md"
        path.write_text(
            path.read_text().replace(
                "## Failure handling",
                "```markdown\n### Step 99: Example only\n```\n\n### Step 2: Real missing phase\nRead.\n\n## Failure handling",
            )
        )
        issues = self.check()
        self.assertTrue(
            any("Step 2: Real missing phase" in issue and "exactly once" in issue for issue in issues), issues
        )
        self.assertFalse(any("Step 99" in issue for issue in issues), issues)

    def test_skill_contract_headings_inside_fences_do_not_satisfy_required_sections(self):
        self.use_skill()
        path = self.skill(proposed=True)
        front = path.read_text().split("---", 2)[:2]
        for marker in ("```", "~~~"):
            with self.subTest(marker=marker):
                path.write_text(
                    "---".join(front) + f"---\n# Example\n{marker}markdown\n"
                    "## Inputs\n## Outputs\n## Procedure\n" + marker + "\n"
                )
                issues = self.check()
                for section in ("Inputs", "Outputs", "Procedure"):
                    self.assertTrue(any(f"missing ## {section}" in issue for issue in issues), issues)

    def test_occurrences_must_name_existing_confined_files_and_existing_lines(self):
        for occurrence, expected in (
            ({"file": "../outside.md", "line": 1}, "relative"),
            ({"file": str(self.run / "notes.md"), "line": 1}, "relative"),
            ({"file": f"{self.run.name}/missing.md", "line": 1}, "cannot read file"),
            ({"file": f"{self.run.name}/notes.md", "line": 4}, "has no line 4"),
            ({"file": f"{self.run.name}/notes.md", "line": 0}, "positive integer"),
            ({"file": f"{self.run.name}/notes.md", "line": True}, "positive integer"),
        ):
            with self.subTest(occurrence=occurrence):
                self.phase["occurrences"] = [occurrence]
                self.manifest()
                self.assert_issue(expected)

    def test_occurrences_can_cite_an_earlier_run_but_cannot_repeat_a_reference(self):
        earlier = self.run.parent / "20261104-010000"
        earlier.mkdir()
        (earlier / "notes.md").write_text("The same research method was used.\n")
        occurrence = {"file": f"{earlier.name}/notes.md", "line": 1}
        self.phase["occurrences"] = [occurrence]
        self.manifest()
        self.assertEqual(self.check(), [])
        self.phase["occurrences"].append(occurrence)
        self.manifest()
        self.assert_issue("duplicate occurrence")

    def test_symlinked_evidence_and_live_or_proposed_skills_cannot_escape_their_roots(self):
        outside = self.root / "outside.md"
        outside.write_text("outside\n")
        (self.run / "linked.md").symlink_to(outside)
        self.phase["occurrences"] = [{"file": f"{self.run.name}/linked.md", "line": 1}]
        self.manifest()
        self.assert_issue("path escapes")
        self.phase["occurrences"] = [{"file": f"{self.run.name}/notes.md", "line": 1}]
        self.use_skill("reuse")
        live = self.intent / "skills" / "source-check" / "SKILL.md"
        live.parent.mkdir(parents=True)
        live.symlink_to(outside)
        self.assert_issue("path escapes")
        live.unlink()
        self.use_skill("create")
        proposal = self.proposed / "skills" / "source-check" / "SKILL.md"
        proposal.parent.mkdir(parents=True)
        proposal.symlink_to(outside)
        self.assert_issue("path escapes")

    def test_skill_names_and_the_package_contract_are_validated(self):
        self.use_skill()
        path = self.skill(proposed=True)
        complete = path.read_text()
        for text, issue in (
            (complete.replace("name: source-check", "name: another-name"), "name must match"),
            (
                complete.replace("description: Check a source against its stated claim.", 'description: ""'),
                "description",
            ),
            (complete.replace("## Inputs", "## Input"), "missing ## Inputs"),
            (complete.replace("## Outputs", "## Output"), "missing ## Outputs"),
            (complete.replace("## Procedure", "## Steps"), "missing ## Procedure"),
        ):
            with self.subTest(issue=issue):
                path.write_text(text)
                self.assert_issue(issue)
        path.write_text(complete)
        self.practice(["source-check", "source-check"], proposed=True)
        self.assert_issue("duplicate skill declarations")
        self.practice(["Bad_Name"], proposed=True)
        self.assert_issue("invalid portable skill name")

    def test_unreferenced_proposed_skills_are_not_accepted(self):
        self.skill(proposed=True)
        self.assert_issue("unreferenced")
        self.practice(["source-check"], proposed=True)
        self.assert_issue("unreferenced")
        self.use_skill()
        self.assertEqual(self.check(), [])

    def test_repeated_research_is_satisfied_by_a_script_and_needs_no_skill(self):
        self.use_script("create")
        self.assert_issue("create requires a new proposed script")
        self.script(proposed=True)
        self.assertEqual(self.check(), [])

    def test_script_create_extend_and_reuse_have_distinct_file_requirements(self):
        self.use_script("create")
        self.script(proposed=True)
        self.assertEqual(self.check(), [])
        self.script()
        self.assert_issue("create requires")
        self.use_script("extend")
        self.assertEqual(self.check(), [])
        (self.proposed / "scripts/check_source.py").unlink()
        self.assert_issue("extend requires both")
        self.use_script("reuse")
        self.assertEqual(self.check(), [])
        self.script(proposed=True)
        self.assert_issue("reuse requires")

    def test_a_script_must_be_used_by_the_practice_and_have_a_safe_path(self):
        self.use_script("create")
        self.script(proposed=True)
        practice = self.proposed / "practice.md"
        practice.write_text(practice.read_text().replace("scripts/check_source.py", "something"))
        self.assert_issue("not used by the effective practice")
        for bad in ("../outside.py", "scripts/../x.py", "/etc/x.py", "scripts/x.txt"):
            with self.subTest(path=bad):
                self.use_script("create", bad)
                self.assert_issue("script must be a path like")

    def test_a_skill_needs_the_reason_no_script_can_do_the_phase(self):
        self.use_skill()
        self.skill(proposed=True)
        self.assertEqual(self.check(), [])
        del self.phase["why_not_script"]
        self.manifest()
        self.assert_issue("why_not_script")
        self.phase.update(why_not_script=" ")
        self.manifest()
        self.assert_issue("why_not_script")

    def test_a_phase_names_a_script_or_a_skill_not_both_and_inline_names_neither(self):
        self.use_script("create")
        self.script(proposed=True)
        self.phase["skill"] = "source-check"
        self.manifest()
        self.assert_issue("a script or a skill, not both")
        self.phase.update(action="inline", skill=None, script="scripts/check_source.py")
        self.manifest()
        self.assert_issue("inline phases must have null skill and no script")

    def test_an_unreferenced_proposed_script_is_not_accepted_but_its_test_is(self):
        self.script(proposed=True)
        self.script("scripts/test_check_source.py", proposed=True)
        self.assert_issue("proposed script scripts/check_source.py is unreferenced")
        self.assertFalse(any("test_check_source" in issue for issue in self.check()))
        self.use_script("create")
        self.assertEqual(self.check(), [])

    def test_declared_unused_skills_are_still_validated(self):
        self.practice(["missing-existing"])
        self.assert_issue("cannot read file")

    def test_malformed_json_schema_and_contract_fields_return_diagnostics(self):
        manifest = self.run / "improve_phases.json"
        for payload in ("{", "[]", '{"phases": []}', '{"phases": [null]}'):
            with self.subTest(payload=payload):
                manifest.write_text(payload)
                self.assertTrue(self.check())
        for key, value in (
            ("kind", []),
            ("action", {}),
            ("inputs", []),
            ("outputs", [None]),
            ("reason", ""),
            ("occurrences", []),
            ("skill", "not-inline"),
        ):
            with self.subTest(key=key):
                phase = copy.deepcopy(self.phase)
                phase[key] = value
                self.manifest([phase])
                self.assertTrue(self.check())
        phase = {key: value for key, value in self.phase.items() if key != "skill"}
        self.manifest([phase])
        self.assert_issue("skill is required")

    def test_quoted_single_line_front_matter_fields_are_supported(self):
        self.use_skill()
        path = self.skill(proposed=True, description='"A check: with a colon"')
        path.write_text(path.read_text().replace("name: source-check", "name: 'source-check'"))
        self.practice(["'source-check'"], proposed=True)
        self.assertEqual(self.check(), [])

    def test_standard_nested_metadata_and_multiline_descriptions_are_accepted(self):
        self.use_skill()
        path = self.skill(proposed=True)
        for style in ("|", ">"):
            with self.subTest(style=style):
                path.write_text(
                    f"---\nname: source-check\ndescription: {style}\n"
                    "  Use when checking a source.\n  Compare the stated claim with its evidence.\n"
                    "license: Apache-2.0\nmetadata:\n  hermes:\n    category: business-finance\n"
                    "    tags:\n      - research\n      - evidence\n---\n"
                    "## Inputs\nA source.\n## Outputs\nA check.\n## Procedure\nRead and compare.\n"
                )
                self.assertEqual(self.check(), [])

    def test_unused_live_skills_are_not_preloaded_without_a_phase_consumer(self):
        self.skill()
        self.practice(["source-check"])
        self.assert_issue("declared skill source-check is unreferenced")

    def test_every_phase_needs_a_capability(self):
        del self.phase["capability"]
        self.manifest()
        self.assert_issue("capability must be an object")

    def test_available_and_unavailable_capabilities_require_evidence(self):
        for availability in ("available", "unavailable"):
            with self.subTest(availability=availability):
                self.with_capability(availability=availability, evidence=[])
                self.assert_issue("evidence references must be a nonempty list")
        self.with_capability(tools=[])
        self.assert_issue("requires at least one runtime tool ID")

    def test_unknown_or_unavailable_capabilities_have_a_fallback_and_no_invented_tools(self):
        self.with_capability(
            availability="unknown",
            tools=[],
            evidence=[],
            constraints=["Runtime availability and request limits are unknown."],
            fallback="Use supplied local files and disclose unverified remote evidence.",
        )
        self.assertEqual(self.check(), [])
        self.with_capability(availability="unavailable", tools=[])
        self.assertEqual(self.check(), [])

    def test_capability_evidence_uses_the_same_confinement_and_line_checks_as_occurrences(self):
        for evidence, fragment in (
            ([{"file": "../outside.md", "line": 1}], "relative"),
            ([{"file": f"{self.run.name}/missing.md", "line": 1}], "cannot read file"),
            ([{"file": f"{self.run.name}/notes.md", "line": 99}], "has no line 99"),
            ([{"file": f"{self.run.name}/notes.md", "line": True}], "positive integer"),
            (self.capability["evidence"] * 2, "duplicate evidence reference"),
        ):
            with self.subTest(evidence=evidence):
                self.with_capability(evidence=evidence)
                self.assert_issue(fragment)
        outside = self.root / "outside.md"
        outside.write_text("outside\n")
        (self.run / "outside.md").symlink_to(outside)
        self.with_capability(evidence=[{"file": f"{self.run.name}/outside.md", "line": 1}])
        self.assert_issue("path escapes")

    def test_malformed_capabilities_return_diagnostics(self):
        for value in ("file", [], None):
            with self.subTest(capability=value):
                self.phase["capability"] = value
                self.manifest()
                self.assertTrue(self.check())
        for key, value in (
            ("tools", "file"),
            ("tools", [None]),
            ("availability", "maybe"),
            ("availability", {}),
            ("evidence", None),
            ("constraints", []),
            ("constraints", [None]),
            ("fallback", ""),
        ):
            with self.subTest(key=key, value=value):
                self.with_capability(**{key: value})
                self.assertTrue(self.check())
        for key in self.capability:
            with self.subTest(missing=key):
                self.phase["capability"] = {name: value for name, value in self.capability.items() if name != key}
                self.manifest()
                self.assertTrue(self.check())

    def test_cli_atomically_replaces_output_symlinks_without_changing_the_target(self):
        script = Path(check_proposals.__file__)
        command = [sys.executable, str(script), "--run", str(self.run), "--intent-dir", str(self.intent)]
        for custom in (False, True):
            with self.subTest(custom=custom):
                victim = self.root / f"preserved-{custom}.txt"
                victim.write_text("Preserve this file.\n")
                victim.chmod(0o600)
                destination = self.root / "custom.json" if custom else self.run / "improve_validation.json"
                destination.symlink_to(victim)
                done = subprocess.run(
                    [*command, *(["--out", str(destination)] if custom else [])], capture_output=True, text=True
                )
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(victim.read_text(), "Preserve this file.\n")
                self.assertEqual(victim.stat().st_mode & 0o777, 0o600)
                self.assertEqual(destination.stat().st_mode & 0o777, 0o644)
                self.assertFalse(destination.is_symlink())
                self.assertEqual(json.loads(destination.read_text()), {"ok": True, "issues": []})
                self.assertEqual(list(destination.parent.glob(f".{destination.name}.*.tmp")), [])

    def test_atomic_results_are_readable_and_preserve_an_existing_regular_files_mode(self):
        destination = self.run / "improve_validation.json"
        arguments = ["--run", str(self.run), "--intent-dir", str(self.intent)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_proposals.main(arguments), 0)
        self.assertEqual(destination.stat().st_mode & 0o777, 0o644)
        destination.chmod(0o600)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_proposals.main(arguments), 0)
        self.assertEqual(destination.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(destination.read_text()), {"ok": True, "issues": []})

    def test_failed_atomic_output_write_preserves_previous_result_and_removes_temporary_files(self):
        destination = self.run / "improve_validation.json"
        destination.write_text("Previous validation result.\n")
        output = io.StringIO()
        with mock.patch.object(check_proposals.os, "replace", side_effect=PermissionError("permission denied")):
            with redirect_stdout(output):
                status = check_proposals.main(["--run", str(self.run), "--intent-dir", str(self.intent)])
        self.assertEqual(status, 1)
        result = json.loads(output.getvalue())
        self.assertFalse(result["ok"])
        self.assertTrue(any("permission denied" in issue for issue in result["issues"]), result)
        self.assertEqual(destination.read_text(), "Previous validation result.\n")
        self.assertEqual(list(destination.parent.glob(f".{destination.name}.*.tmp")), [])

    def test_unwritable_output_parent_returns_a_diagnostic(self):
        parent = self.root / "not-a-directory"
        parent.write_text("Preserve.\n")
        output = io.StringIO()
        with redirect_stdout(output):
            status = check_proposals.main(
                ["--run", str(self.run), "--intent-dir", str(self.intent), "--out", str(parent / "result.json")]
            )
        self.assertEqual(status, 1)
        self.assertFalse(json.loads(output.getvalue())["ok"])
        self.assertEqual(parent.read_text(), "Preserve.\n")

    def test_the_cli_writes_valid_and_invalid_results_with_matching_exit_status(self):
        script = Path(check_proposals.__file__)
        command = [sys.executable, str(script), "--run", str(self.run), "--intent-dir", str(self.intent)]
        done = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), {"ok": True, "issues": []})
        default = self.run / "improve_validation.json"
        self.assertEqual(json.loads(default.read_text()), json.loads(done.stdout))
        manifest = self.run / "improve_phases.json"
        manifest.write_text("not JSON")
        destination = self.root / "validation" / "result.json"
        done = subprocess.run([*command, "--out", str(destination)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, done.stderr)
        result = json.loads(done.stdout)
        self.assertFalse(result["ok"])
        self.assertEqual(json.loads(destination.read_text()), result)
        self.assertEqual(manifest.read_text(), "not JSON")


if __name__ == "__main__":
    unittest.main()
