"""M1.6: run the STT language matrix for one provider.

Usage (from apps/api):
    uv run python scripts/language_matrix.py [sarvam|wispr] [--details]

Generates 16 kHz audio with Sarvam TTS (cached under fixtures/audio/generated/), transcribes it
with the chosen provider, and prints a score table. Real API calls; costs a little money.
"""

from __future__ import annotations

import asyncio
import sys

from sunke.adapters.stt.sarvam import SarvamSTT
from sunke.adapters.stt.wispr import WisprSTT
from sunke.adapters.tts.sarvam import SarvamTTS
from sunke.config.languages import get_registry
from sunke.config.settings import get_settings
from sunke.evaluation.answers import load_answers
from sunke.evaluation.matrix import render_markdown, run_matrix


async def main(provider: str, details: bool) -> None:
    settings = get_settings()
    stt = (
        WisprSTT(settings.require("wispr_api_key"), settings.wispr_base_url)
        if provider == "wispr"
        else SarvamSTT(settings.require("sarvam_api_key"), settings.sarvam_base_url)
    )
    tts = SarvamTTS(settings.require("sarvam_api_key"), settings.sarvam_base_url)
    try:
        cells = await run_matrix(stt, tts, load_answers(), list(get_registry().speakable()))
    finally:
        await stt.aclose()
        await tts.aclose()
    print(render_markdown(cells, provider))
    if details:
        print()
        for c in cells:
            if c.score is not None and c.score < 1.0:
                print(f"{c.language_id}/{c.kind}: said={c.said!r} got={c.transcript!r}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "sarvam", "--details" in sys.argv))
