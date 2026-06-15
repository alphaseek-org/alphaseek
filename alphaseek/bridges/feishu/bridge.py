"""Feishu bridge for chat functionality.

This module provides the FeishuBridge which connects Alphaseek to Feishu
(Lark) for chat-based interactions using the official lark_oapi SDK
with WebSocket long connection.
"""

import asyncio
import json
import logging
import threading
from datetime import UTC, datetime
from pathlib import Path

try:
    import lark_oapi as lark
    from lark_oapi.api.im.v1 import (
        CreateMessageRequest,
        CreateMessageRequestBody,
        ReplyMessageRequest,
        ReplyMessageRequestBody,
    )
except ImportError:
    lark = None

from alphaseek.agent import AgentExecutor
from alphaseek.bridges.base import BaseBridge
from alphaseek.bridges.feishu.models import (
    ChatState,
    FeishuBridgeConfig,
    FeishuBridgeStats,
    FeishuMessage,
)
from alphaseek.bridges.state import BridgeState, StateStore
from alphaseek.config import Config
from alphaseek.session import SessionManager

logger = logging.getLogger("alphaseek.bridges.feishu")


class FeishuBridge(BaseBridge):
    """Bridge for Feishu chat integration using WebSocket long connection."""

    def __init__(
        self,
        config: FeishuBridgeConfig,
        alphaseek_config: Config,
        data_dir: Path,
        check_interval: int = 5,
    ):
        super().__init__(
            name=config.name,
            bridge_type="feishu",
            data_dir=data_dir / config.name,
            check_interval=check_interval,
        )

        if lark is None:
            raise ImportError(
                "lark_oapi is required for Feishu bridge. Install with: pip install lark_oapi"
            )

        self.config = config
        self.alphaseek_config = alphaseek_config

        self.alphaseek_config._bridge_configs = [
            {
                "bridge_type": "feishu",
                "app_id": config.app_id,
                "app_secret": config.app_secret,
                "bot_name": config.bot_name,
                "response_format_prompt": self.get_response_format_prompt(),
            }
        ]

        self.state_store = StateStore(data_dir / config.name)
        self.stats = FeishuBridgeStats()
        self.session_manager = SessionManager(alphaseek_config)

        self._pending_messages: list[FeishuMessage] = []
        self._processed_message_ids: set[str] = set()

        self._lark_client = (
            lark.Client.builder().app_id(config.app_id).app_secret(config.app_secret).build()
        )

        self._event_handler = (
            lark.EventDispatcherHandler.builder(
                config.verification_token or "", config.encrypt_key or ""
            )
            .register_p2_im_message_receive_v1(self._handle_message_event)
            .build()
        )

        self._ws_client = lark.ws.Client(
            config.app_id,
            config.app_secret,
            event_handler=self._event_handler,
            log_level=lark.LogLevel.INFO,
        )

        self.logger.info(f"Initialized Feishu bridge: {config.name}")

    def get_response_format_prompt(self) -> str | None:
        """Get Feishu Post format instructions.

        Returns:
            Feishu Post JSON formatting instructions
        """
        return """
**RESPONSE FORMAT:**
You are responding via Feishu chat. Return your response as a JSON object in Feishu Post format.
Your entire response must be valid JSON, nothing else.

Format:
```json
{
  "zh_cn": {
    "content": [
      [{"tag": "text", "text": "Normal text "}, {"tag": "text", "text": "bold text", "style": ["bold"]}],
      [{"tag": "text", "text": "New line with "}, {"tag": "a", "text": "link", "href": "https://example.com"}]
    ]
  }
}
```

Supported tags:
- {"tag": "text", "text": "content"} - plain text
- {"tag": "text", "text": "content", "style": ["bold"]} - bold text
- {"tag": "text", "text": "content", "style": ["italic"]} - italic text
- {"tag": "text", "text": "content", "style": ["bold", "italic"]} - bold italic
- {"tag": "a", "text": "link text", "href": "https://url"} - hyperlink

Rules:
- Each array in "content" is a new line/paragraph
- Return ONLY the JSON object, no other text
- Ensure valid JSON syntax"""

    def _handle_message_event(self, data) -> None:
        """Handle incoming message from Feishu WebSocket."""
        try:
            self.logger.debug(f"Raw event data: {data}")
            event = data.event
            message = event.message
            sender = event.sender

            message_id = message.message_id

            if message_id in self._processed_message_ids:
                self.logger.debug(f"Skipping duplicate message: {message_id}")
                return

            self._processed_message_ids.add(message_id)
            if len(self._processed_message_ids) > 1000:
                self._processed_message_ids = set(list(self._processed_message_ids)[-500:])

            chat_id = message.chat_id
            chat_type = message.chat_type
            msg_type = message.message_type
            content_raw = message.content

            self.logger.debug(f"Message details: id={message_id}, chat={chat_id}, type={chat_type}")

            try:
                content_data = json.loads(content_raw)
                content = content_data.get("text", content_raw)
            except (json.JSONDecodeError, TypeError):
                content = str(content_raw)

            self.logger.debug(f"Parsed content: {content}")

            mentions = message.mentions or []
            is_mention = any(getattr(m, "name", "") == self.config.bot_name for m in mentions)

            sender_id = sender.sender_id.open_id if sender.sender_id else "unknown"
            sender_type = sender.sender_type or "user"

            self.logger.debug(
                f"Sender: id={sender_id}, type={sender_type}, is_mention={is_mention}"
            )

            feishu_msg = FeishuMessage(
                message_id=message_id,
                chat_id=chat_id,
                sender_id=sender_id,
                sender_type=sender_type,
                content=content,
                msg_type=msg_type,
                created_at=datetime.now(UTC),
                is_mention=is_mention,
            )

            self.stats.total_messages_processed += 1
            if chat_type == "p2p":
                self.stats.direct_messages += 1
            else:
                self.stats.group_messages += 1
            if is_mention:
                self.stats.mentions_received += 1

            self.logger.info(f"Received message from {sender_id} in {chat_type} chat {chat_id}")

            self._pending_messages.append(feishu_msg)

        except Exception as e:
            self.logger.error(f"Error handling message event: {e}", exc_info=True)
            self.stats.errors += 1

    def _parse_response(self, content: str) -> tuple[str, str]:
        """Parse LLM response to determine message type and content JSON.

        Returns:
            Tuple of (msg_type, content_json)
        """
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        try:
            parsed = json.loads(content)
            if "zh_cn" in parsed and "content" in parsed.get("zh_cn", {}):
                return "post", json.dumps(parsed)
        except json.JSONDecodeError:
            pass

        return "text", json.dumps({"text": content})

    def send_message(self, chat_id: str, content: str) -> None:
        """Send a message to a Feishu chat."""
        msg_type, content_json = self._parse_response(content)

        request = (
            CreateMessageRequest.builder()
            .receive_id_type("chat_id")
            .request_body(
                CreateMessageRequestBody.builder()
                .receive_id(chat_id)
                .msg_type(msg_type)
                .content(content_json)
                .build()
            )
            .build()
        )

        response = self._lark_client.im.v1.message.create(request)

        if not response.success():
            raise Exception(f"Failed to send message: code={response.code}, msg={response.msg}")

        self.stats.responses_posted += 1
        self.logger.debug(f"Sent message to {chat_id}: {content[:50]}...")

    def reply_message(self, message_id: str, content: str) -> None:
        """Reply to a specific message."""
        msg_type, content_json = self._parse_response(content)

        request = (
            ReplyMessageRequest.builder()
            .message_id(message_id)
            .request_body(
                ReplyMessageRequestBody.builder().content(content_json).msg_type(msg_type).build()
            )
            .build()
        )

        response = self._lark_client.im.v1.message.reply(request)

        if not response.success():
            raise Exception(f"Failed to reply message: code={response.code}, msg={response.msg}")

        self.stats.responses_posted += 1
        self.logger.debug(f"Replied to message {message_id}: {content[:50]}...")

    def start(self) -> None:
        """Start bridge with WebSocket connection."""
        self._ws_thread = threading.Thread(target=self._ws_client.start, daemon=True)
        self._ws_thread.start()
        self.logger.info("WebSocket connection started")
        super().start()

    def stop(self) -> None:
        """Stop bridge and cleanup resources."""
        super().stop()
        self.logger.info("Feishu bridge stopped")

    def check(self) -> None:
        """Process pending messages."""
        self.logger.debug(f"Check cycle: {len(self._pending_messages)} pending messages")
        if not self._pending_messages:
            return

        state = self.load_state()

        messages_to_process = self._pending_messages.copy()
        self._pending_messages.clear()
        self.logger.info(f"Processing {len(messages_to_process)} message(s)")

        for message in messages_to_process:
            try:
                self._process_message(message, state)
            except Exception as e:
                self.logger.error(
                    f"Error processing message {message.message_id}: {e}",
                    exc_info=True,
                )
                self.stats.errors += 1

        self.save_state(state)

    def _process_message(self, message: FeishuMessage, state: BridgeState) -> None:
        """Process a single incoming message."""
        chat_id = message.chat_id

        if message.sender_type == "bot":
            self.logger.debug(f"Skipping bot message {message.message_id}")
            return

        chat_state_data = state.data.get(chat_id)
        if (
            chat_state_data
            and chat_state_data.get("chat_type") == "group"
            and not message.is_mention
            and self.config.auto_reply
        ):
            self.logger.debug(f"Skipping non-mention group message {message.message_id}")
            return

        if chat_id not in state.data:
            self.logger.info(f"New chat detected: {chat_id}")
            session = self.session_manager.create_session()
            session.title = f"Feishu Chat {chat_id[:8]}"

            chat_state = ChatState(
                chat_id=chat_id,
                session_id=session.id,
            )
            state.data[chat_id] = chat_state.to_dict()
            self.stats.total_chats += 1
            self.stats.active_chats += 1
            messages_ref = None
        else:
            assert chat_state_data is not None
            chat_state = ChatState.from_dict(chat_state_data)

            session_id = chat_state.session_id
            loaded_session = self.session_manager.load_session(session_id) if session_id else None
            if loaded_session:
                session = loaded_session
            else:
                self.logger.warning(f"Session {session_id} not found, creating new")
                session = self.session_manager.create_session()
                chat_state.session_id = session.id

            messages_ref = None
            if chat_state.messages_ref:
                messages_ref = chat_state.messages_ref.to_object_ref()
                self.logger.debug(f"Using persisted messages_ref: {messages_ref.key}")

        self.logger.info(f"Processing message from {message.sender_id}: {message.content[:50]}...")

        try:
            from alphaseek.bridges.models import SerializedObjectRef

            executor = AgentExecutor(
                self.alphaseek_config, session_id=session.id, messages_ref=messages_ref
            )

            response_parts = asyncio.run(self._collect_executor_response(executor, message.content))

            response = "".join(response_parts)

            if response:
                if self.config.reply_in_thread:
                    self.reply_message(message.message_id, response)
                else:
                    self.send_message(chat_id, response)

                self.logger.info(f"Sent response to {chat_id}: {response[:50]}...")

            chat_state.last_message_id = message.message_id
            chat_state.last_message_time = message.created_at
            chat_state.last_updated = datetime.now(UTC)
            chat_state.message_count += 1

            self.session_manager.save_session(session)

            try:
                storage = self.session_manager.storage
                get_ref_fn = getattr(storage, "get_messages_ref", None)
                if get_ref_fn:
                    fresh_messages_ref = get_ref_fn(session.id)
                    if fresh_messages_ref:
                        chat_state.messages_ref = SerializedObjectRef.from_object_ref(
                            fresh_messages_ref
                        )
                        self.logger.debug(f"Updated messages_ref: {fresh_messages_ref.key}")
            except Exception as e:
                self.logger.warning(f"Failed to get messages_ref: {e}")

            state.data[chat_id] = chat_state.to_dict()

        except Exception as e:
            self.logger.error(f"Error processing message: {e}", exc_info=True)
            self.stats.errors += 1
            raise

    async def _collect_executor_response(
        self,
        executor: AgentExecutor,
        content: str,
    ) -> list[str]:
        response_parts: list[str] = []
        async for _choice_index, content_chunk, _is_complete in executor.send_message(content):
            if content_chunk:
                response_parts.append(content_chunk)
        return response_parts

    def load_state(self) -> BridgeState:
        """Load bridge state from disk."""
        if self._state is None:
            self._state = self.state_store.load_state(self.name, self.bridge_type)
        return self._state
