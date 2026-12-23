import { afterEach, vi } from "vitest";
import { api } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

test("formats structured API validation errors as readable messages", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
    ok: false,
    json: async () => ({
      detail: [{ loc: ["body", "username"], msg: "String should match pattern" }],
    }),
  }));

  await expect(api.post("/auth/register", {}))
    .rejects.toThrow("Username: String should match pattern");
});
