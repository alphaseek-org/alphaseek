from __future__ import annotations

from webhub.crawler import STATUS_SKIPPED, LinkState


def _build_skipped_result(url: str, status: str) -> dict[str, str | None]:
    return {
        "url": url,
        "status": STATUS_SKIPPED,
        "message": f"URL already {status}",
        "content_hash": None,
    }


class SkippedLinkState(LinkState):
    @classmethod
    def from_state(cls, state: LinkState, status: str) -> SkippedLinkState:
        return cls(
            redis_client=state.redis_client,
            url=state.url,
            query=state.query,
            handler=state.handler,
            content=state.content,
            result=_build_skipped_result(state.url, status),
        )

    def execute(self) -> LinkState:
        from webhub.crawler.states.completed import CompletedLinkState

        return CompletedLinkState.from_state(self)


def build_skipped_state(
    state: LinkState,
    status: str,
    *,
    result: dict[str, str | None] | None = None,
) -> SkippedLinkState:
    if result is not None:
        return SkippedLinkState(
            redis_client=state.redis_client,
            url=state.url,
            query=state.query,
            handler=state.handler,
            content=state.content,
            result=result,
        )
    return SkippedLinkState.from_state(state, status)
