# ADR-016 — Runtime browser identity configuration

**Status** Accepted

## Context

The image packages the React application and the API. Compiling a public
Keycloak client into the frontend required a different build for each deployment
that needed a distinct client.

## Decision

Serve the public issuer and client ID at same-origin `GET /public/v1/auth-config`
from the same backend settings used for token validation and tutor-client
authorization. The workspace loads it before initializing Keycloak. Public
assignment links continue to operate independently of the Keycloak flow.

A shared client would make publishing simpler but would couple deployment
callbacks and browser-token audiences. Building one image per client would
retain that isolation at the cost of promoting a different artifact. Runtime
configuration allows distinct clients and audiences with a single image digest.

## Consequences

Deployments must provide the public issuer and client ID as backend environment
settings and register the browser callbacks on that client. An unavailable or
invalid response blocks sign-in. S256 PKCE, same-origin callbacks, and signature,
issuer and audience checks continue to apply. Regression checks cover both
deployment client IDs, configuration failures and concurrent initialization.
