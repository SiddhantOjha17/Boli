"""M0.6 live smoke test: confirm every external service works from our code, and record reality.

Usage (from apps/api):  uv run python scripts/smoke.py [sarvam|claude|all]

Needs SARVAM_API_KEY and/or ANTHROPIC_API_KEY in the repo-root .env. Prints a table of what
worked, the exact model strings used, and real latencies. Paste the table into docs/STATUS.md.
These are real network calls and cost a small amount of money.
"""

from __future__ import annotations

import base64
import io
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

import anthropic
import httpx
from PIL import Image, ImageDraw

from sunke.config.settings import MissingSettingError, get_settings


@dataclass
class Result:
    name: str
    ok: bool
    seconds: float
    detail: str


def _timed(name: str, fn: Callable[[], str]) -> Result:
    start = time.perf_counter()
    try:
        detail = fn()
        return Result(name, True, time.perf_counter() - start, detail)
    except Exception as exc:  # smoke script: report everything, never crash midway
        detail = f"{type(exc).__name__}: {exc}"[:300]
        return Result(name, False, time.perf_counter() - start, detail)


def _raise_for_status(response: httpx.Response) -> None:
    if response.is_error:
        raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")


def sarvam_checks() -> list[Result]:
    settings = get_settings()
    key = settings.require("sarvam_api_key")
    headers = {"api-subscription-key": key}
    base = settings.sarvam_base_url
    results: list[Result] = []
    audio: dict[str, bytes] = {}
    hindi = "नमस्ते, मेरा नाम सिद्धांत है। मेरा मोबाइल नंबर 9 8 7 6 5 4 3 2 1 0 है।"

    def tts(model: str, speaker: str | None) -> Callable[[], str]:
        def run() -> str:
            body: dict[str, object] = {
                "text": hindi,
                "language_code": "hi-IN",
                "model": model,
            }
            if speaker:
                body["speaker"] = speaker
            r = httpx.post(f"{base}/text-to-speech", headers=headers, json=body, timeout=60)
            _raise_for_status(r)
            wav = base64.b64decode(r.json()["audios"][0])
            audio[model] = wav
            return f"{len(wav)} bytes, header={wav[:4]!r}"

        return run

    for model in ("bulbul:v3", "bulbul:v4-flash"):
        results.append(_timed(f"sarvam tts {model}", tts(model, None)))

    def stt() -> str:
        wav = next(iter(audio.values()))
        r = httpx.post(
            f"{base}/speech-to-text",
            headers=headers,
            files={"file": ("clip.wav", wav, "audio/wav")},
            data={"model": "saaras:v4", "mode": "transcribe", "language_code": "hi-IN"},
            timeout=60,
        )
        _raise_for_status(r)
        body = r.json()
        return f"{body['transcript']!r} lang={body.get('language_code')}"

    if audio:
        results.append(_timed("sarvam stt saaras:v4 (round trip of tts clip)", stt))

    def translate() -> str:
        r = httpx.post(
            f"{base}/translate",
            headers=headers,
            json={
                "input": "What is your father's name?",
                "source_language_code": "en-IN",
                "target_language_code": "ta-IN",
                "model": "sarvam-translate:v1",
            },
            timeout=60,
        )
        _raise_for_status(r)
        return repr(r.json().get("translated_text"))

    results.append(_timed("sarvam translate en->ta", translate))

    def transliterate() -> str:
        r = httpx.post(
            f"{base}/transliterate",
            headers=headers,
            json={
                "input": "Siddhant Ojha",
                "source_language_code": "en-IN",
                "target_language_code": "hi-IN",
            },
            timeout=60,
        )
        _raise_for_status(r)
        return repr(r.json().get("transliterated_text"))

    results.append(_timed("sarvam transliterate name en->hi", transliterate))
    return results


def claude_checks() -> list[Result]:
    settings = get_settings()
    client = anthropic.Anthropic(api_key=settings.require("anthropic_api_key"))
    results: list[Result] = []

    def text_call(model: str) -> Callable[[], str]:
        def run() -> str:
            msg = client.messages.create(
                model=model,
                max_tokens=40,
                messages=[{"role": "user", "content": "Reply with exactly: ready"}],
            )
            block = msg.content[0]
            text = block.text if block.type == "text" else str(block.type)
            return f"{text!r} model={msg.model}"

        return run

    results.append(_timed("claude voice model text", text_call(settings.claude_voice_model)))

    def vision() -> str:
        img = Image.new("RGB", (480, 160), "white")
        draw = ImageDraw.Draw(img)
        draw.text((20, 30), "Applicant Name: ____________", fill="black")
        draw.text((20, 80), "Date of Birth: __ / __ / ____", fill="black")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        msg = client.messages.create(
            model=settings.claude_vision_model,
            max_tokens=120,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": base64.b64encode(buf.getvalue()).decode(),
                            },
                        },
                        {"type": "text", "text": "List the form field labels you see."},
                    ],
                }
            ],
        )
        block = msg.content[0]
        return (block.text if block.type == "text" else str(block.type))[:150]

    results.append(_timed("claude vision model image", vision))
    return results


def main() -> int:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    suites: list[Callable[[], list[Result]]] = []
    if which in ("sarvam", "all"):
        suites.append(sarvam_checks)
    if which in ("claude", "all"):
        suites.append(claude_checks)

    results: list[Result] = []
    for suite in suites:
        try:
            results.extend(suite())
        except MissingSettingError as exc:
            print(f"SKIPPED {suite.__name__}: {exc}")

    print(f"\n{'check':52} {'ok':3} {'sec':>6}  detail")
    for r in results:
        print(f"{r.name:52} {'yes' if r.ok else 'NO':3} {r.seconds:6.2f}  {r.detail}")
    return 0 if results and all(r.ok for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
