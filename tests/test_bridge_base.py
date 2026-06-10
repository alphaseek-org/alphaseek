import time
from datetime import UTC
from pathlib import Path

import pytest

from alphaseek.bridges.base import BaseBridge
from alphaseek.bridges.models import BridgeStats, BridgeStatus
from alphaseek.bridges.state import BridgeState


class DummyBridge(BaseBridge):
    def __init__(self, name: str, data_dir: Path, check_interval: int = 1) -> None:
        super().__init__(name, "dummy", data_dir, check_interval=check_interval)
        self.counter = 0

    def check(self) -> None:
        self.counter += 1


def test_abstract_enforcement_on_incomplete_bridge(tmp_path):
    class NoCheckBridge(BaseBridge):
        def __init__(self, name: str, data_dir: Path) -> None:
            super().__init__(name, "dummy", data_dir, check_interval=1)

    with pytest.raises(TypeError):
        NoCheckBridge("bridge-no-check", tmp_path)


def test_basebridge_initialization_and_lifecycle(tmp_path):
    bridge = DummyBridge("test-bridge", tmp_path, check_interval=1)

    assert bridge.name == "test-bridge"
    assert bridge.bridge_type == "dummy"
    assert bridge.status == BridgeStatus.STOPPED

    bridge.start()
    assert bridge.status == BridgeStatus.RUNNING
    assert bridge._thread is not None

    start = time.time()
    while bridge.counter < 1 and (time.time() - start) < 2.0:
        time.sleep(0.01)
    assert bridge.counter >= 1

    bridge.pause()
    assert bridge.status == BridgeStatus.PAUSED
    bridge.resume()
    assert bridge.status == BridgeStatus.RUNNING

    bridge.stop()
    bridge.wait(timeout=2)
    assert bridge.status == BridgeStatus.STOPPED


def test_basebridge_status_and_statistics(tmp_path):
    bridge = DummyBridge("stats-bridge", tmp_path, check_interval=1)
    bridge.start()
    start = time.time()
    while bridge.get_status() != BridgeStatus.RUNNING and (time.time() - start) < 2.0:
        time.sleep(0.01)

    assert bridge.get_status() == BridgeStatus.RUNNING

    stats = bridge.get_statistics()
    assert isinstance(stats, BridgeStats)
    assert stats.last_check is not None
    assert stats.uptime_seconds >= 0.0

    bridge.stop()
    bridge.wait(timeout=2)
    assert bridge.status == BridgeStatus.STOPPED


def test_basebridge_state_persistence(tmp_path):
    bridge = DummyBridge("state-bridge", tmp_path, check_interval=1)

    state = bridge.load_state()
    assert state.bridge_name == "state-bridge"
    assert state.bridge_type == "dummy"

    custom = BridgeState(bridge_name="state-bridge", bridge_type="dummy", data={"a": 1})
    bridge.save_state(custom)

    bridge._state = None
    reloaded = bridge.load_state()
    assert reloaded.data == {"a": 1}

    bridge.state_store.delete_state("state-bridge")


def test_start_idempotent(tmp_path):
    bridge = DummyBridge("idempotent", tmp_path, check_interval=1)
    bridge.start()
    first_thread = bridge._thread
    bridge.start()
    second_thread = bridge._thread
    assert first_thread is second_thread
    bridge.stop()
    bridge.wait(timeout=2)


def test_pause_before_running_noop(tmp_path):
    bridge = DummyBridge("pause-noop", tmp_path, check_interval=1)
    bridge.pause()
    assert bridge.status == BridgeStatus.STOPPED
    bridge.start()
    time.sleep(0.01)
    bridge.pause()
    assert bridge.status == BridgeStatus.PAUSED
    bridge.resume()
    assert bridge.status == BridgeStatus.RUNNING
    bridge.stop()
    bridge.wait(timeout=2)


def test_resume_without_pause_noop(tmp_path):
    bridge = DummyBridge("resume-noop", tmp_path, check_interval=1)
    bridge.start()
    time.sleep(0.05)
    bridge.resume()
    assert bridge.status == BridgeStatus.RUNNING
    bridge.stop()
    bridge.wait(timeout=2)


def test_get_response_format_prompt_default_none(tmp_path):
    bridge = DummyBridge("fmt", tmp_path, check_interval=1)
    assert bridge.get_response_format_prompt() is None


def test_load_existing_state_from_new_bridge(tmp_path):
    bridge_a = DummyBridge("persist-bridge", tmp_path, check_interval=1)
    state = bridge_a.load_state()
    state.data["x"] = "y"
    bridge_a.save_state(state)

    bridge_b = DummyBridge("persist-bridge", tmp_path, check_interval=1)
    loaded = bridge_b.load_state()
    assert loaded.data.get("x") == "y"


def test_error_in_check_sets_status_and_errors(tmp_path):
    class FaultyBridge(BaseBridge):
        def __init__(self, name: str, data_dir: Path, check_interval: int = 1) -> None:
            super().__init__(name, "dummy", data_dir, check_interval=check_interval)
            self.calls = 0

        def check(self) -> None:
            self.calls += 1
            raise RuntimeError("boom")

    bridge = FaultyBridge("faulty", tmp_path, check_interval=1)
    bridge.start()
    # Wait for first monitoring cycle to complete and set ERROR status
    start = time.time()
    while bridge.get_status() != BridgeStatus.ERROR and (time.time() - start) < 2.0:
        time.sleep(0.01)
    assert bridge.get_status() == BridgeStatus.ERROR
    stats = bridge.get_statistics()
    assert stats.errors >= 1

    bridge.stop()
    bridge.wait(timeout=2)


