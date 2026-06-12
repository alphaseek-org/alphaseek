import sys
from types import ModuleType, SimpleNamespace

from alphaseek.functions import team as team_functions


class DummyMember:
    def __init__(self, role="tester", name="test"):
        class Meta:
            pass

        self.metadata = Meta()
        self.metadata.name = name
        self.metadata.role = role
        self.metadata.description = f"A {role}"
        self.metadata.full_name = f"{name.capitalize()} Test"
        self.metadata.email = f"{name}@test.example.com"


class DummyTeamManagerInContext:
    def __init__(self, discovery_paths=None, config=None):
        pass

    def discover_members(self):
        return {"klaus": DummyMember("programme-manager", "klaus")}

    def get_member(self, name):
        return DummyMember("programme-manager", name)

    def intro_member(self, name):
        return f"Intro content for {name}"


def _make_fake_team_module_class(success_intro=True, raise_on_intro=None, raise_on_get=None):
    mod = ModuleType("alphaseek.team")

    class TeamManagerError(Exception):
        pass

    class TeamManager:
        def __init__(self, discovery_paths=None, config=None):
            self._discovery_paths = discovery_paths
            self._config = config

        def discover_members(self):
            return {"klaus": DummyMember("programme-manager", "klaus")}

        def get_member(self, name):
            if raise_on_get:
                raise TeamManagerError(raise_on_get)
            return DummyMember("programme-manager", name)

        def intro_member(self, name):
            if raise_on_intro:
                raise TeamManagerError(raise_on_intro)
            return f"Intro content for {name}"

    mod.TeamManager = TeamManager
    mod.TeamManagerError = TeamManagerError
    sys.modules["alphaseek.team"] = mod
    return mod


async def test_intro_member_success_with_context():
    ctx = SimpleNamespace()
    ctx.config = SimpleNamespace()
    ctx.team_manager = DummyTeamManagerInContext()

    res = await team_functions.intro_member(ctx, "klaus")
    assert isinstance(res, dict) and res.get("ok") is True
    assert "Intro content" in res.get("content", "")
    assert res.get("error") is None
    assert "metadata" in res
    assert res["metadata"]["name"] == "klaus"
    assert res["metadata"]["full_name"] == "Klaus Test"
    assert res["metadata"]["email"] == "klaus@test.example.com"


async def test_intro_member_creates_manager_when_missing(monkeypatch):
    _make_fake_team_module_class(success_intro=True)
    ctx = SimpleNamespace()
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.intro_member(ctx, "alice")
    assert res["ok"] is True
    assert "Intro content for alice" in res["content"]
    assert res["error"] is None


async def test_intro_member_member_not_found_error(monkeypatch):
    _make_fake_team_module_class(success_intro=False, raise_on_intro="Member not found")
    ctx = SimpleNamespace()
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.intro_member(ctx, "nonexistent")
    assert res["ok"] is False
    assert "not found" in str(res["error"]).lower()


async def test_intro_member_teammanager_error_handling(monkeypatch):
    _make_fake_team_module_class(success_intro=False, raise_on_intro="boom")
    ctx = SimpleNamespace()
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.intro_member(ctx, "bob")
    assert res["ok"] is False
    assert "boom" in str(res["error"])


async def test_intro_member_general_exception_handling(monkeypatch):
    _make_fake_team_module_class(success_intro=True)
    # Patch intro_member to raise a generic exception on access
    mod = sys.modules["alphaseek.team"]

    class FaultyTeamManager:
        def __init__(self, discovery_paths=None, config=None):
            pass

        def discover_members(self):
            return {}

        def get_member(self, name):
            return DummyMember("role", name)

        def intro_member(self, name):
            raise ValueError("unexpected error")

    mod.TeamManager = FaultyTeamManager

    ctx = SimpleNamespace()
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.intro_member(ctx, "any")
    assert res["ok"] is False
    assert res["content"] is None
    assert res["error"].startswith("Internal error:")


