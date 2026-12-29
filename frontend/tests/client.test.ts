/**
 * Tests for apiPost (spec 4 T012).
 */
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiPost, GATEWAY_URL } from "../src/api/client";

afterEach(() => vi.unstubAllGlobals());

describe("apiPost", () => {
  it("sends JSON and decodes the answer", async () => {
    const mock = vi.fn(async () => new Response(JSON.stringify({ ok: 1 }), { status: 200 }));
    vi.stubGlobal("fetch", mock);
    await expect(apiPost("/api/query", { metric: "calls" })).resolves.toEqual({ ok: 1 });
    const [url, init] = mock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(`${GATEWAY_URL}/api/query`);
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"metric":"calls"}');
    expect((init.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
  });

  it("throws ApiError with the Problem message", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      new Response(JSON.stringify({ message: "AI questions are off.", details: null }), { status: 409 })));
    const error = await apiPost("/api/ai/questions", {}).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(409);
    expect((error as ApiError).message).toBe("AI questions are off.");
  });
});
