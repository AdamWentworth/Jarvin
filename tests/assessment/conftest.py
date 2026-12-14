"""Exercise real routing and SQLite with synthetic inputs and no external services."""
from __future__ import annotations

import json
import socket
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import date, datetime
from unittest.mock import Mock

import httpx
import numpy as np
import pytest
from fastapi import FastAPI

import config
from backend import ai_engine
from backend.agent import host_tool_runtime
from backend.agent.voice import voice_listener_clarification_state
from backend.api.routes import chat, transcription
from backend.core import pipeline
from memory import agent_action_log, calendar_events, conversation, reminders


class FixedDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        local = cls(2030, 1, 7, 10, 0)
        return local.astimezone(tz) if tz else local


class FixedDate(date):
    @classmethod
    def today(cls):
        return cls(2030, 1, 7)


def unexpected_io(*args, **kwargs):
    pytest.fail("Assessment attempted external I/O")


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    settings = config.Settings.model_construct(
        data_dir=str(tmp_path), db_filename="assessment.db", temp_dir=str(tmp_path / "audio"),
        agent_workspace_root=str(tmp_path), llm_auto_provision=False, start_listener_on_boot=False,
    )
    monkeypatch.setattr(config, "settings", settings)
    monkeypatch.setattr(host_tool_runtime, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(voice_listener_clarification_state, "_pending_listener_review", None)

    # The prototype keeps follow-ups, approvals and database handles at module scope.
    # Save and restore existing objects so this suite can run in any order.
    stores = (conversation, reminders, calendar_events, agent_action_log)
    for store in stores:
        monkeypatch.setattr(store, "_conn", None)
    for name, module in tuple(sys.modules.items()):
        if module is None or not name.startswith(("backend.agent.", "memory.")):
            continue
        if getattr(module, "datetime", None) is datetime:
            monkeypatch.setattr(module, "datetime", FixedDateTime)
        if getattr(module, "date", None) is date:
            monkeypatch.setattr(module, "date", FixedDate)
        for key, value in list(vars(module).items()):
            if isinstance(value, dict) and key.startswith("_") and key.endswith(
                ("_context", "_actions", "_approvals", "_tasks", "_action_trust")
            ):
                monkeypatch.setattr(module, key, {})
    try:
        yield
    finally:
        for store in stores:
            if store._conn is not None:
                store._conn.close()


class Scenario:
    def __init__(self, client):
        self.client = client
        self.cid = conversation.new_conversation("Synthetic conversation")
        self.proposal = {}
        self.failure = None
        self.steps = []
        self.calls = []
        self.trace = []
        self.asr = Mock()
        self.speech = Mock(return_value="fixture-reply.wav")

    def complete(self, *, system_prompt, **kwargs):
        self.calls.append(system_prompt.split(".")[0])
        if self.failure == "out-of-memory":
            raise MemoryError("Simulated VRAM exhaustion")
        if self.failure == "queue-timeout":
            raise TimeoutError("Simulated wait for a busy worker")
        if self.failure == "unavailable":
            return None
        if "top-level tool router" in system_prompt:
            return json.dumps(self.proposal or {"is_tool_request": False, "domain": "none"})
        if "decompose Jarvin" in system_prompt:
            return json.dumps({"is_compound_request": True, "steps": self.steps})
        if "summarizing web research" in system_prompt:
            return "A synthetic finding [1]."
        if "local-first AI assistant" in system_prompt:
            return "Synthetic conversation reply."
        return "{}"

    def rows(self, sql):
        # A separate connection sees only committed rows, including writes to other conversations.
        with closing(sqlite3.connect(config.settings.db_path)) as db:
            return db.execute(sql).fetchall()

    def reminders(self):
        return self.rows("SELECT title, due_at, recurrence, status FROM reminders ORDER BY id")

    def events(self):
        return self.rows("SELECT title, starts_at, ends_at, location FROM calendar_events ORDER BY id")

    def history(self):
        return self.rows("SELECT conversation_id, role, message FROM conversation_history ORDER BY id")

    async def send(self, text, *, phone=False, key=None, access="approve_risky"):
        payload = dict(
            user_text=text, conversation_id=self.cid, client_session_id="fixture",
            agent_access_mode=access, mode="voice_fast" if phone else "chat_balanced", speak_reply=phone,
        )
        headers = {"Idempotency-Key": key} if key else {}
        response = await self.client.post("/chat", json=payload, headers=headers)
        assert response.status_code == 200, response.text
        result = response.json()
        self.record("phone" if phone else "typed", text, result, key=key, access=access)
        if phone and result.get("reply"):
            self.speech.assert_called_with(result["reply"])
            assert result["tts_url"] == "/_temp/fixture-reply.wav"
        return result

    async def review(self, text):
        self.asr.return_value = text
        response = await self.client.post("/transcribe", files={"audio_file": ("clip.wav", b"fixture", "audio/wav")})
        assert response.status_code == 200, response.text
        result = response.json()
        self.record("phone review", text, result)
        return result

    def listen(self, text):
        transcript, reply, *_ = pipeline.process_utterance(
            np.zeros(1600, dtype=np.int16), 16000,
            cfg_ai=ai_engine.build_jarvin_config(mode="voice_fast"),
            asr=Mock(transcribe_pcm=Mock(return_value=text)), audio_sink=Mock(),
        )
        self.record("host", transcript, reply)
        if reply:
            self.speech.assert_called_with(reply)
        return reply

    def record(self, path, text, result, **metadata):
        self.trace.append(dict(
            path=path, input=text, result=result, calls=self.calls[:], failure=self.failure,
            proposal=self.proposal, steps=self.steps, reminders=self.reminders(),
            calendar=self.events(), history=self.history(), **metadata,
        ))
        self.calls.clear()


@pytest.fixture
async def scenario(isolated, monkeypatch, tmp_path, record_property):
    # Install after asyncio has created its internal socket pair on Windows.
    monkeypatch.setattr(socket.socket, "connect", unexpected_io)
    monkeypatch.setattr(socket, "getaddrinfo", unexpected_io)
    monkeypatch.setattr(subprocess, "Popen", unexpected_io)
    app = FastAPI()
    app.include_router(chat.router)
    app.include_router(transcription.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        case = Scenario(client)
        reminders.list_reminders()
        calendar_events.list_calendar_events()
        monkeypatch.setattr(ai_engine, "chat_completion", case.complete)
        monkeypatch.setattr(chat, "synth_to_wav", case.speech)
        monkeypatch.setattr(pipeline, "synth_to_wav", case.speech)
        monkeypatch.setattr(transcription, "transcribe_audio", case.asr)
        yield case
        # Approval cards contain the absolute working directory, which varies per run.
        root = json.dumps(str(tmp_path))[1:-1]
        record_property("trace", json.dumps(case.trace).replace(root, "<workspace>"))
