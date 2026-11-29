"""In-memory sessions. Nothing here is ever written to disk: when a session ends, it is gone."""

from __future__ import annotations

import threading
import time

from sunke.forms.field_types import is_sensitive
from sunke.privacy import Redactor, redactor
from sunke.session.state import Session

DEFAULT_TTL_SECONDS = 30 * 60


class UnknownSessionError(KeyError):
    pass


class SessionStore:
    def __init__(
        self, ttl_seconds: float = DEFAULT_TTL_SECONDS, hider: Redactor = redactor
    ) -> None:
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()
        self._ttl = ttl_seconds
        self._hider = hider

    def create(self, user_language: str) -> Session:
        session = Session(user_language=user_language)
        with self._lock:
            self._sessions[session.id] = session
        return session

    def get(self, session_id: str) -> Session:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise UnknownSessionError(session_id)
        if time.time() - session.touched_at > self._ttl:
            self.wipe(session_id)
            raise UnknownSessionError(session_id)
        return session

    def put(self, session: Session) -> None:
        """Save a new version. Values the person gave for sensitive fields are registered with the
        redactor so they are scrubbed from logs and can never be sent to an LLM."""
        if session.form is not None:
            by_id = {f.id: f for f in session.form.fields}
            for field_id, answer in session.answers.items():
                field = by_id.get(field_id)
                if field is not None and is_sensitive(field.type):
                    self._hider.register(answer.value)
                    self._hider.register(answer.heard)
            if session.candidate is not None:
                field = by_id.get(session.candidate.field_id)
                if field is not None and is_sensitive(field.type):
                    self._hider.register(session.candidate.value)
                    self._hider.register(session.candidate.heard)
        with self._lock:
            if session.id not in self._sessions:
                raise UnknownSessionError(session.id)
            self._sessions[session.id] = session

    def wipe(self, session_id: str) -> None:
        """Delete a session and make the redactor forget its values."""
        with self._lock:
            session = self._sessions.pop(session_id, None)
        if session is None or session.form is None:
            return
        for answer in session.answers.values():
            self._hider.forget(answer.value)
            self._hider.forget(answer.heard)
        if session.candidate is not None:
            self._hider.forget(session.candidate.value)
            self._hider.forget(session.candidate.heard)

    def purge_expired(self) -> int:
        now = time.time()
        with self._lock:
            stale = [i for i, s in self._sessions.items() if now - s.touched_at > self._ttl]
        for session_id in stale:
            self.wipe(session_id)
        return len(stale)

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)
