import type { components } from "./schema";
import { apiBaseUrl } from "../config";

export type Reply = components["schemas"]["ReplyOut"];
export type Language = components["schemas"]["LanguageOut"];
export type FormSummary = components["schemas"]["FormSummary"];
export type StartResponse = components["schemas"]["StartResponse"];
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

export class Api {
  constructor(private readonly base: string = apiBaseUrl()) {}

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

  private json(body: unknown): RequestInit {
    return {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    };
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
    return this.request(`/sessions/${sessionId}/upload`, { method: "POST", body: form });
  }

  say(sessionId: string, text: string): Promise<Reply> {
    return this.request(`/sessions/${sessionId}/say`, this.json({ text }));
  }

  hear(sessionId: string, wav: Uint8Array): Promise<Reply> {
    return this.request(`/sessions/${sessionId}/hear`, {
      method: "POST",
      headers: { "Content-Type": "audio/wav" },
      body: wav as BodyInit,
    });
  }

  end(sessionId: string): Promise<void> {
    return this.request(`/sessions/${sessionId}`, { method: "DELETE" });
  }
}
