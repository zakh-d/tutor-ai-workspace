// @vitest-environment jsdom
import { act, useState } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { LessonPicker } from "./lesson-picker";
import { TeacherTimezone } from "./time-fields";

const first = { id: "one", revision: 1, title: "Conversation", student_name: "Ada", effective_start: "2026-03-29T13:30:00Z" };
const second = { id: "two", revision: 2, title: "Conversation", student_name: "Ada", effective_start: null };

let host: HTMLDivElement;
let root: ReturnType<typeof createRoot>;

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function Harness({ initial, multiple }: { initial: string[]; multiple?: boolean }) {
  const [ids, setIds] = useState(initial);
  return <form><TeacherTimezone.Provider value="Europe/Warsaw">
    <LessonPicker label="Lesson" value={ids} onChange={setIds} multiple={multiple} />
    <output>{ids.join(",")}</output>
  </TeacherTimezone.Provider></form>;
}

const button = (selector: string) => host.querySelector<HTMLButtonElement>(selector)!;
function fetchOptions(path: string) {
  const params = new URL(path, "https://app.test").searchParams;
  return Promise.resolve(Response.json({
    items: params.has("ids") ? [first] : params.get("q") || params.has("cursor") ? [second] : [first],
    next_cursor: params.has("ids") || params.get("q") || params.has("cursor") ? null : "later",
  }));
}

it("focuses search and the first result and restores trigger focus on Escape", async () => {
  vi.stubGlobal("fetch", vi.fn(fetchOptions));
  await act(async () => root.render(<Harness initial={[]} />));
  await act(async () => button("button").click());
  const search = host.querySelector<HTMLInputElement>("input")!;
  expect(document.activeElement).toBe(search);
  await act(async () => vi.runAllTimersAsync());
  const result = button(".lesson-option");
  expect(result.textContent).toContain("Ada");
  expect(result.textContent).toContain("15:30");
  const enter = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true });
  await act(async () => search.dispatchEvent(enter));
  expect(enter.defaultPrevented).toBe(true);
  expect(document.activeElement).toBe(result);
  await act(async () => result.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
  expect(document.activeElement).toBe(button("button"));
  expect(host.querySelector("input")).toBeNull();
});

it("hydrates existing selections and preserves them across search and pagination", async () => {
  const fetcher = vi.fn(fetchOptions);
  vi.stubGlobal("fetch", fetcher);
  await act(async () => root.render(<Harness initial={[first.id]} multiple />));
  expect(host.querySelector(".selected-lessons")?.textContent).toContain("15:30");
  await act(async () => button("[aria-expanded]").click());
  await act(async () => vi.runAllTimersAsync());
  await act(async () => [...host.querySelectorAll("button")].find(node => node.textContent === "Load more lessons")!.click());
  expect([...host.querySelectorAll(".lesson-option")].map(node => node.textContent)).toEqual([
    expect.stringContaining("15:30"), expect.stringContaining("Unscheduled"),
  ]);
  const search = host.querySelector<HTMLInputElement>("input")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(search, "different");
    search.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await act(async () => vi.runAllTimersAsync());
  expect(fetcher.mock.calls.some(([url]) => url.includes("q=different"))).toBe(true);
  expect(host.querySelectorAll(".lesson-option")).toHaveLength(1);
  expect(host.querySelector("output")?.textContent).toBe(first.id);
  await act(async () => button(".lesson-option").click());
  expect(host.querySelector("output")?.textContent).toBe("one,two");
});
