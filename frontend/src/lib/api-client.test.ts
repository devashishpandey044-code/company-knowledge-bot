import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  api,
  getAccessToken,
  setAccessToken,
  setSessionExpiredHandler,
} from "./api-client";

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("api client", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    setAccessToken("old-token");
  });

  afterEach(() => {
    fetchMock.mockReset();
    vi.unstubAllGlobals();
  });

  it("sends the access token and returns JSON", async () => {
    fetchMock.mockResolvedValueOnce(json(200, { ok: true }));

    await expect(api("/documents")).resolves.toEqual({ ok: true });

    const headers = new Headers(fetchMock.mock.calls[0]?.[1]?.headers);
    expect(headers.get("Authorization")).toBe("Bearer old-token");
  });

  it("refreshes once and retries when the token has expired", async () => {
    fetchMock.mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) return json(200, { access_token: "new-token" });
      const auth = new Headers(init?.headers).get("Authorization");
      return auth === "Bearer new-token" ? json(200, { ok: true }) : json(401, {});
    });

    // Three requests fail at the same time: they must share ONE refresh call
    const results = await Promise.all([api("/a"), api("/b"), api("/c")]);

    expect(results).toEqual([{ ok: true }, { ok: true }, { ok: true }]);
    const refreshCalls = fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/refresh"));
    expect(refreshCalls).toHaveLength(1);
    expect(getAccessToken()).toBe("new-token");
  });

  it("ends the session when the refresh token is no longer valid", async () => {
    const expired = vi.fn();
    setSessionExpiredHandler(expired);
    fetchMock.mockImplementation(async () => json(401, { detail: "Invalid refresh token" }));

    await expect(api("/documents")).rejects.toMatchObject({ status: 401 });

    expect(expired).toHaveBeenCalledOnce();
    expect(getAccessToken()).toBeNull();
  });

  it("turns FastAPI errors into readable messages with Retry-After", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Too many attempts. Please try again later." }), {
        status: 429,
        headers: { "Retry-After": "42" },
      }),
    );

    const error = await api("/auth/login", { anonymous: true }).catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toBe("Too many attempts. Please try again later.");
    expect((error as ApiError).retryAfterSeconds).toBe(42);
  });
});
