import { expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { PreviewPanel, StatusActions, WorkspaceTimezoneSettings } from "./App";
import { overviewPreviewLimit, previewRecords } from "./overview-data";
import type { RecordData } from "./api";

vi.mock("./auth", () => ({ initializeAuth: vi.fn(), getAccessToken: vi.fn(), authRedirectUri: "/" }));

const rows: RecordData[] = Array.from({ length: 30 }, (_, index) => ({
  id: `lesson-${index}`, revision: 1, student_id: `student-${index}`,
  starts_at: `2026-11-23T${String(23 - Math.floor(index / 2)).padStart(2, "0")}:${index % 2 ? "30" : "00"}:00Z`,
}));

function render(limit?: number) {
  return renderToStaticMarkup(<PreviewPanel title="Lesson plans" destination="Lessons"
    preview={{ state: { page: { items: rows, next_cursor: null } }, retry: () => {} }}
    follow={() => {}} emptyTitle="No lessons" emptyAction={() => {}} emptyActionLabel="Plan"
    limit={limit}>{record => <span>{record.id}</span>}</PreviewPanel>);
}

it("renders all nonempty lesson rows when no limit is supplied", () => {
  const markup = render();
  expect(markup.match(/<li>/g)).toHaveLength(rows.length);
  expect(markup).toContain("lesson-29");
});

it("renders only the same bounded subset used for student lookups", () => {
  const visible = previewRecords(rows, overviewPreviewLimit);
  expect(visible).toHaveLength(5);
  expect(visible[0].id).toBe("lesson-0");
  expect(new Set(visible.map(record => record.student_id)).size).toBe(5);
  const markup = render(overviewPreviewLimit);
  expect(markup.match(/<li>/g)).toHaveLength(visible.length);
  expect(markup).toContain("Preview · showing 5 records");
  expect(markup).not.toContain("lesson-5</span>");
});


it.each([false, undefined])("allows explicitly saving unchanged UTC when configured=%s", configured => {
  const markup = renderToStaticMarkup(<WorkspaceTimezoneSettings workspace={{
    id: "workspace", revision: 1, timezone: "UTC", timezone_configured: configured,
  }} saveWorkspace={() => {}} />);
  expect(markup).toContain('<button type="submit">Save timezone</button>');
});

it("disables an unchanged timezone only when the preference is already configured", () => {
  const markup = renderToStaticMarkup(<WorkspaceTimezoneSettings workspace={{
    id: "workspace", revision: 2, timezone: "UTC", timezone_configured: true,
  }} saveWorkspace={() => {}} />);
  expect(markup).toContain('<button type="submit" disabled="">Save timezone</button>');
});

it("renders only the API-provided actions in API order", () => {
  const record = { id: "lesson", revision: 1, status: "planned", status_actions: [
    { status: "cancelled", label: "Cancel lesson" }, { status: "completed", label: "Mark complete" },
  ] };
  const markup = renderToStaticMarkup(<StatusActions record={record} busy onAction={() => {}} />);
  expect(markup.indexOf("Cancel lesson")).toBeLessThan(markup.indexOf("Mark complete"));
  expect(markup.match(/disabled/g)).toHaveLength(2);
  expect(renderToStaticMarkup(<StatusActions record={{ ...record, status_actions: [] }} busy={false} onAction={() => {}} />)).toBe("");
});