async def test_assign_tasks_success(monkeypatch):
    class AssignedTeamManager:
        def __init__(self, discovery_paths=None, config=None):
            pass

        async def assign_tasks(self, ssn, assignments, messages_ref):
            results = []
            for a in assignments:
                results.append({"name": a["name"], "task": a["task"], "ok": True})
            return results

    mod = ModuleType("alphaseek.team")
    mod.TeamManager = AssignedTeamManager
    mod.TeamManagerError = Exception
    sys.modules["alphaseek.team"] = mod

    ctx = SimpleNamespace()
    ctx.session_id = "sess-1"
    ctx.messages_ref = SimpleNamespace(key="msg")
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    assignments = [{"name": "alice", "task": "Task1"}]
    res = await team_functions.assign_tasks(ctx, assignments)
    assert res["ok"] is True
    assert isinstance(res["results"], list)
    assert len(res["results"]) == 1
    assert res["results"][0]["name"] == "alice"


async def test_assign_tasks_no_session_id_error():
    class DummyTM:
        async def assign_tasks(self, ssn, assignments, messages_ref):
            return []

    mod = ModuleType("alphaseek.team")
    mod.TeamManager = DummyTM
    mod.TeamManagerError = Exception
    sys.modules["alphaseek.team"] = mod
    ctx = SimpleNamespace()
    ctx.session_id = None
    ctx.messages_ref = SimpleNamespace(key="x")
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.assign_tasks(ctx, [{"name": "alice", "task": "T"}])
    assert res["ok"] is False
    assert "session context" in res["error"].lower()


async def test_assign_tasks_no_messages_ref_success():
    class DummyTM:
        def __init__(self, discovery_paths=None, config=None):
            pass

        async def assign_tasks(self, ssn, assignments, messages_ref):
            assert ssn == "sess-1"
            assert messages_ref is None
            return [{"name": assignments[0]["name"], "ok": True, "result": "done"}]

    mod = ModuleType("alphaseek.team")
    mod.TeamManager = DummyTM
    mod.TeamManagerError = Exception
    sys.modules["alphaseek.team"] = mod
    ctx = SimpleNamespace()
    ctx.session_id = "sess-1"
    ctx.messages_ref = None
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.assign_tasks(ctx, [{"name": "alice", "task": "T"}])
    assert res["ok"] is True
    assert res["results"][0]["name"] == "alice"


async def test_assign_tasks_empty_assignments_error():
    class DummyTM:
        async def assign_tasks(self, ssn, assignments, messages_ref):
            return []

    mod = ModuleType("alphaseek.team")
    mod.TeamManager = DummyTM
    mod.TeamManagerError = Exception
    sys.modules["alphaseek.team"] = mod
    ctx = SimpleNamespace()
    ctx.session_id = "sess-1"
    ctx.messages_ref = SimpleNamespace(key="k")
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.assign_tasks(ctx, [])
    assert res["ok"] is False
    assert "No assignments provided" in res["error"]


async def test_assign_tasks_teammanager_error_handling(monkeypatch):
    class FailedTM:
        async def assign_tasks(self, ssn, assignments, messages_ref):
            raise Exception("boom")

    mod = ModuleType("alphaseek.team")
    mod.TeamManager = FailedTM
    mod.TeamManagerError = Exception
    sys.modules["alphaseek.team"] = mod
    ctx = SimpleNamespace()
    ctx.session_id = "sess-1"
    ctx.messages_ref = SimpleNamespace(key="k")
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.assign_tasks(ctx, [{"name": "alice", "task": "T"}])
    assert res["ok"] is False
    assert "Internal error" in res["error"] or "boom" in res["error"]


async def test_assign_tasks_general_exception_handling(monkeypatch):
    class FaultTM:
        async def assign_tasks(self, ssn, assignments, messages_ref):
            raise ValueError("unexpected")

    mod = ModuleType("alphaseek.team")
    mod.TeamManager = FaultTM
    mod.TeamManagerError = Exception
    sys.modules["alphaseek.team"] = mod
    ctx = SimpleNamespace()
    ctx.session_id = "sess-1"
    ctx.messages_ref = SimpleNamespace(key="k")
    ctx.config = SimpleNamespace(team_path=None)
    ctx.team_manager = None
    res = await team_functions.assign_tasks(ctx, [{"name": "alice", "task": "T"}])
    assert res["ok"] is False
    assert res["error"].startswith("Internal error:")
