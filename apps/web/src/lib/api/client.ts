import type { components } from "./schema";
import { apiBaseUrl } from "../config";

export type Reply = components["schemas"]["ReplyOut"];
export type Language = components["schemas"]["LanguageOut"];
export type FormSummary = components["schemas"]["FormSummary"];
export type StartResponse = components["schemas"]["StartResponse"];
export type Layout = components["schemas"]["Layout"];
export type LayoutField = components["schemas"]["LayoutField"];
export type Health = components["schemas"]["HealthOut"];
export type Phase = Reply["phase"];

/** A failed API call. `status` 0 means the server could not be reached at all. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** The session is gone (expired, or ended): start over. */
  get sessionLost(): boolean {
    return this.status === 404;
  }
}

async function failure(response: Response): Promise<ApiError> {
  let detail = response.statusText;
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && "detail" in body && typeof body.detail === "string") {
      detail = body.detail;
    }
  } catch {
    // the body was not JSON; keep the status text
  }
  return new ApiError(response.status, detail);
}

export interface ApiOptions {
  /** False asks the server not to produce spoken audio (saves credits; used by ?sound=0). */
  speak: boolean;
}

export class Api {
  constructor(
    private readonly base: string = apiBaseUrl(),
    private readonly options: ApiOptions = { speak: true },
  ) {}

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    let response: Response;
    try {
      response = await fetch(`${this.base}${path}`, init);
    } catch {
      throw new ApiError(0, "cannot reach the server");
    }
    if (!response.ok) throw await failure(response);
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  private json(body: Record<string, unknown>): RequestInit {
    return {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...body, speak: this.options.speak }),
    };
  }

  health(): Promise<Health> {
    return this.request("/health");
  }

  languages(): Promise<Language[]> {
    return this.request("/languages");
  }

  library(): Promise<FormSummary[]> {
    return this.request("/library");
  }

  start(language: string): Promise<StartResponse> {
    return this.request("/sessions", this.json({ language }));
  }

  need(sessionId: string, text: string): Promise<Reply> {
    return this.request(`/sessions/${sessionId}/need`, this.json({ text }));
  }

  chooseForm(sessionId: string, formId: string): Promise<Reply> {
    return this.request(`/sessions/${sessionId}/form`, this.json({ form_id: formId }));
  }

  upload(sessionId: string, file: Blob): Promise<Reply> {
    const form = new FormData();
    form.append("file", file);
    return this.request(`/sessions/${sessionId}/upload?speak=${this.options.speak}`, {
      method: "POST",
      body: form,
    });
  }

  say(sessionId: string, text: string): Promise<Reply> {
    return this.request(`/sessions/${sessionId}/say`, this.json({ text }));
  }

  change(sessionId: string, fieldId: string): Promise<Reply> {
    return this.request(`/sessions/${sessionId}/change`, this.json({ field_id: fieldId }));
  }

  layout(sessionId: string): Promise<Layout> {
    return this.request(`/sessions/${sessionId}/layout`);
  }

  /** URL of a clean picture of one page of the blank form (use as an <img> source). */
  pageUrl(sessionId: string, page: number, width = 1600): string {
    return `${this.base}/sessions/${sessionId}/pages/${page}.png?width=${width}`;
  }

  end(sessionId: string): Promise<void> {
    return this.request(`/sessions/${sessionId}`, { method: "DELETE" });
  }
}
