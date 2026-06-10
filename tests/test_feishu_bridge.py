"""Tests for Feishu bridge models and data structures."""

from datetime import datetime

from alphaseek.bridges.feishu.models import (
    ChatState,
    FeishuBridgeConfig,
    FeishuBridgeStats,
    FeishuMessage,
)
from alphaseek.bridges.models import BridgeType, SerializedObjectRef


class TestFeishuMessage:
    """Test FeishuMessage model."""

    def test_creation(self):
        msg = FeishuMessage(
            message_id="om_xxx",
            chat_id="oc_xxx",
            sender_id="ou_xxx",
            sender_type="user",
            content="Hello world",
        )

        assert msg.message_id == "om_xxx"
        assert msg.chat_id == "oc_xxx"
        assert msg.sender_id == "ou_xxx"
        assert msg.sender_type == "user"
        assert msg.content == "Hello world"
        assert msg.msg_type == "text"
        assert msg.is_mention is False

    def test_datetime_parsing(self):
        msg = FeishuMessage(
            message_id="om_xxx",
            chat_id="oc_xxx",
            sender_id="ou_xxx",
            sender_type="user",
            content="Test",
            created_at="2026-02-04T10:00:00Z",
        )

        assert isinstance(msg.created_at, datetime)

    def test_mention_flag(self):
        msg = FeishuMessage(
            message_id="om_xxx",
            chat_id="oc_xxx",
            sender_id="ou_xxx",
            sender_type="user",
            content="@bot hello",
            is_mention=True,
        )

        assert msg.is_mention is True


class TestChatState:
    """Test ChatState model."""

    def test_creation(self):
        state = ChatState(chat_id="oc_xxx", session_id="test-session")

        assert state.chat_id == "oc_xxx"
        assert state.chat_type == "p2p"
        assert state.session_id == "test-session"
        assert state.status == "active"
        assert state.message_count == 0

    def test_to_dict(self):
        state = ChatState(chat_id="oc_xxx", chat_type="group")
        data = state.to_dict()

        assert data["chat_id"] == "oc_xxx"
        assert data["chat_type"] == "group"
        assert "first_seen" in data
        assert "last_updated" in data

    def test_from_dict(self):
        data = {
            "chat_id": "oc_xxx",
            "chat_type": "p2p",
            "session_id": "test-session",
            "first_seen": "2026-02-04T10:00:00+00:00",
            "last_updated": "2026-02-04T10:00:00+00:00",
            "last_message_id": None,
            "last_message_time": None,
            "status": "active",
            "message_count": 5,
        }

        state = ChatState.from_dict(data)

        assert state.chat_id == "oc_xxx"
        assert state.session_id == "test-session"
        assert isinstance(state.first_seen, datetime)
        assert state.message_count == 5

    def test_roundtrip(self):
        original = ChatState(
            chat_id="oc_test",
            chat_type="group",
            session_id="session-123",
            message_count=10,
        )

        data = original.to_dict()
        restored = ChatState.from_dict(data)

        assert restored.chat_id == original.chat_id
        assert restored.chat_type == original.chat_type
        assert restored.session_id == original.session_id
        assert restored.message_count == original.message_count

    def test_with_messages_ref(self):
        messages_ref = SerializedObjectRef(
            endpoint="grpc://127.0.0.1:9090",
            key="session-123/messages-456",
            version=1,
        )
        state = ChatState(
            chat_id="oc_xxx",
            session_id="test-session",
            messages_ref=messages_ref,
        )

        assert state.messages_ref is not None
        assert state.messages_ref.endpoint == "grpc://127.0.0.1:9090"

    def test_roundtrip_with_messages_ref(self):
        messages_ref = SerializedObjectRef(
            endpoint="grpc://test:9090",
            key="original/key",
            version=5,
        )
        original = ChatState(
            chat_id="oc_test",
            session_id="session-abc",
            messages_ref=messages_ref,
        )

        data = original.to_dict()
        restored = ChatState.from_dict(data)

        assert restored.messages_ref is not None
        assert restored.messages_ref.endpoint == messages_ref.endpoint
        assert restored.messages_ref.key == messages_ref.key
        assert restored.messages_ref.version == messages_ref.version


class TestFeishuBridgeConfig:
    """Test FeishuBridgeConfig model."""

    def test_creation(self):
        config = FeishuBridgeConfig(
            name="test-bridge",
            app_id="cli_xxx",
            app_secret="secret_xxx",
        )

        assert config.name == "test-bridge"
        assert config.app_id == "cli_xxx"
        assert config.app_secret == "secret_xxx"
        assert config.bot_name == "Alphaseek Bot"

    def test_default_values(self):
        config = FeishuBridgeConfig(
            name="test",
            app_id="cli_xxx",
            app_secret="secret",
        )

        assert config.auto_reply is True
        assert config.reply_in_thread is True
        assert config.idle_timeout_hours == 24
        assert config.verification_token is None
        assert config.encrypt_key is None

    def test_custom_values(self):
        config = FeishuBridgeConfig(
            name="custom-bot",
            app_id="cli_custom",
            app_secret="secret_custom",
            verification_token="verify_xxx",
            encrypt_key="encrypt_xxx",
            bot_name="Custom Bot",
            auto_reply=False,
        )

        assert config.bot_name == "Custom Bot"
        assert config.auto_reply is False
        assert config.verification_token == "verify_xxx"


class TestFeishuBridgeStats:
    """Test FeishuBridgeStats model."""

    def test_creation(self):
        stats = FeishuBridgeStats()

        assert stats.total_chats == 0
        assert stats.active_chats == 0
        assert stats.direct_messages == 0
        assert stats.group_messages == 0
        assert stats.mentions_received == 0
        assert stats.responses_posted == 0
        assert stats.errors == 0

    def test_to_dict(self):
        stats = FeishuBridgeStats(
            total_chats=10,
            active_chats=5,
            direct_messages=20,
            group_messages=30,
            responses_posted=40,
        )
        data = stats.to_dict()

        assert data["total_chats"] == 10
        assert data["active_chats"] == 5
        assert data["direct_messages"] == 20
        assert data["group_messages"] == 30
        assert data["responses_posted"] == 40


class TestBridgeTypeEnum:
    """Test that FEISHU is in BridgeType enum."""

    def test_feishu_type_exists(self):
        assert BridgeType.FEISHU.value == "feishu"

    def test_all_bridge_types(self):
        assert BridgeType.CLI.value == "cli"
        assert BridgeType.FEISHU.value == "feishu"
        assert BridgeType.GITHUB.value == "github"
        assert BridgeType.SLACK.value == "slack"
        assert BridgeType.WECHAT.value == "wechat"
