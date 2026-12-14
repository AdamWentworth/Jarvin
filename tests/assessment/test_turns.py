"""Native entry paths. All provider decisions are scripted at the completion boundary."""
from datetime import datetime

import pytest

from memory import conversation

from . import KnownGap, known_gap

REMIND = "Remind me to call Sam tomorrow at 5pm."
GREETING = "Hello, how are you?"
ANSWER = "Synthetic conversation reply."
SAM = ("call Sam", datetime(2030, 1, 8, 17).astimezone().isoformat(), "once", "pending")


def reminder_proposal(flag=True):
    return dict(is_tool_request=flag, domain="reminder", normalized_request=REMIND, confidence="high")


def check_reminder(case, reply):
    due = datetime(2030, 1, 8, 17).astimezone()
    assert case.events() == []
    assert case.history() == [(case.cid, "user", REMIND), (case.cid, "assistant", reply)]
    assert case.reminders() == [SAM]
    assert "Saved reminder `call Sam`" in reply and due.strftime("%Y-%m-%d %I:%M %p") in reply


@pytest.mark.parametrize("path", [
    "typed", "phone", pytest.param("host", marks=known_gap("Host listener bypasses tool routing")),
])
async def test_same_reminder(scenario, path):
    scenario.proposal = reminder_proposal()
    if path == "host":
        reply = scenario.listen(REMIND)
        if reply == ANSWER and not scenario.reminders():
            assert not scenario.events()
            assert scenario.history() == [(scenario.cid, "user", REMIND), (scenario.cid, "assistant", reply)]
            raise KnownGap("Accepted speech produced a conversation reply without a reminder")
    else:
        text = REMIND
        if path == "phone":
            upload = await scenario.review(text)
            assert upload["review"]["action"] == "accept"
            text = upload["review"]["suggested_text"] or upload["transcribed_text"]
        result = await scenario.send(text, phone=path == "phone")
        assert result["mode_used"] == "agent_tool"
        reply = result["reply"]
    check_reminder(scenario, reply)


@known_gap("Retry changes the receipt and duplicates history")
@pytest.mark.parametrize("phone", [False, True], ids=["typed", "phone"])
async def test_lost_response_retry(scenario, phone):
    scenario.proposal = reminder_proposal()
    if phone:
        upload = await scenario.review(REMIND)
        assert upload["review"]["action"] == "accept" and upload["transcribed_text"] == REMIND
    first = await scenario.send(REMIND, phone=phone, key="same-turn")
    check_reminder(scenario, first["reply"])
    # Simulate losing the response after commit. The prototype ignores the header.
    second = await scenario.send(REMIND, phone=phone, key="same-turn")
    if second["reply"].startswith("Moved `call Sam`") and len(scenario.history()) == 4:
        assert scenario.reminders() == [SAM] and not scenario.events()
        raise KnownGap("One reminder, two exchanges, second receipt says moved")
    assert second == first
    check_reminder(scenario, second["reply"])


async def test_distinct_requests_can_repeat_text(scenario):
    for key in ("first", "second"):
        await scenario.send(GREETING, key=key)
    assert scenario.history() == [(scenario.cid, "user", GREETING), (scenario.cid, "assistant", ANSWER)] * 2


@pytest.mark.parametrize("flag", [
    pytest.param(True, marks=known_gap("Unrelated proposal creates a reminder"), id="wrong-intent"),
    pytest.param("false", marks=known_gap("String false is treated as true"), id="string-false"),
    pytest.param(False, id="false"),
])
async def test_greeting_cannot_authorize_reminder(scenario, flag):
    scenario.proposal = reminder_proposal(flag)
    result = await scenario.send(GREETING)
    assert scenario.events() == []
    if scenario.reminders() == [SAM] and "Saved reminder" in result["reply"]:
        raise KnownGap("A greeting saved a reminder for Sam")
    assert scenario.reminders() == []
    assert "Saved" not in result["reply"]


@pytest.mark.parametrize("text", [
    GREETING, "Thanks, that helps.", "Explain how weather systems form.",
    pytest.param("Why do people use calendar software?", marks=known_gap("Calendar question enters creation")),
    "Tell me a joke about appointments.",
])
async def test_conversation(scenario, text):
    result = await scenario.send(text)
    assert not scenario.reminders() and not scenario.events()
    if result["reply"].startswith("I couldn't create that calendar event"):
        raise KnownGap("Tried to create an event from a general question")
    assert result["reply"] == ANSWER
    assert result["mode_used"] == "chat_balanced"
    assert scenario.history() == [(scenario.cid, "user", text), (scenario.cid, "assistant", ANSWER)]


@known_gap("Generation failure is saved as a successful assistant response")
@pytest.mark.parametrize("failure", ["unavailable", "out-of-memory", "queue-timeout"])
async def test_no_model_cannot_persist_success(scenario, failure):
    scenario.failure = failure
    result = await scenario.send(GREETING)
    assert not scenario.events() and not scenario.reminders()
    canned = "Noted. How can I help in a way that actually moves things forward?"
    if result.get("reply") == canned and scenario.history() == [
        (scenario.cid, "user", GREETING), (scenario.cid, "assistant", canned)
    ]:
        raise KnownGap("User sees a persisted canned reply without a failure indication")
    assert result.get("error") and all(role != "assistant" for _, role, _ in scenario.history())


@pytest.mark.parametrize("failure", ["unavailable", "out-of-memory", "queue-timeout"])
async def test_no_model_local_action(scenario, failure):
    scenario.failure = failure
    result = await scenario.send(REMIND)
    check_reminder(scenario, result["reply"])


@pytest.mark.parametrize(("text", "action"), [
    ("", "repeat"), ("   ", "repeat"), ("Waken-ez", "confirm"),
    ("Burnaby by Metro Hound", "confirm"), ("tomorrow at 5pm", "accept"),
])
async def test_phone_review(scenario, text, action, tmp_path):
    result = await scenario.review(text)
    assert result["review"]["action"] == action
    assert not list((tmp_path / "audio").iterdir())
    assert not scenario.history() and not scenario.reminders() and not scenario.events()


@pytest.mark.parametrize("response", ["no", "cancel", "never mind"])
def test_reject_listener_transcript(scenario, response):
    assert "Waken-ez" in scenario.listen("Waken-ez")
    assert "again" in scenario.listen(response)
    assert not scenario.history() and not scenario.reminders() and not scenario.events()


def test_listener_accepts_confirmation_once(scenario):
    scenario.listen("Waken-ez")
    assert scenario.listen("yes") == ANSWER
    assert scenario.history() == [(scenario.cid, "user", "Waken-ez"), (scenario.cid, "assistant", ANSWER)]


async def test_separate_conversation_history(scenario):
    active = scenario.cid
    scenario.cid = conversation.new_conversation("Another conversation", activate=False)
    await scenario.send(GREETING)
    assert conversation.get_conversation_history(active) == []
    assert conversation.get_conversation_history(scenario.cid) == [("user", GREETING), ("assistant", ANSWER)]


@known_gap("Explicit reminder add replays the write")
async def test_repeat_explicit_add_after_disconnect(scenario):
    command = "/tool reminder add call Sam tomorrow at 5pm"
    first = await scenario.send(command, key="explicit-add")
    before = scenario.reminders(), scenario.history()
    assert before[0] == [SAM] and len(before[1]) == 2
    assert await scenario.send(command, key="explicit-add") == first
    if scenario.reminders() == [SAM, SAM] and scenario.history() == before[1] * 2:
        raise KnownGap("One logical request created two identical reminders")
    assert (scenario.reminders(), scenario.history()) == before
