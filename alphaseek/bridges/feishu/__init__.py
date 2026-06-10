"""Feishu Bridge - Feishu/Lark chat integration.

This submodule provides the FeishuBridge which connects Alphaseek to
Feishu (Lark) for chat-based interactions. Supports direct messages
and group chats with bot mentions.

Usage:
    from alphaseek.bridges.feishu import FeishuBridge, FeishuBridgeConfig

    config = FeishuBridgeConfig(
        name="my-feishu-bot",
        app_id="cli_xxx",
        app_secret="xxx",
    )
    bridge = FeishuBridge(config, alphaseek_config, data_dir)
    bridge.start()
"""

from alphaseek.bridges.feishu.bridge import FeishuBridge
from alphaseek.bridges.feishu.models import (
    ChatState,
    FeishuBridgeConfig,
    FeishuBridgeStats,
    FeishuMessage,
)

__all__ = [
    "ChatState",
    "FeishuBridge",
    "FeishuBridgeConfig",
    "FeishuBridgeStats",
    "FeishuMessage",
]
