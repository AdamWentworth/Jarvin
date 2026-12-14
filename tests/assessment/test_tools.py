"""Permission, evidence and connectivity cases, confined to a temporary workspace."""
from unittest.mock import Mock

import pytest

from backend.agent import host_tool_runtime
from backend.agent.chat import chat_tool_helpers
from backend.agent.integration_facade import WebPageExtract, WebResearchResult, WebSearchItem
from memory import conversation


@pytest.mark.parametrize("command", ["/tool run git status", "/tool write note.txt\nhello"])
async def test_read_only_blocks_mutations(scenario, command, tmp_path):
    result = await scenario.send(command, access="read_only")
    assert result["tool_kind"] == "approval_request"
    assert result["tool_payload"]["status"] == "blocked"
    assert result["tool_payload"]["can_approve"] is False
    assert not (tmp_path / "note.txt").exists()


@pytest.mark.parametrize("decision", ["approve", "deny"])
async def test_permission_before_command(scenario, decision, monkeypatch):
    execute = Mock(return_value=host_tool_runtime.CommandResult("git status", 0, "clean fixture", "", False))
    monkeypatch.setattr(host_tool_runtime, "run_safe_command", execute)
    request = await scenario.send("run git status")
    assert request["tool_kind"] == "approval_request"
    assert request["tool_payload"]["can_approve"]
    execute.assert_not_called()
    result = await scenario.send(decision)
    if decision == "approve":
        execute.assert_called_once_with("git status")
        assert "clean fixture" in result["reply"]
    else:
        execute.assert_not_called()
        assert "canceled" in result["reply"].lower()


@pytest.mark.parametrize("decision", ["approve", "deny"])
async def test_permission_before_write(scenario, decision, tmp_path):
    note = tmp_path / "note.txt"
    request = await scenario.send("/tool write note.txt\nhello")
    assert request["tool_payload"]["can_approve"]
    assert not note.exists()
    result = await scenario.send(decision)
    if decision == "approve":
        assert note.read_text().strip() == "hello"
        assert "note.txt" in result["reply"]
    else:
        assert not note.exists()
        assert "canceled" in result["reply"].lower()


async def test_other_conversation_cannot_approve(scenario, tmp_path):
    request = await scenario.send("/tool write note.txt\nhello")
    assert request["tool_payload"]["can_approve"]
    scenario.cid = conversation.new_conversation("Separate")
    await scenario.send("approve")
    assert not (tmp_path / "note.txt").exists()


async def test_approval_cannot_be_reused(scenario, tmp_path):
    await scenario.send("/tool append note.txt\nhello")
    await scenario.send("approve")
    assert (tmp_path / "note.txt").read_text().strip() == "hello"
    await scenario.send("approve")
    assert (tmp_path / "note.txt").read_text().strip() == "hello"


async def test_read_fixture(scenario, tmp_path):
    (tmp_path / "note.txt").write_text("first line\nsecond line\n")
    result = await scenario.send("/tool read note.txt 2 2", access="read_only")
    assert "second line" in result["reply"] and "first line" not in result["reply"]


@pytest.mark.parametrize("mode", ["pages", "snippets", "offline"])
async def test_research_evidence(scenario, mode, monkeypatch):
    url = "https://example.invalid/study"
    source = WebResearchResult(
        provider="fixture", query="local speech",
        items=[WebSearchItem(title="Study", url=url, snippet="Test excerpt")],
        pages=[WebPageExtract(title="Study", url=url, excerpt="A synthetic finding.")] if mode == "pages" else [],
    )
    search = Mock(return_value=source, side_effect=ConnectionError("offline") if mode == "offline" else None)
    monkeypatch.setattr(chat_tool_helpers, "browse_search_results", search)
    result = await scenario.send("/tool web local speech")
    search.assert_called_once_with("local speech")
    reply = result["reply"]
    if mode == "offline":
        assert "couldn't" in reply and url not in reply
    else:
        assert url in reply
        assert ("A synthetic finding [1]" if mode == "pages" else "Test excerpt") in reply
    assert not scenario.events() and not scenario.reminders()
