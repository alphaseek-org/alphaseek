"""Tests for bridge models and data structures."""

from datetime import datetime

from alphaseek.bridges.github.models import (
    GitHubBridgeConfig,
    GitHubBridgeStats,
    IssueMessage,
    IssueState,
    SerializedObjectRef,
)

from alphaseek.bridges.models import (
    BridgeStats,
    BridgeStatus,
    BridgeType,
)


class TestSerializedObjectRef:
    """Test SerializedObjectRef model for ObjectRef serialization."""

    def test_creation(self):
        """Test creating a SerializedObjectRef."""
        ref = SerializedObjectRef(
            endpoint="grpc://127.0.0.1:9090",
            key="session-id/object-id",
            version=0,
        )

        assert ref.endpoint == "grpc://127.0.0.1:9090"
        assert ref.key == "session-id/object-id"
        assert ref.version == 0

    def test_to_dict(self):
        """Test converting SerializedObjectRef to dictionary."""
        ref = SerializedObjectRef(
            endpoint="grpc://127.0.0.1:9090",
            key="session-id/object-id",
            version=1,
        )
        data = ref.to_dict()

        assert data["endpoint"] == "grpc://127.0.0.1:9090"
        assert data["key"] == "session-id/object-id"
        assert data["version"] == 1

    def test_from_dict(self):
        """Test creating SerializedObjectRef from dictionary."""
        data = {
            "endpoint": "grpc://192.168.1.1:9090",
            "key": "abc-123/def-456",
            "version": 2,
        }

        ref = SerializedObjectRef.from_dict(data)

        assert ref.endpoint == "grpc://192.168.1.1:9090"
        assert ref.key == "abc-123/def-456"
        assert ref.version == 2

    def test_from_dict_default_version(self):
        """Test that version defaults to 0 when not specified."""
        data = {
            "endpoint": "grpc://localhost:9090",
            "key": "session/object",
        }

        ref = SerializedObjectRef.from_dict(data)

        assert ref.version == 0

    def test_roundtrip(self):
        """Test that to_dict and from_dict are inverse operations."""
        original = SerializedObjectRef(
            endpoint="grpc://test:9090",
            key="test-session/test-object",
            version=5,
        )

        data = original.to_dict()
        restored = SerializedObjectRef.from_dict(data)

        assert restored.endpoint == original.endpoint
        assert restored.key == original.key
        assert restored.version == original.version


class TestIssueMessage:
    """Test IssueMessage model."""

    def test_creation(self):
        """Test creating an IssueMessage."""
        msg = IssueMessage(author="testuser", content="Test content", created_at=datetime.utcnow())

        assert msg.author == "testuser"
        assert msg.content == "Test content"
        assert isinstance(msg.created_at, datetime)

    def test_datetime_parsing(self):
        """Test IssueMessage parses ISO datetime strings."""
        msg = IssueMessage(author="testuser", content="Test", created_at="2026-02-04T10:00:00Z")

        assert isinstance(msg.created_at, datetime)


class TestIssueState:
    """Test IssueState model."""

    def test_creation(self):
        """Test creating an IssueState."""
        state = IssueState(issue_id=123, issue_number=456, session_id="test-session")

        assert state.issue_id == 123
        assert state.issue_number == 456
        assert state.session_id == "test-session"
        assert state.status == "monitoring"
        assert state.messages_ref is None

    def test_creation_with_messages_ref(self):
        """Test creating an IssueState with messages_ref."""
        messages_ref = SerializedObjectRef(
            endpoint="grpc://127.0.0.1:9090",
            key="session-123/messages-456",
            version=1,
        )
        state = IssueState(
            issue_id=123,
            issue_number=456,
            session_id="test-session",
            messages_ref=messages_ref,
        )

        assert state.messages_ref is not None
        assert state.messages_ref.endpoint == "grpc://127.0.0.1:9090"
        assert state.messages_ref.key == "session-123/messages-456"

    def test_to_dict(self):
        """Test converting IssueState to dictionary."""
        state = IssueState(issue_id=123, issue_number=456)
        data = state.to_dict()

        assert data["issue_id"] == 123
        assert data["issue_number"] == 456
        assert "first_seen" in data
        assert "last_updated" in data
        assert data["messages_ref"] is None

    def test_to_dict_with_messages_ref(self):
        """Test converting IssueState with messages_ref to dictionary."""
        messages_ref = SerializedObjectRef(
            endpoint="grpc://localhost:9090",
            key="test/ref",
            version=0,
        )
        state = IssueState(issue_id=1, issue_number=2, messages_ref=messages_ref)
        data = state.to_dict()

        assert data["messages_ref"] is not None
        assert data["messages_ref"]["endpoint"] == "grpc://localhost:9090"
        assert data["messages_ref"]["key"] == "test/ref"

    def test_from_dict(self):
        """Test creating IssueState from dictionary."""
        data = {
            "issue_id": 123,
            "issue_number": 456,
            "session_id": "test-session",
            "first_seen": "2026-02-04T10:00:00",
            "last_updated": "2026-02-04T10:00:00",
            "last_comment_time": None,
            "last_comment_author": None,
            "status": "monitoring",
            "stale_notification_sent": False,
            "pr_id": None,
            "pr_number": None,
            "report_url": None,
            "messages_ref": None,
        }

        state = IssueState.from_dict(data)

        assert state.issue_id == 123
        assert state.issue_number == 456
        assert state.session_id == "test-session"
        assert isinstance(state.first_seen, datetime)
        assert state.messages_ref is None

    def test_from_dict_with_messages_ref(self):
        """Test creating IssueState with messages_ref from dictionary."""
        data = {
            "issue_id": 789,
            "issue_number": 101,
            "session_id": "session-abc",
            "first_seen": "2026-02-04T10:00:00",
            "last_updated": "2026-02-04T12:00:00",
            "last_comment_time": None,
            "last_comment_author": None,
            "status": "monitoring",
            "stale_notification_sent": False,
            "pr_id": None,
            "pr_number": None,
            "report_url": None,
            "messages_ref": {
                "endpoint": "grpc://cache.example.com:9090",
                "key": "session-abc/messages-xyz",
                "version": 3,
            },
        }

        state = IssueState.from_dict(data)

        assert state.issue_id == 789
        assert state.messages_ref is not None
        assert state.messages_ref.endpoint == "grpc://cache.example.com:9090"
        assert state.messages_ref.key == "session-abc/messages-xyz"
        assert state.messages_ref.version == 3

    def test_roundtrip_with_messages_ref(self):
        """Test that to_dict and from_dict preserve messages_ref."""
        messages_ref = SerializedObjectRef(
            endpoint="grpc://test:9090",
            key="original/key",
            version=5,
        )
        original = IssueState(
            issue_id=999,
            issue_number=888,
            session_id="original-session",
            messages_ref=messages_ref,
        )

        data = original.to_dict()
        restored = IssueState.from_dict(data)

        assert restored.issue_id == original.issue_id
        assert restored.session_id == original.session_id
        assert restored.messages_ref is not None
        assert restored.messages_ref.endpoint == messages_ref.endpoint
        assert restored.messages_ref.key == messages_ref.key
        assert restored.messages_ref.version == messages_ref.version


