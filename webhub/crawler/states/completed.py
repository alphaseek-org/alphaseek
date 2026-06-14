from __future__ import annotations

from webhub.crawler import STATUS_COMPLETED, LinkState


def _build_completed_result(url: str, content_hash: str | None) -> dict[str, str | None]:
    return {
        "url": url,
        "status": STATUS_COMPLETED,
        "message": None,
        "content_hash": content_hash,
    }


class CompletedLinkState(LinkState):
    @classmethod
    def from_state(
        cls,
        state: LinkState,
        content_hash: str | None = None,
    ) -> CompletedLinkState:
        return cls(
            redis_client=state.redis_client,
            url=state.url,
            query=state.query,
            handler=state.handler,
            content=state.content,
            result=state.result or _build_completed_result(state.url, content_hash),
        )

    def execute(self) -> LinkState:
        return self

    def is_completed(self) -> bool:
        return True


def build_completed_state(
    state: LinkState,
    *,
    content_hash: str | None = None,
) -> CompletedLinkState:
    return CompletedLinkState.from_state(state, content_hash)
