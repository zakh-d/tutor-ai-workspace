# ADR-015 — API-owned lesson views and workspace actions

Status: Accepted. Supersedes the overview ordering and filtering implementation in [ADR-013](013-scheduling-usability.md).

Date: 2026-12-03

## Context

The lesson collection paged by creation time, while Overview downloaded the planned collection and sorted it in React. Lesson selectors had a fixed result cap and showed titles alone. Recurring lessons therefore looked identical. Tutors had to open full editors to complete lessons and tasks.

## Decision

Use a workspace-scoped PostgreSQL query to resolve effective lesson starts and page every lesson view by that instant with UUID tie-breaking. Calendar timing is visible only with the calendar read scope. Treat all-day events as midnight in the teacher's saved timezone. Unknown starts appear last. Evaluate day and title/student/date filters before pagination. Use the same query for a bounded, searchable lesson-option projection and selected-ID hydration. React handles input, focus, display formatting, and selection state.

The API advertises permitted status actions on record detail. Focused lesson and task actions apply only the requested status, using the existing authorization, idempotency, revision, and audit machinery. Existing general updates remain available to REST and MCP clients. Assignment open/closed changes use the existing assignment PATCH and preserve submission history. The task collection also supplies the due-ordered open-task preview.

## Alternatives

Sorting or filtering loaded pages in React can hide the earliest matching lessons. Fetching the entire collection avoids that error with growing payloads and still duplicates business rules. Renaming every generated lesson would touch stored content and leave eligibility, pagination, and search unresolved. A general editor remains useful for changing several fields together, while a focused action protects unrelated fields during routine work.

## Consequences and validation

Clients that hold creation-order lesson cursors must restart pagination. Lesson titles and stored schedules need no migration. Changing lesson start dates or workspace timezone can change the order between requests. The [REST contract](../rest-api.md) specifies supported filters and actions. PostgreSQL tests cover effective start, pagination, scope isolation, picker eligibility, and guarded mutations. Frontend tests exercise keyboard focus, selection across pages and searches, and API-provided action rendering. See [T18](../validation.md).