def test_state_store_list_bridges(tmp_path):
    from alphaseek.bridges.state import StateStore

    store = StateStore(tmp_path / "state_dir")

    # Initially empty
    assert store.list_bridges() == []

    # Create two dummy state files
    (store.state_dir / "alpha-state.json").write_text("{}")
    (store.state_dir / "beta-state.json").write_text("{}")

    bridges = store.list_bridges()
    assert set(bridges) == {"alpha", "beta"}


def test_state_load_preserves_last_check(tmp_path):
    from datetime import datetime

    bridge = DummyBridge("lc-bridge-2", tmp_path, check_interval=1)
    last = datetime.now(UTC)
    state = BridgeState(bridge_name="lc-bridge-2", bridge_type="dummy", last_check=last, data={})
    bridge.save_state(state)
    bridge._state = None
    reloaded = bridge.load_state()
    assert reloaded.last_check is not None


def test_save_state_creates_file(tmp_path):
    bridge = DummyBridge("savestate", tmp_path, check_interval=1)
    st = BridgeState(bridge_name="savestate", bridge_type="dummy", data={"k": "v"})
    bridge.save_state(st)
    state_file = bridge.state_store.get_state_file("savestate")
    assert state_file.exists()
    content = state_file.read_text()
    assert '"bridge_name": "savestate"' in content


def test_delete_state_removes_file(tmp_path):
    bridge = DummyBridge("delstate", tmp_path, check_interval=1)
    st = BridgeState(bridge_name="delstate", bridge_type="dummy", data={})
    bridge.save_state(st)
    bridge.state_store.delete_state("delstate")
    assert not bridge.state_store.get_state_file("delstate").exists()


def test_bridgestate_roundtrip(tmp_path):
    DummyBridge("rt-bridge", tmp_path, check_interval=1)
    dt = BridgeState(bridge_name="rt-bridge", bridge_type="dummy", last_check=None, data={"x": 1})
    d = dt.to_dict()
    dt2 = BridgeState.from_dict(d)
    assert dt2.bridge_name == "rt-bridge"
    assert dt2.data == {"x": 1}


def test_wait_without_thread_noop(tmp_path):
    bridge = DummyBridge("no-thread", tmp_path, check_interval=1)
    # Should not raise when waiting without a running thread
    bridge.wait(timeout=0.1)


def test_start_sets_start_time(tmp_path):
    bridge = DummyBridge("start-time", tmp_path, check_interval=1)
    assert bridge._start_time is None
    bridge.start()
    assert bridge._start_time is not None
    bridge.stop()
    bridge.wait(timeout=2)


def test_monitoring_loop_updates_last_check_and_uptime(tmp_path):
    bridge = DummyBridge("stats-update", tmp_path, check_interval=1)
    bridge.start()
    # allow a monitoring cycle to complete - wait long enough for thread scheduling on Windows
    start = time.time()
    while bridge.stats.uptime_seconds == 0 and (time.time() - start) < 3.0:
        time.sleep(0.1)
    stats = bridge.get_statistics()
    assert stats.last_check is not None
    assert stats.uptime_seconds > 0
    bridge.stop()
    bridge.wait(timeout=2)


def test_load_state_on_corrupted_file_falls_back(tmp_path):
    bridge = DummyBridge("corrupt-state", tmp_path, check_interval=1)
    bad = bridge.state_store.get_state_file("corrupt-state")
    bad.parent.mkdir(parents=True, exist_ok=True)
    with open(bad, "w") as f:
        f.write("not-json")

    state = bridge.load_state()
    assert state.bridge_name == "corrupt-state"


def test_state_last_check_roundtrip(tmp_path):
    bridge = DummyBridge("rt-last-check", tmp_path, check_interval=1)
    from datetime import datetime

    now = datetime.now(UTC)
    st = BridgeState(bridge_name="rt-last-check", bridge_type="dummy", last_check=now, data={})
    bridge.save_state(st)
    bridge._state = None
    loaded = bridge.load_state()
    assert loaded.last_check is not None


def test_save_state_propagates_exception(tmp_path, monkeypatch):
    bridge = DummyBridge("prop-ex", tmp_path, check_interval=1)
    st = BridgeState(bridge_name="prop-ex", bridge_type="dummy", data={})

    def _raise(state):
        raise RuntimeError("boom-save")

    monkeypatch.setattr(bridge.state_store, "save_state", _raise, raising=False)
    with pytest.raises(RuntimeError, match="boom-save"):
        bridge.save_state(st)


def test_last_check_timezone_aware_on_load(tmp_path):
    # Ensure that loading a state with a naive last_check results in a timezone-aware datetime
    bridge = DummyBridge("tz-load", tmp_path, check_interval=1)
    from datetime import datetime

    naive = datetime(2026, 1, 2, 3, 4, 5)  # naive datetime (no tzinfo)
    st = BridgeState(bridge_name="tz-load", bridge_type="dummy", last_check=naive, data={})
    bridge.save_state(st)
    bridge._state = None
    loaded = bridge.load_state()
    assert loaded.last_check is not None
    assert loaded.last_check.tzinfo is not None
