"""Bridge system for connecting Alphaseek with external platforms."""

from alphaseek.bridges.base import BaseBridge
from alphaseek.bridges.cli import CliBridge
from alphaseek.bridges.feishu import FeishuBridge, FeishuBridgeConfig
from alphaseek.bridges.manager import BridgeManager
from alphaseek.bridges.models import (
    BridgeConfig,
    BridgeStats,
    BridgeStatus,
    BridgeType,
)
from alphaseek.bridges.state import BridgeState, StateStore

__all__ = [
    "BaseBridge",
    "BridgeConfig",
    "BridgeManager",
    "BridgeState",
    "BridgeStats",
    "BridgeStatus",
    "BridgeType",
    "CliBridge",
    "FeishuBridge",
    "FeishuBridgeConfig",
    "StateStore",
]
