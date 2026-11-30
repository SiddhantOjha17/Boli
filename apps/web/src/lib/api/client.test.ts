// @vitest-environment node
/** The API client against a real HTTP server (a tiny one started here), not a mocked fetch. */
import { createServer, type IncomingMessage, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { Api, ApiError } from "./client";

let server: Server;
let base: string;
const seen: { method?: string; url?: string; type?: string; body: Buffer }[] = [];

function readBody(req: IncomingMessage): Promise<Buffer> {
  return new Promise((resolve) => {
    const chunks: Buffer[] = [];
    req.on("data", (c: Buffer) => chunks.push(c));
    req.on("end", () => resolve(Buffer.concat(chunks)));
  });
}

beforeAll(async () => {
  server = createServer(async (req, res) => {
    const body = await readBody(req);
    seen.push({ method: req.method, url: req.url, type: req.headers["content-type"], body });
    const send = (status: number, payload?: unknown) => {
      res.writeHead(status, { "Content-Type": "application/json" });
      res.end(payload === undefined ? "" : JSON.stringify(payload));
    };
    if (req.url === "/languages") return send(200, [{ id: "hi", name: "हिन्दी" }]);
    if (req.url === "/sessions/gone/say") return send(404, { detail: "session not found" });
    if (req.url === "/sessions/boom/say") return send(502, { detail: "a service failed" });
    if (req.url === "/sessions/plain/say") {
      res.writeHead(500);
      return res.end("oops, not json");
    }
    if (req.method === "DELETE") return send(204);
    return send(200, { ok: true });
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});

afterAll(() => {
  server.close();
});

describe("Api", () => {
  it("parses JSON responses", async () => {
    const languages = await new Api(base).languages();
    expect(languages).toEqual([{ id: "hi", name: "हिन्दी" }]);
  });

  it("sends JSON bodies with the right content type", async () => {
    await new Api(base).say("abc", "नमस्ते");
    const last = seen.at(-1)!;
    expect(last.method).toBe("POST");
    expect(last.url).toBe("/sessions/abc/say");
    expect(last.type).toBe("application/json");
    expect(JSON.parse(last.body.toString())).toEqual({ text: "नमस्ते", speak: true });
  });

  it("asks the server not to speak when sound is off", async () => {
    await new Api(base, { speak: false }).say("abc", "hello");
    expect(JSON.parse(seen.at(-1)!.body.toString())).toEqual({ text: "hello", speak: false });
    await new Api(base, { speak: false }).upload("abc", new Blob(["x"]));
    expect(seen.at(-1)!.url).toBe("/sessions/abc/upload?speak=false");
  });

  it("asks to change one field from the review", async () => {
    await new Api(base).change("abc", "f3");
    const last = seen.at(-1)!;
    expect(last.url).toBe("/sessions/abc/change");
    expect(JSON.parse(last.body.toString())).toEqual({ field_id: "f3", speak: true });
  });

  it("builds the page image address for the viewer", () => {
    expect(new Api(base).pageUrl("abc", 1, 1200)).toBe(
      `${base}/sessions/abc/pages/1.png?width=1200`,
    );
  });

  it("uploads a form photo as multipart", async () => {
    await new Api(base).upload("abc", new Blob(["fake-image-bytes"], { type: "image/png" }));
    const last = seen.at(-1)!;
    expect(last.type).toMatch(/^multipart\/form-data; boundary=/);
    expect(last.body.toString()).toContain('name="file"');
    expect(last.body.toString()).toContain("fake-image-bytes");
  });

  it("turns an error response into an ApiError carrying the server's message", async () => {
    const error = await new Api(base).say("gone", "x").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(404);
    expect((error as ApiError).message).toBe("session not found");
    expect((error as ApiError).sessionLost).toBe(true);
  });

  it("only treats 404 as a lost session", async () => {
    const error = (await new Api(base).say("boom", "x").catch((e: unknown) => e)) as ApiError;
    expect(error.status).toBe(502);
    expect(error.sessionLost).toBe(false);
  });

  it("falls back to the status text when the error body is not JSON", async () => {
    const error = (await new Api(base).say("plain", "x").catch((e: unknown) => e)) as ApiError;
    expect(error.status).toBe(500);
    expect(error.message.length).toBeGreaterThan(0);
  });

  it("handles 204 with no body", async () => {
    await expect(new Api(base).end("abc")).resolves.toBeUndefined();
  });

  it("reports an unreachable server as status 0", async () => {
    const error = (await new Api("http://127.0.0.1:9")
      .languages()
      .catch((e: unknown) => e)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(0);
  });
});
