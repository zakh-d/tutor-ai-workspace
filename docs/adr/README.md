# Architecture decision records

All records below are accepted for the documentation baseline dated 2026-11-14. Implementation is pending. Supersede a decision with a new numbered record rather than silently changing its meaning.

- [ADR-001 — Modular monolith and shared interfaces](001-monolith.md)
- [ADR-002 — One PostgreSQL database and private object storage](002-storage.md)
- [ADR-003 — Keycloak identity and private tutor workspaces](003-identity.md)
- [ADR-004 — Local text conversion and PostgreSQL jobs](004-processing.md)
- [ADR-005 — Optimistic concurrency, revisions and compensating undo](005-history.md)
- [ADR-006 — Immutable assignments and secret-link student access](006-assignments.md)
- [ADR-007 — Google-authoritative timetable with guarded writes](007-calendar.md)
- [ADR-008 — External generation and autonomous scoped agents](008-agent-boundary.md)
- [ADR-009 — Typed aggregates in PostgreSQL JSONB](009-aggregate-persistence.md)
- [ADR-010 — Student timezones and local recurring lesson schedules](010-student-timezones-and-schedules.md)

- [ADR-011 — Checked main-branch container releases](011-container-release-pipeline.md)
- [ADR-012 — Automatic semantic release tags](012-semantic-release-tags.md)

- [ADR-013 — Teacher timezone preference and scheduling usability](013-scheduling-usability.md)
- [ADR-014 — Application release visibility](014-application-version.md)

- [ADR-015 — API-owned lesson views and workspace actions](015-api-workspace-actions-and-lesson-views.md)
- [ADR-016 — Runtime browser identity configuration](016-runtime-browser-identity.md)
- [ADR-017 — Dev container with PostgreSQL sidecar](017-devcontainer.md)
- [ADR-018 — Conditional releases](018-conditional-releases.md)
