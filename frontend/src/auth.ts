import Keycloak from "keycloak-js";
import { setTokenProvider } from "./api";

export const authRedirectUri = new URL("/", location.origin).href;

let initialization: ReturnType<typeof initialize> | undefined;

async function initialize() {
  const response = await fetch("/public/v1/auth-config", { cache: "no-store" });
  if (!response.ok) throw new Error("Unable to load sign-in configuration.");

  const config = await response.json() as { issuer?: unknown; client_id?: unknown } | null;
  if (typeof config?.issuer !== "string" ||
      typeof config.client_id !== "string" || !config.client_id.trim()) {
    throw new Error("Invalid sign-in configuration.");
  }

  const issuer = new URL(config.issuer);
  const realmPath = issuer.pathname.match(/^(.*)\/realms\/([^/]+)\/?$/);
  if (!realmPath || !["https:", "http:"].includes(issuer.protocol) ||
      issuer.username || issuer.password || issuer.search || issuer.hash) {
    throw new Error("Invalid Keycloak issuer.");
  }

  const client = new Keycloak({
    url: issuer.origin + realmPath[1],
    realm: decodeURIComponent(realmPath[2]),
    clientId: config.client_id,
  });
  const authenticated = await client.init({
    redirectUri: authRedirectUri,
    pkceMethod: "S256",
    checkLoginIframe: false,
    onLoad: "check-sso",
  });
  setTokenProvider(getAccessToken);
  return { client, authenticated };
}

export function initializeAuth() {
  return (initialization ??= initialize());
}

export async function getAccessToken() {
  const { client } = await initializeAuth();
  await client.updateToken(30);
  return client.token ?? "";
}
