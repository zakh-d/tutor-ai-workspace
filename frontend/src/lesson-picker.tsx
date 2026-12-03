import { useContext, useEffect, useId, useRef, useState } from "react";
import { request, type RecordData } from "./api";
import { RequiredMark, TeacherTimezone } from "./time-fields";
import { displayTimeValue, isDateOnly } from "./zoned-time";

export type LessonOption = RecordData & {
  title: string;
  student_name: string | null;
  effective_start: unknown;
};

type OptionsPage = { items: LessonOption[]; next_cursor: string | null };

export async function fetchSelectedLessons(ids: string[]) {
  // Requests stay bounded even for existing records with many links.
  const groups = Array.from({ length: Math.ceil(ids.length / 100) }, (_, index) => ids.slice(index * 100, (index + 1) * 100));
  const pages = await Promise.all(groups.map(group => {
    const params = new URLSearchParams({ limit: "100" });
    for (const id of group) params.append("ids", id);
    return request<OptionsPage>(`/lesson-options?${params}`);
  }));
  return pages.flatMap(page => page.items);
}

function OptionLabel({ option, zone }: { option: LessonOption; zone: string }) {
  const start = displayTimeValue(option.effective_start);
  const localStart = isDateOnly(start) ? start : start
    ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short", hourCycle: "h23", timeZone: zone }).format(new Date(start))
    : "Unscheduled";
  return <><strong>{option.title}</strong><small>{[option.student_name, localStart].filter(Boolean).join(" · ")}</small></>;
}

export function LessonPicker({ label, value, onChange, multiple = false, calendar = false, required = false, studentId }: {
  label: string;
  value: string[];
  onChange: (ids: string[], option?: LessonOption) => void;
  multiple?: boolean;
  calendar?: boolean;
  required?: boolean;
  studentId?: string;
}) {
  const zone = useContext(TeacherTimezone);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [rows, setRows] = useState<LessonOption[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [known, setKnown] = useState<Record<string, LessonOption>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; cursor?: string }>();
  const [selectionError, setSelectionError] = useState("");
  const [selectionRetry, setSelectionRetry] = useState(0);
  const trigger = useRef<HTMLButtonElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const firstOption = useRef<HTMLButtonElement>(null);
  const searchId = useId();
  const sequence = useRef(0);

  const missing = JSON.stringify(value.filter(id => !known[id]));
  useEffect(() => {
    const ids: string[] = JSON.parse(missing);
    if (!ids.length) return;
    let active = true;
    setSelectionError("");
    fetchSelectedLessons(ids).then(options => {
      if (active) remember(options);
    }).catch((failure: Error) => {
      if (active) setSelectionError(failure.message);
    });
    return () => { active = false; };
  }, [missing, selectionRetry]);

  function remember(options: LessonOption[]) {
    setKnown(previous => ({ ...previous, ...Object.fromEntries(options.map(option => [option.id, option])) }));
  }

  async function load(next?: string) {
    const version = ++sequence.current;
    setLoading(true);
    setError(undefined);
    try {
      const params = new URLSearchParams({ q: query, context: calendar ? "calendar" : "general" });
      if (studentId) params.set("student_id", studentId);
      if (next) params.set("cursor", next);
      const page = await request<OptionsPage>(`/lesson-options?${params}`);
      if (version === sequence.current) {
        setRows(previous => next ? [...previous, ...page.items] : page.items);
        setCursor(page.next_cursor);
        remember(page.items);
      }
    } catch (failure) {
      if (version === sequence.current) setError({ message: (failure as Error).message, cursor: next });
    } finally {
      if (version === sequence.current) setLoading(false);
    }
  }

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setRows([]);
    setCursor(null);
    setError(undefined);
    const timer = window.setTimeout(() => void load(), query ? 200 : 0);
    return () => { clearTimeout(timer); sequence.current += 1; };
  }, [open, query, calendar, studentId]);

  useEffect(() => {
    if (open) search.current?.focus();
  }, [open]);

  function close() {
    setOpen(false);
    trigger.current?.focus();
  }

  return <fieldset className="lesson-picker" onKeyDown={event => {
    if (event.key === "Escape" && open) {
      event.preventDefault();
      event.stopPropagation();
      close();
    }
  }}>
    <legend>{label}{required && <><RequiredMark /><span className="sr-only"> required</span></>}</legend>
    {value.length > 0 && <ul className="lesson-options selected-lessons">
      {value.map(id => <li key={id}>
        <span>{known[id] ? <OptionLabel option={known[id]} zone={zone} /> : "Selected lesson"}</span>
        <button type="button" className="text-button" aria-label={`Remove ${known[id]?.title ?? "selected lesson"}`}
          onClick={() => { onChange(value.filter(selected => selected !== id)); trigger.current?.focus(); }}>Remove</button>
      </li>)}
    </ul>}
    {selectionError && missing !== "[]" && <div><small role="alert">{selectionError}</small>{" "}
      <button type="button" className="text-button" onClick={() => setSelectionRetry(attempt => attempt + 1)}>Retry selected lessons</button></div>}
    <button ref={trigger} type="button" className="secondary" aria-expanded={open} aria-controls={open ? searchId : undefined}
      onClick={() => open ? close() : setOpen(true)}>{open ? "Hide lesson search" : !multiple && value.length ? "Change lesson" : "Choose lesson"}</button>
    {open && <div className="lesson-search" id={searchId}>
      <input ref={search} type="search" aria-label="Search lessons by title, student, or date"
        placeholder="Search title, student, or date" value={query} maxLength={500}
        onChange={event => setQuery(event.target.value)} onKeyDown={event => {
          if (event.key === "Enter" || event.key === "ArrowDown") {
            event.preventDefault();
            firstOption.current?.focus();
          }
        }} />
      {loading && <small role="status">Loading lessons…</small>}
      {error && <div><small role="alert">{error.message}</small>{" "}
        <button type="button" className="text-button" onClick={() => void load(error.cursor)}>Retry</button></div>}
      {!loading && !error && !rows.length && <small role="status">No matching lessons.</small>}
      {!!rows.length && <ul className="lesson-options">
        {rows.map((option, index) => <li key={option.id}>
          <button ref={index === 0 ? firstOption : undefined} type="button" className="lesson-option" aria-pressed={value.includes(option.id)} onClick={() => {
            const ids = multiple
              ? value.includes(option.id) ? value.filter(id => id !== option.id) : [...value, option.id]
              : [option.id];
            onChange(ids, option);
            if (!multiple) close();
          }}><OptionLabel option={option} zone={zone} /></button>
        </li>)}
      </ul>}
      {cursor && !error && <button type="button" className="secondary" disabled={loading} onClick={() => void load(cursor)}>Load more lessons</button>}
    </div>}
  </fieldset>;
}
