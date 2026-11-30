"use client";

import { useEffect, useRef, useState } from "react";
import type { Api, Layout, LayoutField } from "@/lib/api/client";
import { answerFontSize, centreOffset, stepZoom } from "@/lib/viewer";
import { CloseIcon, ExpandIcon, MinusIcon, PlusIcon } from "./Icons";

/**
 * The blank form, large, with the question Boli is asking right now marked in highlighter.
 * Pages are real renders from the server; what sits on top (highlighter, answers, hatching for
 * boxes the office fills) is drawn here, so it stays sharp at any zoom. The viewer scrolls to
 * keep the current field in the middle.
 */
export function FormViewer({
  api,
  sessionId,
  layout,
}: {
  api: Api;
  sessionId: string;
  layout: Layout | null;
}) {
  // A laptop has room for the whole page width. A phone does not: it starts closer, centred on
  // the current field. (This only mounts after a person has started, so reading the window here
  // is safe.)
  const [zoom, setZoom] = useState(() =>
    window.matchMedia("(min-width: 1024px)").matches ? 1 : 2,
  );
  const [expanded, setExpanded] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const current = layout?.current ?? null;

  useEffect(() => {
    const root = scroller.current;
    if (!root || !current) return;
    const target = root.querySelector<HTMLElement>('[data-current="true"]');
    if (!target) return;
    const rootBox = root.getBoundingClientRect();
    const box = target.getBoundingClientRect();
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    root.scrollTo({
      top: centreOffset(
        root.scrollTop + (box.top - rootBox.top),
        box.height,
        root.clientHeight,
        root.scrollHeight,
      ),
      left: centreOffset(
        root.scrollLeft + (box.left - rootBox.left),
        box.width,
        root.clientWidth,
        root.scrollWidth,
      ),
      behavior: reduce ? "auto" : "smooth",
    });
  }, [current, zoom, expanded, layout]);

  useEffect(() => {
    if (!expanded) return;
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setExpanded(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [expanded]);

  const imageWidth = zoom > 1.4 ? 2400 : 1600;

  return (
    <section
      aria-label="The form"
      data-testid="viewer"
      className={`flex min-h-0 flex-col bg-paper-deep ${
        expanded ? "fixed inset-0 z-40" : "relative h-full"
      }`}
    >
      <div className="flex items-center justify-between gap-3 border-b border-rule px-4 py-2">
        <span className="eyebrow">The form</span>
        <div className="flex items-center gap-1">
          <ToolButton label="Zoom out" onClick={() => setZoom((z) => stepZoom(z, -1))}>
            <MinusIcon />
          </ToolButton>
          <span className="w-10 text-center text-xs tabular-nums text-ink-2">
            {Math.round(zoom * 100)}%
          </span>
          <ToolButton label="Zoom in" onClick={() => setZoom((z) => stepZoom(z, 1))}>
            <PlusIcon />
          </ToolButton>
          <span className="mx-1 h-5 w-px bg-rule-strong" aria-hidden="true" />
          <ToolButton
            label={expanded ? "Close the large view" : "View the form full screen"}
            onClick={() => setExpanded((v) => !v)}
            testId="expand"
          >
            {expanded ? <CloseIcon /> : <ExpandIcon />}
          </ToolButton>
        </div>
      </div>

      <div
        ref={scroller}
        data-testid="viewer-scroll"
        className="min-h-0 flex-1 overflow-auto p-3 [touch-action:pan-x_pan-y_pinch-zoom] sm:p-5"
      >
        {layout === null ? (
          <p className="py-16 text-center text-sm text-ink-3" aria-live="polite">
            Laying out the form…
          </p>
        ) : (
          <div
            style={{ width: `${zoom * 100}%` }}
            className="mx-auto flex flex-col gap-5 transition-[width] duration-200"
          >
            {layout.pages.map((page, index) => (
              <Page
                key={index}
                src={api.pageUrl(sessionId, index, imageWidth)}
                number={index + 1}
                count={layout.pages.length}
                width={page.width}
                height={page.height}
                fields={layout.fields.filter((f) => f.page === index)}
                current={current}
              />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function ToolButton({
  label,
  onClick,
  children,
  testId,
}: {
  label: string;
  onClick: () => void;
  children: React.ReactNode;
  testId?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      data-testid={testId}
      className="flex h-9 w-9 items-center justify-center rounded-paper text-ink-2 hover:bg-paper hover:text-ink"
    >
      {children}
    </button>
  );
}

function Page({
  src,
  number,
  count,
  width,
  height,
  fields,
  current,
}: {
  src: string;
  number: number;
  count: number;
  width: number;
  height: number;
  fields: LayoutField[];
  current: string | null;
}) {
  return (
    <figure className="m-0">
      <div
        className="relative bg-white shadow-[0_1px_0_var(--color-rule-strong),0_8px_24px_-12px_rgb(27_26_23/0.35)] [container-type:inline-size]"
        style={{ aspectRatio: `${width} / ${height}` }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element -- a per-session render, not a static asset */}
        <img
          src={src}
          alt={`Page ${number} of the form`}
          className="absolute inset-0 h-full w-full select-none"
          draggable={false}
        />
        {fields.flatMap((field) =>
          field.boxes.map((box, i) => (
            <Overlay
              key={`${field.id}-${i}`}
              field={field}
              box={box}
              isCurrent={field.id === current}
              pageWidth={width}
              pageHeight={height}
            />
          )),
        )}
      </div>
      {count > 1 && (
        <figcaption className="eyebrow mt-2 text-center">
          Page {number} of {count}
        </figcaption>
      )}
    </figure>
  );
}

function Overlay({
  field,
  box,
  isCurrent,
  pageWidth,
  pageHeight,
}: {
  field: LayoutField;
  box: { x: number; y: number; w: number; h: number };
  isCurrent: boolean;
  pageWidth: number;
  pageHeight: number;
}) {
  const place = {
    left: `${box.x * 100}%`,
    top: `${box.y * 100}%`,
    width: `${box.w * 100}%`,
    height: `${box.h * 100}%`,
  };
  const status = field.status;
  const base = "absolute box-border";

  if (status === "office" || status === "skipped") {
    return (
      <div
        aria-hidden="true"
        style={place}
        className={`${base} hatch border border-ink/20 ${status === "skipped" ? "opacity-60" : ""}`}
      />
    );
  }

  if (isCurrent) {
    return (
      <div
        data-current="true"
        data-testid="current-field"
        data-field={field.id}
        style={place}
        className={`${base} border-2 border-vermilion bg-highlight/55 mix-blend-multiply`}
      />
    );
  }

  if (status === "answered" && field.comb && field.answer) {
    // A row of single-character boxes: one character in each cell, not a string crammed into the
    // first few.
    const characters = Array.from(field.answer.replace(/\s+/g, "")).slice(0, field.comb);
    return (
      <div
        role="img"
        aria-label={`${field.title}: ${field.answer}`}
        data-testid="answered-field"
        data-field={field.id}
        style={{
          ...place,
          fontSize: `${answerFontSize(box, pageWidth, pageHeight)}cqw`,
          gridTemplateColumns: `repeat(${field.comb}, 1fr)`,
        }}
        className={`${base} grid items-center text-center font-serif leading-none text-stamp`}
      >
        {characters.map((character, i) => (
          <span key={i}>{character}</span>
        ))}
      </div>
    );
  }

  if (status === "answered") {
    return (
      <div
        role="img"
        aria-label={`${field.title}: ${field.answer ?? ""}`}
        data-testid="answered-field"
        data-field={field.id}
        style={{
          ...place,
          fontSize: `${answerFontSize(box, pageWidth, pageHeight)}cqw`,
          lineHeight: 1.12,
        }}
        className={`${base} overflow-hidden whitespace-pre-wrap break-words px-[0.3%] text-left font-serif text-stamp`}
      >
        {field.answer}
      </div>
    );
  }

  return (
    <div
      aria-hidden="true"
      style={place}
      className={`${base} border border-dashed border-ink/15`}
    />
  );
}
