"use client";

import { useState } from "react";
import { apiBaseUrl } from "@/lib/config";

/**
 * The form itself, cropped around the field being asked, with that spot highlighted: so the
 * person sees the real paper and where their answer goes.
 */
export function FormPeek({ sessionId, fieldId }: { sessionId: string; fieldId: string }) {
  const src = `${apiBaseUrl()}/sessions/${sessionId}/view?field_id=${encodeURIComponent(fieldId)}`;
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  if (failedSrc === src) return null; // no picture is better than a broken one

  return (
    // eslint-disable-next-line @next/next/no-img-element -- a per-session image from our API
    <img
      key={src}
      src={src}
      alt="The form, with the box being filled highlighted"
      data-testid="form-peek"
      onError={() => setFailedSrc(src)}
      className="w-full rounded-2xl border-2 border-amber-300 bg-white shadow-sm"
    />
  );
}
