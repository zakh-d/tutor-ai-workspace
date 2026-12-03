import { afterEach, beforeEach, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ config: vi.fn(), init: vi.fn() }));
vi.mock("keycloak-js", () => ({
  default: class {
    constructor(config: unknown) { mocks.config(config); }
    init = mocks.init;
  },
}));

beforeEach(() => {
  vi.resetModules();
  vi.clearAllMocks();
  vi.stubGlobal("location", { origin: "https://dev-tutor.zahk.tech" });
  mocks.init.mockResolvedValue(false);
});
afterEach(() => vi.unstubAllGlobals());

it.each([
  ["https://auth.zahk.tech/realms/tutor", "https://auth.zahk.tech", "tutor-web"],
  ["https://auth.zahk.tech/sso/realms/tutor", "https://auth.zahk.tech/sso", "tutor-staging-web"],
])("uses the runtime issuer %s and client ID for PKCE and session checks", async (issuer, url, clientId) => {
  const fetchConfig = vi.fn().mockResolvedValue(Response.json({ issuer, client_id: clientId }));
  vi.stubGlobal("fetch", fetchConfig);
  const { initializeAuth } = await import("./auth");

  await expect(initializeAuth()).resolves.toMatchObject({ authenticated: false });
  expect(fetchConfig).toHaveBeenCalledWith("/public/v1/auth-config", { cache: "no-store" });
  expect(mocks.config).toHaveBeenCalledWith({ url, realm: "tutor", clientId });
  expect(mocks.init).toHaveBeenCalledWith(expect.objectContaining({
    redirectUri: "https://dev-tutor.zahk.tech/",
    pkceMethod: "S256",
    onLoad: "check-sso",
  }));
});

it("shares the config fetch and initialization across concurrent callers", async () => {
  const fetchConfig = vi.fn().mockResolvedValue(Response.json({
    issuer: "http://localhost:8081/realms/tutor", client_id: "tutor-web",
  }));
  vi.stubGlobal("fetch", fetchConfig);
  const { initializeAuth } = await import("./auth");

  expect(initializeAuth()).toBe(initializeAuth());
  await initializeAuth();
  expect(fetchConfig).toHaveBeenCalledTimes(1);
  expect(mocks.init).toHaveBeenCalledTimes(1);
});

it.each([
  new Response(null, { status: 503 }),
  Response.json({ issuer: "https://auth.zahk.tech/realms/tutor" }),
  Response.json({ issuer: "https://auth.zahk.tech", client_id: "tutor-web" }),
])("does not initialize Keycloak when runtime config is unavailable or invalid", async (response) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
  const { initializeAuth } = await import("./auth");

  await expect(initializeAuth()).rejects.toThrow();
  expect(mocks.config).not.toHaveBeenCalled();
});
