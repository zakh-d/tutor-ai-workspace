import { request, type Page, type RecordData } from "./api";
import { plainDateInZone } from "./zoned-time";

const statusNames: Record<string, string> = {
  todo: "To do",
  in_progress: "In progress",
};

export function formatStatus(status: unknown) {
  if (typeof status !== "string" || !status) return "";
  return statusNames[status] ?? status.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}

export function dateValue(value: unknown): Date | undefined {
  if (typeof value !== "string") return;
  const date = new Date(value);
  if (Number.isFinite(date.getTime())) return date;
}

export function describeDue(value: unknown, now = new Date(), timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone) {
  const due = dateValue(value);
  if (!due) return { text: "No due date", overdue: false };
  const overdue = due < now;
  const relative = plainDateInZone(due, timeZone) === plainDateInZone(now, timeZone)
    ? "today"
    : new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric", timeZone }).format(due);
  return { text: `${overdue ? "Overdue" : "Due"} ${relative}`, overdue };
}

export function lessonStart(lesson: RecordData) {
  if ("effective_start" in lesson) return lesson.effective_start;
  return lesson.calendar_event_id ? lesson.calendar_start : lesson.starts_at;
}

export const lessonDays = ["Today", "Tomorrow", "All"] as const;
export type LessonDay = (typeof lessonDays)[number];

export function loadLessonPlans(day: LessonDay): Promise<Page> {
  const params = new URLSearchParams({ status: "planned", limit: String(overviewPreviewLimit), day: day.toLowerCase() });
  return request<Page>(`/lessons?${params}`);
}

export function loadOpenTasks(): Promise<Page> {
  return request<Page>(`/tasks?view=open&limit=${overviewPreviewLimit}`);
}

export const overviewPreviewLimit = 5;

export function previewRecords<T>(records: T[], limit?: number): T[] {
  return limit === undefined ? records : records.slice(0, limit);
}
