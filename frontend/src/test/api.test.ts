import type { InternalAxiosRequestConfig } from "axios";
import { describe, expect, it } from "vitest";
import { api, errorMessage, TOKEN_KEY } from "../services/api";

describe("api client", () => {
  it("attaches the bearer token to requests", async () => {
    localStorage.setItem(TOKEN_KEY, "abc");
    let seen: string | undefined;
    await api.get("/api/auth/me", {
      adapter: async (config: InternalAxiosRequestConfig) => {
        seen = String(config.headers.Authorization);
        return { data: {}, status: 200, statusText: "OK", headers: {}, config };
      },
    });
    expect(seen).toBe("Bearer abc");
  });

  it("clears the session on 401 responses", async () => {
    localStorage.setItem(TOKEN_KEY, "expired");
    let loggedOut = false;
    window.addEventListener("plagiarix:logout", () => (loggedOut = true), { once: true });
    await expect(
      api.get("/api/auth/me", {
        adapter: async (config) => Promise.reject(Object.assign(new Error("401"), { isAxiosError: true, config, response: { status: 401, data: {} } })),
      }),
    ).rejects.toBeTruthy();
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
    expect(loggedOut).toBe(true);
  });

  it("extracts readable error messages", () => {
    const err = Object.assign(new Error("x"), { isAxiosError: true, response: { data: { detail: "File too large." } } });
    expect(errorMessage(err)).toBe("File too large.");
    expect(errorMessage(Object.assign(new Error("net"), { isAxiosError: true }))).toMatch(/Cannot reach/);
    expect(errorMessage(new Error("other"), "fallback")).toBe("fallback");
  });
});
