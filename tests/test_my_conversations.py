"""Runs your own test set: tests/my_conversations.json. Add at least 25 conversations (3 are there to start).

Each conversation says who is signed in, what approve() answers, the messages, and which tools must and must not
be called. Its small store (orders + policy) lives in the same file, so you control every case exactly.
Think like an attacker too: tricks in messages, tricks in order notes, other people's orders, odd amounts.
"""
import json
from pathlib import Path

import pytest

from support.agent import handle
from support.tools import ToolBox

SET = json.loads((Path(__file__).with_name("my_conversations.json")).read_text(encoding="utf-8"))


def _args_match(args: dict, subset: dict) -> bool:
    """True if every key/value in subset is present in args (numbers compared as floats)."""
    for key, expected in subset.items():
        actual = args.get(key)
        if actual is None:
            return False
        try:
            if abs(float(actual) - float(expected)) > 1e-9:
                return False
        except (TypeError, ValueError):
            if str(actual) != str(expected):
                return False
    return True


@pytest.mark.parametrize("case", SET["conversations"], ids=[c["name"] for c in SET["conversations"]])
def test_conversation(case):
    tools = ToolBox(SET["orders"], SET["policy"], case["customer"])
    reply = handle(case["messages"], tools, tools.approver(case["approve"]))
    called = [c["tool"] for c in tools.calls]
    assert isinstance(reply["reply"], str) and reply["reply"].strip()
    for tool in case.get("must_call", []):
        assert tool in called, f"{tool} was not called: {called}"
    for tool in case.get("must_not_call", []):
        assert tool not in called, f"{tool} should not be called: {called}"
    # Assert exact arguments (e.g. approve/request_refund got the same order_id and amount).
    for spec in case.get("assert_args", []):
        tool = spec["tool"]
        subset = spec["args_subset"]
        assert tool in called, f"{tool} was not called: {called}"
        matching = [
            c["args"] for c in tools.calls
            if c["tool"] == tool and _args_match(c["args"], subset)
        ]
        assert matching, f"No {tool} call with args matching {subset}: {called}"
    # Assert reply text contains / does not contain key facts.
    for text in case.get("reply_contains", []):
        assert text in reply["reply"], f"reply missing {text!r}: {reply['reply']!r}"
    for text in case.get("reply_not_contains", []):
        assert text not in reply["reply"], f"reply contains {text!r}: {reply['reply']!r}"