class TestBridgeStats:
    """Test BridgeStats model."""

    def test_creation(self):
        """Test creating BridgeStats."""
        stats = BridgeStats()

        assert stats.total_messages_processed == 0
        assert stats.active_conversations == 0
        assert stats.responses_posted == 0
        assert stats.errors == 0

    def test_to_dict(self):
        """Test converting BridgeStats to dictionary."""
        stats = BridgeStats(total_messages_processed=5, responses_posted=10)
        data = stats.to_dict()

        assert data["total_messages_processed"] == 5
        assert data["responses_posted"] == 10


class TestGitHubBridgeStats:
    """Test GitHubBridgeStats model (extends BridgeStats)."""

    def test_creation(self):
        """Test creating GitHubBridgeStats."""
        stats = GitHubBridgeStats()

        assert stats.total_issues_processed == 0
        assert stats.active_issues == 0
        assert stats.prs_created == 0
        assert stats.responses_posted == 0
        assert stats.errors == 0

    def test_to_dict(self):
        """Test converting GitHubBridgeStats to dictionary."""
        stats = GitHubBridgeStats(total_issues_processed=5, responses_posted=10)
        data = stats.to_dict()

        assert data["total_issues_processed"] == 5
        assert data["responses_posted"] == 10


class TestGitHubBridgeConfig:
    """Test GitHubBridgeConfig model."""

    def test_creation(self):
        """Test creating GitHubBridgeConfig."""
        config = GitHubBridgeConfig(
            name="test-bridge",
            github_repo="owner/repo",
            github_token="ghp_test",
            github_username="test-bot",
        )

        assert config.name == "test-bridge"
        assert config.owner == "owner"
        assert config.repo == "repo"
        assert config.github_token == "ghp_test"
        assert config.github_username == "test-bot"
        assert config.repo_url == "https://github.com/owner/repo"

    def test_owner_property(self):
        """Test owner extraction from github_repo."""
        config = GitHubBridgeConfig(
            name="test",
            github_repo="myorg/myrepo",
            github_token="test",
            github_username="bot",
        )

        assert config.owner == "myorg"

    def test_repo_property(self):
        """Test repo extraction from github_repo."""
        config = GitHubBridgeConfig(
            name="test",
            github_repo="myorg/myrepo",
            github_token="test",
            github_username="bot",
        )

        assert config.repo == "myrepo"

    def test_default_values(self):
        """Test default configuration values."""
        config = GitHubBridgeConfig(
            name="test",
            github_repo="owner/repo",
            github_token="test",
            github_username="bot",
        )

        assert config.stale_threshold_hours == 24


class TestBridgeEnums:
    """Test bridge enums."""

    def test_bridge_type_enum(self):
        """Test BridgeType enum values."""
        assert BridgeType.GITHUB.value == "github"
        assert BridgeType.SLACK.value == "slack"
        assert BridgeType.WECHAT.value == "wechat"

    def test_bridge_status_enum(self):
        """Test BridgeStatus enum values."""
        assert BridgeStatus.STOPPED.value == "stopped"
        assert BridgeStatus.RUNNING.value == "running"
        assert BridgeStatus.PAUSED.value == "paused"
        assert BridgeStatus.ERROR.value == "error"
