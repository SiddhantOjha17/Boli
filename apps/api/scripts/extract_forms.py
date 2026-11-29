"""Run the vision extractor on fixture forms and write schemas plus overlay images for review.

Usage (from apps/api):  uv run python scripts/extract_forms.py OUT_DIR [form.pdf ...]

Writes OUT_DIR/<form>.schema.json and OUT_DIR/<form>.p<N>.png (the page with every extracted box
drawn and numbered) so a person can check the positions by eye. Real Claude calls; costs money.
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

import pymupdf

from sunke.adapters.llm.claude import ClaudeLLM
from sunke.config.settings import REPO_ROOT, get_settings
from sunke.forms.schema import FormSchema
from sunke.forms.vision import extract_form

FORMS = REPO_ROOT / "fixtures" / "forms"


def draw_overlay(pdf: bytes, schema: FormSchema, out: Path, stem: str) -> None:
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    for page_index, page in enumerate(doc):
        for n, f in enumerate(schema.fields, start=1):
            if f.page != page_index:
                continue
            color = (0.8, 0, 0) if f.skip_reason else (0, 0.35, 0.9)
            boxes = [f.bbox] if f.bbox else []
            boxes += [o.bbox for o in f.options if o.bbox]
            for b in boxes:
                page.draw_rect(pymupdf.Rect(b.x0, b.y0, b.x1, b.y1), color=color, width=0.8)
            anchor = boxes[0] if boxes else None
            if anchor:
                page.insert_text(
                    (anchor.x0, max(8, anchor.y0 - 1)), str(n), fontsize=6, color=color
                )
        page.get_pixmap(dpi=110).save(out / f"{stem}.p{page_index + 1}.png")


async def main(out_dir: Path, names: list[str]) -> None:
    settings = get_settings()
    llm = ClaudeLLM(settings.require("anthropic_api_key"))
    await asyncio.to_thread(out_dir.mkdir, parents=True, exist_ok=True)
    targets = names or sorted(p.name for p in FORMS.glob("*.pdf"))
    for name in targets:
        data = (FORMS / name).read_bytes()
        start = time.perf_counter()
        schema = await extract_form(llm, settings.claude_vision_model, data)
        seconds = time.perf_counter() - start
        stem = Path(name).stem
        (out_dir / f"{stem}.schema.json").write_text(schema.model_dump_json(indent=2))
        draw_overlay(data, schema, out_dir, stem)
        skipped = sum(1 for f in schema.fields if f.skip_reason)
        print(
            f"{name}: {len(schema.fields)} fields ({skipped} skipped) lang={schema.language} "
            f"{seconds:.1f}s title={schema.title!r}"
        )


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]), sys.argv[2:]))
