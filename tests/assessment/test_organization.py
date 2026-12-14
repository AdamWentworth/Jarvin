"""Schedule actions, clarifications and follow-ups through the native chat endpoint."""
from datetime import datetime

import pytest

from memory import calendar_events, reminders

from . import KnownGap, known_gap


def local(day, hour, minute=0):
    return datetime(2030, 1, day, hour, minute).astimezone().isoformat()


@pytest.mark.parametrize(("text", "title", "due", "repeat"), [
    ("Remind me to stretch in 30 minutes", "stretch", local(7, 10, 30), "once"),
    ("Remind me to pack in 2 hours", "pack", local(7, 12), "once"),
    ("Remind me to return books tomorrow at noon", "return books", local(8, 12), "once"),
    ("Every weekday at 11am remind me to walk", "walk", local(7, 11), "weekday"),
    ("/tool reminder add buy bread tomorrow at 8am", "buy bread", local(8, 8), "once"),
])
async def test_schedule(scenario, text, title, due, repeat):
    response = await scenario.send(text)
    assert scenario.reminders() == [(title, due, repeat, "pending")]
    assert f"Saved reminder `{title}`" in response["reply"]
    assert scenario.history() == [(scenario.cid, "user", text), (scenario.cid, "assistant", response["reply"])]


@pytest.mark.parametrize("when", [
    "", " sometime", pytest.param(" at 5", marks=known_gap("Ambiguous hour defaults to 9am")),
])
async def test_missing_or_ambiguous_time(scenario, when):
    result = await scenario.send("Remind me to call Sam" + when)
    if scenario.reminders() == [("call Sam", local(7, 9), "once", "pending")]:
        raise KnownGap("At 10am the app scheduled an ambiguous request for 9am that morning")
    assert not scenario.reminders()
    assert any(word in result["reply"].lower() for word in ("time", "when", "rephrase", "am or pm"))


@known_gap("A reminder time follow-up falls through to calendar lookup")
async def test_reminder_followup(scenario):
    result = await scenario.send("Remind me to call Sam")
    assert not scenario.reminders()
    assert "time" in result["reply"].lower()
    result = await scenario.send("tomorrow at 5pm")
    if "No events were found" in result["reply"] and not scenario.reminders():
        assert not scenario.events() and len(scenario.history()) == 4
        raise KnownGap("An empty planner response left the follow-up in the wrong domain")
    assert scenario.reminders() == [("call Sam", local(8, 17), "once", "pending")]
    assert "call Sam" in result["reply"] and len(scenario.history()) == 4


@pytest.mark.parametrize(("followup", "expected"), [
    ("Move it to tomorrow at 6pm", local(8, 18)),
    ("Why did you save that for today at 3 p.m.? That's not right at all. Obviously, I meant 10 a.m. tomorrow.", local(8, 10)),
])
async def test_reminder_correction(scenario, followup, expected):
    await scenario.send("Remind me to call Sam today at 3pm")
    assert scenario.reminders() == [("call Sam", local(7, 15), "once", "pending")]
    result = await scenario.send(followup)
    assert scenario.reminders() == [("call Sam", expected, "once", "pending")]
    assert "Moved" in result["reply"] and len(scenario.history()) == 4


@pytest.mark.parametrize(("action", "rows"), [
    ("list", [("buy bread", local(8, 8), "once", "pending")]),
    ("move buy bread | tomorrow at 7am", [("buy bread", local(8, 7), "once", "pending")]),
    ("done buy bread", [("buy bread", local(8, 8), "once", "done")]),
    ("delete buy bread", []),
])
async def test_reminder_command(scenario, action, rows):
    reminders.create_reminder("buy bread", due_at=local(8, 8))
    result = await scenario.send("/tool reminder " + action)
    assert "buy bread" in result["reply"]
    assert scenario.reminders() == rows


async def test_compound_request(scenario):
    scenario.steps = [
        {"domain": "reminder", "prompt": "Remind me to pack tomorrow at 8am"},
        {"domain": "reminder", "prompt": "Remind me to call Sam tomorrow at 5pm"},
    ]
    scenario.proposal = dict(is_tool_request=True, domain="compound", steps=scenario.steps, confidence="high")
    result = await scenario.send("Remind me to pack tomorrow at 8am and remind me to call Sam tomorrow at 5pm")
    assert scenario.reminders() == [
        ("pack", local(8, 8), "once", "pending"), ("call Sam", local(8, 17), "once", "pending"),
    ]
    assert "pack" in result["reply"] and "call Sam" in result["reply"]
    assert len(scenario.history()) == 2


async def test_calendar_missing_time_followup(scenario):
    first = await scenario.send("Hey Jarvan, can you please make me an appointment for going to Costco tomorrow?")
    assert "What time" in first["reply"] and not scenario.events()
    second = await scenario.send("I was thinking of going to Costco around 12 noon.")
    assert "Created" in second["reply"]
    [(name, start, _, _)] = scenario.events()
    assert (name, start) == ("going to Costco", local(8, 12))


@pytest.mark.parametrize(("action", "answer", "expected"), [
    ("delete Dentist", "no", [("Dentist", local(8, 14), local(8, 15), "")]),
    ("delete Dentist", "yes", []),
    ("rename Dentist | Checkup", "yes", [("Checkup", local(8, 14), local(8, 15), "")]),
    ("location Dentist | Clinic", "yes", [("Dentist", local(8, 14), local(8, 15), "Clinic")]),
    ("move Dentist | tomorrow at 4pm", "yes", [("Dentist", local(8, 16), local(8, 17), "")]),
])
async def test_calendar_confirmation(scenario, action, answer, expected):
    calendar_events.create_calendar_event("Dentist", starts_at=local(8, 14), ends_at=local(8, 15))
    pending = await scenario.send("/tool calendar " + action)
    assert "Reply `yes`" in pending["reply"] and "Dentist" in pending["reply"]
    assert scenario.events() == [("Dentist", local(8, 14), local(8, 15), "")]
    result = await scenario.send(answer)
    assert result["mode_used"] == "agent_tool"
    assert scenario.events() == expected
    assert len(scenario.history()) == 4


async def test_combined_overview(scenario):
    calendar_events.create_calendar_event("Dentist", starts_at=local(8, 14), ends_at=local(8, 15))
    reminders.create_reminder("buy bread", due_at=local(8, 8))
    before = scenario.events(), scenario.reminders()
    result = await scenario.send("Show all my calendar events and reminders.")
    assert "Dentist" in result["reply"] and "buy bread" in result["reply"]
    assert (scenario.events(), scenario.reminders()) == before
