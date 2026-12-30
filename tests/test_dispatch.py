import gc
from types import SimpleNamespace
from typing import Any

import pytest


class DummyEvent:
    pass


def make_dispatch(ok: bool = True):
    from nonebot_plugin_alconna.params import _Dispatch

    dispatch = _Dispatch("list")

    async def fn(event: Any, bot: Any, state: Any, result: Any) -> bool:
        return ok

    dispatch.fn = fn
    return dispatch


@pytest.mark.asyncio()
async def test_dispatch_result_isolated_by_event():
    dispatch = make_dispatch()
    event_a, event_b, event_c = DummyEvent(), DummyEvent(), DummyEvent()
    result_a = SimpleNamespace(result="a")
    result_b = SimpleNamespace(result="b")
    dispatch.set(event_a, result_a)  # type: ignore
    dispatch.set(event_b, result_b)

    state_a, state_b = {}, {}
    assert await dispatch(state_a, event_a, None)  # type: ignore
    assert state_a["_alc_result"] is result_a
    assert await dispatch(state_b, event_b, None)  # type: ignore
    assert state_b["_alc_result"] is result_b
    assert not await dispatch({}, event_c, None)  # type: ignore
    assert not await dispatch({}, event_a, None)  # type: ignore


@pytest.mark.asyncio()
async def test_dispatch_keeps_result_for_same_event_when_fn_fails():
    dispatch = make_dispatch(ok=False)
    event = DummyEvent()
    result = SimpleNamespace(result="a")
    dispatch.set(event, result)  # type: ignore
    state = {}

    assert not await dispatch(state, event, None)  # type: ignore
    assert "_alc_result" not in state

    async def ok_fn(event: Any, bot: Any, state: Any, result: Any) -> bool:
        return True

    dispatch.fn = ok_fn
    assert await dispatch(state, event, None)  # type: ignore
    assert state["_alc_result"] is result


def test_dispatch_cleans_up_after_event_collected():
    dispatch = make_dispatch()
    event = DummyEvent()
    dispatch.set(event, SimpleNamespace(result="a"))  # type: ignore
    assert len(dispatch.results) == 1

    del event
    gc.collect()
    assert not dispatch.results
