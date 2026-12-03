import { afterEach, expect, it, vi } from "vitest";
import { describeDue, formatStatus, loadLessonPlans, loadOpenTasks } from "./overview-data";

afterEach(() => vi.unstubAllGlobals());

it("labels elapsed due instants even on the same day", () => {
  const now = new Date(2026, 10, 21, 12);
  expect(describeDue(new Date(2026, 10, 21, 9).toISOString(), now)).toEqual({
    text: "Overdue today",
    overdue: true,
  });
  expect(describeDue(new Date(2026, 10, 21, 15).toISOString(), now).text).toBe("Due today");
  expect(describeDue(undefined, now).text).toBe("No due date");
  expect(formatStatus("in_progress")).toBe("In progress");
});

it("requests API previews and preserves their order without following cursors", async () => {
  const ordered = { items: [{ id: "z", revision: 1 }, { id: "a", revision: 3 }], next_cursor: "more" };
  const fetcher = vi.fn(async () => Response.json(ordered));
  vi.stubGlobal("fetch", fetcher);
  expect(await loadLessonPlans("Tomorrow")).toEqual(ordered);
  expect(await loadOpenTasks()).toEqual(ordered);
  expect(fetcher.mock.calls).toEqual([
    expect.arrayContaining(["/api/v1/lessons?status=planned&limit=5&day=tomorrow"]),
    expect.arrayContaining(["/api/v1/tasks?view=open&limit=5"]),
  ]);
});
