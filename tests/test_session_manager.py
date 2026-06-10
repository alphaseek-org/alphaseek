"""Unit tests for alphaseek.session.SessionManager."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from alphaseek.config import Config
from alphaseek.models import (
    DEFAULT_MODEL_TAG,
    ModelConfig,
    ProviderConfig,
    Session,
    SessionMetadata,
)
from alphaseek.session import SessionManager
from alphaseek.storage import StorageBackend


class InMemoryStorage(StorageBackend):
    """Simple in-memory storage backend for tests."""

    def __init__(self) -> None:
        self.sessions: dict[str, Session] = {}

    def save_session(self, session: Session) -> None:
        self.sessions[session.id] = session

    def load_session(self, session_id: str) -> Session | None:
        return self.sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False

    def list_sessions(self) -> list[SessionMetadata]:
        metas = [SessionMetadata.from_session(s) for s in self.sessions.values()]
        metas.sort(key=lambda m: m.updated_at, reverse=True)
        return metas

    def session_exists(self, session_id: str) -> bool:
        return session_id in self.sessions

    def export_session(self, session_id: str, output_path: Path) -> bool:
        if session_id not in self.sessions:
            return False
        # Simple export: write a tiny JSON-like representation
        data = self.sessions[session_id].to_dict()
        output_path.write_text(str(data))
        return True

    def get_session_refs(self, session_id: str):
        if session_id not in self.sessions:
            return None
        return {
            "metadata_ref": f"meta-{session_id}",
            "messages_ref": f"msgs-{session_id}",
        }


@pytest.fixture
def model_config():
    # A minimal model config to allow SessionManager.create_session to build ProviderConfig
    mc = ModelConfig(
        name="default-model",
        model="gpt-4",
        endpoint="/v1/chat/completions",
        tags=[DEFAULT_MODEL_TAG],
    )
    return mc


@pytest.fixture
def test_config(model_config) -> Config:
    cfg = Config()
    cfg.data_dir = Path("/tmp/alphaseek")
    cfg.model_configs = [model_config]
    return cfg


def test_init_with_custom_config_and_storage(test_config):
    storage = InMemoryStorage()
    mgr = SessionManager(config=test_config, storage_backend=storage)
    assert isinstance(mgr, SessionManager)
    assert mgr.config is test_config
    assert mgr.storage is storage


def test_init_with_default_config_uses_provided_backend_and_config(monkeypatch, tmp_path):
    class DummyBackend(InMemoryStorage):
        def __init__(self, sessions_dir=None):
            super().__init__()
            self.sessions_dir = sessions_dir

    monkeypatch.setattr("alphaseek.agent.storage.AgentStorageBackend", DummyBackend)

    cfg = Config()
    cfg.data_dir = tmp_path
    cfg.model_configs = [
        ModelConfig(
            name="m", model="gpt-4", endpoint="/v1/chat/completions", tags=[DEFAULT_MODEL_TAG]
        )
    ]

    def fake_load(cls, config_path=None):
        return cfg

    monkeypatch.setattr(Config, "load", classmethod(fake_load), raising=True)

    mgr = SessionManager()
    assert isinstance(mgr, SessionManager)
    assert isinstance(mgr.storage, DummyBackend)
    assert mgr.config is cfg


def test_create_session_basic_and_provider_config(monkeypatch, test_config):
    storage = InMemoryStorage()

    class DummySkillManager:
        def __init__(self, discovery_paths=None, max_skill_size_mb=None):
            pass

        def list_skills(self, enabled_only=True):
            class S:
                id = "skill_example"

            return [S()]

        @classmethod
        def clear_singleton_cache(cls):
            pass

    monkeypatch.setattr("alphaseek.skills.manager.SkillManager", DummySkillManager)

    mgr = SessionManager(config=test_config, storage_backend=storage)
    session = mgr.create_session(title="Test Create Session")
    assert isinstance(session, Session)
    assert session.title == "Test Create Session"
    assert mgr.get_current_session() is session
    assert session.active_skills == ["skill_example"]


def test_load_and_nonexistent_session(test_config):
    storage = InMemoryStorage()
    # Create a session and save to storage
    s = Session.create_new(title="Loadable", provider_config=ProviderConfig.default())
    storage.save_session(s)
    mgr = SessionManager(config=test_config, storage_backend=storage)

    loaded = mgr.load_session(s.id)
    assert loaded is not None
    assert loaded.id == s.id
    assert mgr.get_current_session() is loaded

    not_found = mgr.load_session("nonexistent-id")
    assert not_found is None


def test_save_session_and_callback(tmp_path, test_config, monkeypatch):
    storage = InMemoryStorage()
    mgr = SessionManager(config=test_config, storage_backend=storage)
    s = Session.create_new(title="To Save", provider_config=ProviderConfig.default())
    mgr.set_current_session(s)

    called = {}

    def cb(saved_session):
        called["id"] = saved_session.id

    mgr.register_save_callback(cb)

    mgr.save_session()
    assert called.get("id") == s.id
    # storage should have the session saved
    assert storage.load_session(s.id) is not None

    # test save with explicit session argument
    s2 = Session.create_new(title="Another", provider_config=ProviderConfig.default())
    storage.save_session(s2)
    mgr.save_session(s2)
    assert storage.load_session(s2.id) is not None

    # test no session to save does not crash
    mgr2 = SessionManager(config=test_config, storage_backend=storage)
    mgr2.save_session()


def test_delete_session_and_current_update(test_config):
    storage = InMemoryStorage()
    s = Session.create_new(title="DelMe", provider_config=ProviderConfig.default())
    storage.save_session(s)
    mgr = SessionManager(config=test_config, storage_backend=storage)
    # delete existing
    assert mgr.delete_session(s.id) is True
    assert storage.load_session(s.id) is None

    # deleting non-existent
    assert mgr.delete_session("does-not-exist") is False

    # deleting current session clears reference
    s2 = Session.create_new(title="Cur", provider_config=ProviderConfig.default())
    storage.save_session(s2)
    mgr.set_current_session(s2)
    assert mgr.get_current_session() is s2
    assert mgr.delete_session(s2.id) is True
    assert mgr.get_current_session() is None


def test_list_and_get_last_sessions(test_config):
    storage = InMemoryStorage()
    now = datetime.now()
    s_old = Session.create_new(title="Old", provider_config=ProviderConfig.default())
    s_old.updated_at = now - timedelta(days=2)
    storage.save_session(s_old)
    s_new = Session.create_new(title="New", provider_config=ProviderConfig.default())
    s_new.updated_at = now - timedelta(days=1)
    storage.save_session(s_new)

    mgr = SessionManager(config=test_config, storage_backend=storage)
    metas = mgr.list_sessions()
    assert isinstance(metas, list)
    assert len(metas) == 2
    # get last should load the newest (s_new)
    last = mgr.get_last_session()
    assert last is not None
    assert last.id == s_new.id


def test_export_and_no_export_support(test_config, tmp_path):
    storage = InMemoryStorage()
    s = Session.create_new(title="Export", provider_config=ProviderConfig.default())
    storage.save_session(s)
    mgr = SessionManager(config=test_config, storage_backend=storage)
    out = tmp_path / "export.json"
    assert mgr.export_session(s.id, out) is True
    assert mgr.export_session("not-found", out) is False


def test_session_exists_and_get_refs(test_config):
    storage = InMemoryStorage()
    s = Session.create_new(title="Refs", provider_config=ProviderConfig.default())
    storage.save_session(s)
    mgr = SessionManager(config=test_config, storage_backend=storage)
    assert mgr.session_exists(s.id) is True
    assert mgr.get_session_refs(s.id) is not None
    assert mgr.session_exists("nope") is False
