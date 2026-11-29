"""The whole HTTP flow with the real stack (real Claude, Sarvam, PDFs)."""

from __future__ import annotations

import base64

import httpx
import pytest

from sunke.api.app import create_app
from sunke.forms.pdfio import content_hash
from sunke.session.engine import ConversationEngine, Services
from tests.live.test_conversation_live import HINDI_FORM


@pytest.mark.live
async def test_a_session_over_http(stack: tuple[ConversationEngine, Services]) -> None:
    _, services = stack
    app = create_app(services)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        started = await client.post("/sessions", json={"language": "hi"})
        assert started.status_code == 200
        body = started.json()
        session_id = body["session_id"]
        assert body["reply"]["phase"] == "choosing_form"
        assert body["reply"]["lines"]
        assert base64.b64decode(body["reply"]["audio_base64"][0])[:4] == b"RIFF"

        form_id = content_hash(HINDI_FORM.read_bytes())
        first = (
            await client.post(f"/sessions/{session_id}/form", json={"form_id": form_id})
        ).json()
        assert first["phase"] == "collecting"
        assert first["field_id"]
        assert first["field_label"]
        assert first["form_title"]
        assert first["progress"]["total"] > 10

        skipped = await client.post(f"/sessions/{session_id}/say", json={"text": "मेरे पास नहीं है"})
        assert skipped.status_code == 200
        assert skipped.json()["progress"]["done"] == 1
        assert skipped.json()["field_id"] != first["field_id"]

        deleted = await client.delete(f"/sessions/{session_id}")
        assert deleted.status_code == 204
        gone = await client.post(f"/sessions/{session_id}/say", json={"text": "नमस्ते"})
        assert gone.status_code == 404

        missing = await client.post(f"/sessions/{session_id}/form", json={"form_id": "nope"})
        assert missing.status_code == 404
