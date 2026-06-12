"""Reusable Flame sandbox for script execution."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES = {"python", "shell"}
DEFAULT_FLMEXEC_APPLICATION = "flmexec"


def _encode_script_request(
    *,
    code: str,
    language: str,
    runtime: str | None,
    input: str | None,
    input_encoding: str,
) -> bytes:
    input_bytes = None
    if input is not None:
        input_bytes = list(input.encode(input_encoding))

    payload: dict[str, Any] = {
        "language": language,
        "code": code,
        "input": input_bytes,
    }
    if runtime:
        payload["runtime"] = runtime

    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _decode_script_output(output: bytes | None, output_encoding: str) -> tuple[str, bytes]:
    if not output:
        return "", b""

    decoded = json.loads(output.decode("utf-8"))
    data = decoded.get("data", [])
    data_bytes = b"" if data is None else bytes(data)

    return data_bytes.decode(output_encoding, errors="replace"), data_bytes


class Sandbox:
    """Reusable Flame flmexec sandbox session."""

    def __init__(
        self,
        ssn_id: str | None = None,
        *,
        encoding: str = "utf-8",
        language: str = "python",
        runtime: str | None = None,
    ) -> None:
        language = language.lower().strip()
        if language not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Unsupported language: {language}. Supported: {sorted(SUPPORTED_LANGUAGES)}"
            )
        if not encoding:
            raise ValueError("encoding must not be empty.")

        self.ssn_id = ssn_id
        self.encoding = encoding
        self.language = language
        self.runtime = runtime
        self._session: Any | None = None

    @property
    def id(self) -> str | None:
        if self._session is None:
            return self.ssn_id
        return self._session.id

    def _ensure_session(self) -> Any:
        if self._session is None:
            from flamepy import SessionAttributes, open_session
            from flamepy.core import create_session

            logger.debug(
                f"[Sandbox] Ensuring Flame session for application={DEFAULT_FLMEXEC_APPLICATION}, "
                f"session_id={self.ssn_id}"
            )

            if self.ssn_id:
                # Use open_session with spec - idempotent: creates if missing, opens if exists
                spec = SessionAttributes(
                    id=self.ssn_id,
                    application=DEFAULT_FLMEXEC_APPLICATION,
                )
                self._session = open_session(self.ssn_id, spec=spec)
            else:
                # No session_id provided - let Flame generate a unique one
                self._session = create_session(DEFAULT_FLMEXEC_APPLICATION)

        return self._session

    async def run(self, code: str, input: str | None = None, timeout: int = 600) -> dict[str, Any]:
        if not code:
            return {"output": "", "status": 1, "message": "No script code specified."}
        if timeout <= 0:
            return {"output": "", "status": 1, "message": "timeout must be greater than 0."}

        try:
            session = self._ensure_session()
            request = _encode_script_request(
                code=code,
                language=self.language,
                runtime=self.runtime,
                input=input,
                input_encoding=self.encoding,
            )

            logger.debug(f"[Sandbox] Running {self.language} script in session: {session.id}")
            future = session.run(request)
            raw_output = await asyncio.to_thread(future.result, timeout=timeout)
            stdout, _ = _decode_script_output(raw_output, self.encoding)

            return {"output": stdout, "status": 0, "message": None}
        except Exception as e:
            return {"output": "", "status": 1, "message": str(e)}

    async def close(self) -> None:
        if self._session is None:
            return

        session = self._session
        self._session = None
        try:
            await asyncio.to_thread(session.close)
        except Exception as e:
            logger.warning(f"[Sandbox] Failed to close Flame session {session.id}: {e}")
