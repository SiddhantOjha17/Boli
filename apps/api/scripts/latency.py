"""Measure how long one conversation turn takes, by kind, with the real services.

Usage (from apps/api):  uv run python scripts/latency.py
Prints median and worst time for: a free-text answer, a yes, a number (code path, no LLM), and a
spoken answer (STT + interpreter + TTS).
"""

from __future__ import annotations

import asyncio
import statistics
import time
from pathlib import Path

from sunke.api.wiring import FORMS_DIR, build_engine, build_services
from sunke.forms.pdfio import content_hash
from sunke.session.engine import Services

HINDI_PDF = FORMS_DIR / "pmjdy_account_opening_hi.pdf"


async def timed(coro: object) -> float:
    start = time.perf_counter()
    await coro  # type: ignore[misc]
    return time.perf_counter() - start


async def main() -> None:
    services: Services = await build_services()
    engine = build_engine(services)
    form_id = content_hash(await asyncio.to_thread(Path.read_bytes, HINDI_PDF))
    full = await services.forms.get(form_id)
    assert full is not None
    wanted = ["शाखा", "गांव", "पिन कोड", "टेलीफोन", "जन्मतिथि", "आधार", "पेशा", "पिता"]
    fields = [next(f for f in full.fields if f.label.startswith(w)) for w in wanted]
    await services.forms.put(full.model_copy(update={"fields": tuple(fields)}))

    session, _ = await engine.start("hi")
    t0 = time.perf_counter()
    await engine.choose_form(session.id, form_id)
    print(f"start of form (briefs cached): {time.perf_counter() - t0:.1f}s")

    results: dict[str, list[float]] = {"text answer": [], "yes": [], "number (code path)": []}
    assert services.tts is not None
    hindi = services.registry.get("hi")
    spoken: list[float] = []
    plan = [
        ("text answer", "शिवाजी नगर शाखा"), ("yes", "हाँ"),
        ("text answer", "रामपुर"), ("yes", "हाँ"),
        ("number (code path)", "225001"), ("yes", "हाँ"),
        ("number (code path)", "9876543210"), ("yes", "हाँ"),
    ]  # fmt: skip
    for kind, said in plan:
        results[kind].append(await timed(engine.say(session.id, said)))

    for said in ("15 मार्च 1980", "हाँ"):
        wav = (await services.tts.synthesize(said, hindi, sample_rate=16_000)).wav
        spoken.append(await timed(engine.hear(session.id, wav)))
    results["spoken answer (STT+LLM+TTS)"] = spoken

    print(f"\n{'turn':32} {'n':>2} {'median':>7} {'worst':>7}")
    for kind, values in results.items():
        if values:
            median, worst = statistics.median(values), max(values)
            print(f"{kind:32} {len(values):>2} {median:>6.1f}s {worst:>6.1f}s")
    engine.wipe(session.id)


if __name__ == "__main__":
    asyncio.run(main())
