/**
 * Ask a question page (spec 4 F10, FR-301 to FR-309, FR-325).
 *
 * The marketer types a question; the AI service reads it into a structured question and
 * Analytics computes the answer. The reading panel shows what was asked as dropdowns, and
 * changing a dropdown asks Analytics directly through `/api/query`, with no AI call. Every
 * number comes from the gateway; the page only formats it. Sample-question buttons and the
 * "Browse questions" dropdown (both lists served by Analytics) fill the question box and ask it
 * straight away. The options and the AI status load separately, so the dropdowns keep working
 * when the AI service is down.
 *
 * The controls stay on the page; the answer (reading sentence, notes, table, chart, or what the
 * AI said instead) opens in a side panel on the right, the same panel as "AI takeaways". It opens
 * on Ask, a picked question or a dropdown change, updates while open, and the "Answer" button in
 * the header reopens it after it is closed.
 *
 * One message can hold up to three questions (FR-302a). The AI service then returns the first
 * question's result with the others in `parts`; the panel shows each question as a heading with
 * its own answer. The dropdowns follow the first question only.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";

import { ApiError, apiGet, apiPost, getAiStatus } from "../api/client";
import type { components } from "../api/types";
import AiLabel from "../components/AiLabel";
import ConfidenceBadge, { CONFIDENCE_EXPLANATION } from "../components/ConfidenceBadge";
import PageStates from "../components/PageStates";
import SidePanel from "../components/SidePanel";
import useElementWidth from "../components/useElementWidth";
import PageHeader from "../components/PageHeader";
import { formatByKind, formatCount, formatMoney } from "../format";

type QueryOptions = components["schemas"]["QueryOptions"];
type QueryAnswer = components["schemas"]["QueryAnswer"];
type QuestionResult = components["schemas"]["QuestionResult"];
type StructuredQuestion = components["schemas"]["StructuredQuestion"];
type Filters = components["schemas"]["Filters"];
type Figure = components["schemas"]["Figure"];
type AiStatus = components["schemas"]["AiStatus"];

/** Longest question the AI service accepts (FR-301). */
export const MAX_QUESTION = 500;
/** Shown in place of the question box when no key is set. */
export const QUESTIONS_OFF = "AI questions are off. Add a Claude key to turn them on.";
/** Shown in place of the question box when the $250 cap is reached. */
export const CAP_MESSAGE = "AI spend has reached the $250 cap. Nothing else will be sent.";
/** Added to the notes when the AI read a question as counting every version of a call. */
export const LATEST_ONLY_NOTE = "Counted the latest version of each call.";

/** Shown in the panel when the message held several questions. */
export const DROPDOWNS_FIRST_ONLY = "The dropdowns change the answer to the first question only.";

/** Chart width used where the panel can't be measured (tests); in the browser it fills the panel. */
const FALLBACK_CHART_WIDTH = 360;
const BAR_HEIGHT = 32;
const BAR_COLOR = "#2563eb";

/** Dropdown key for a filter the AI read with several values (shown as "A + B"; kept as is). */
const SEVERAL = "__several__";

/** Filter fields shown as single-choice dropdowns in the reading panel. */
const FILTER_FIELDS: { field: keyof Filters & keyof QueryOptions; label: string }[] = [
  { field: "campaigns", label: "Campaign" },
  { field: "channels", label: "Channel" },
  { field: "locations", label: "Location" },
  { field: "agent_types", label: "Agent type" },
  { field: "outcomes", label: "Outcome" },
];

/** Choices for the Answered filter; the key maps to Filters.answered (null = both). */
const ANSWERED_CHOICES = [
  { key: "", label: "Any" },
  { key: "yes", label: "Answered" },
  { key: "no", label: "Not answered" },
];

/** The reading panel's state: a structured question, or no metric picked yet. */
interface Panel {
  metric: string;
  group_by: string;
  sort: string;
  filters: Filters;
  /** Top-N limit the AI read ("top 3 …"); kept for later dropdown changes. */
  limit: number | null;
}

const EMPTY_PANEL: Panel = { metric: "", group_by: "none", sort: "highest", filters: {}, limit: null };

/**
 * Turn the panel into the StructuredQuestion Analytics expects. Every answer counts the latest
 * version of each call (the version switch was removed on 2026-12-30).
 * @param panel - The reading panel state.
 * @returns The structured question.
 */
function toStructured(panel: Panel): StructuredQuestion {
  return {
    metric: panel.metric as StructuredQuestion["metric"],
    group_by: panel.group_by as StructuredQuestion["group_by"],
    sort: panel.sort as StructuredQuestion["sort"],
    filters: panel.filters,
    version_mode: "latest",
    limit: panel.limit,
    notes: [],
  };
}

/**
 * Ask page: question box, reading panel, answer table and chart.
 * @returns The page.
 */
export default function AskPage() {
  const [options, setOptions] = useState<QueryOptions | null>(null);
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [statusError, setStatusError] = useState<ApiError | null>(null);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [question, setQuestion] = useState("");
  const [panel, setPanel] = useState<Panel>(EMPTY_PANEL);
  const [aiResult, setAiResult] = useState<QuestionResult | null>(null);
  const [shown, setShown] = useState<QueryAnswer | null>(null);
  const [fromAi, setFromAi] = useState(false);
  const [busy, setBusy] = useState<"" | "reading" | "computing">("");
  const [error, setError] = useState<ApiError | null>(null);
  const [answerOpen, setAnswerOpen] = useState(false);
  const retry = useRef<() => void>(() => {});
  const toggleRef = useRef<HTMLButtonElement>(null);

  /** Load the dropdown options from Analytics; without them the page can't answer anything. */
  const load = useCallback(() => {
    setLoadError(null);
    setOptions(null);
    apiGet<QueryOptions>("/api/query/options")
      .then(setOptions)
      .catch((err: ApiError) => setLoadError(err));
  }, []);

  /** Load the AI status on its own, so an AI outage only affects the question box. */
  const loadStatus = useCallback(() => {
    setStatusError(null);
    getAiStatus()
      .then(setStatus)
      .catch((err: ApiError) => setStatusError(err));
  }, []);

  useEffect(load, [load]);
  useEffect(loadStatus, [loadStatus]);

  /** Ask Analytics for an answer to the panel's question, with no AI call. */
  const runQuery = useCallback((next: Panel) => {
    if (!next.metric) return;
    retry.current = () => runQuery(next);
    setAnswerOpen(true);
    setBusy("computing");
    setError(null);
    setAiResult(null);
    setFromAi(false);
    apiPost<QueryAnswer>("/api/query", toStructured(next))
      .then((answer) => setShown(answer))
      .catch((err: ApiError) => { setShown(null); setError(err); })
      .finally(() => setBusy(""));
  }, []);

  /** Send the typed question to the AI service, counting the latest version of each call. */
  const askAi = useCallback((text: string) => {
    retry.current = () => askAi(text);
    setAnswerOpen(true);
    setBusy("reading");
    setError(null);
    setShown(null);
    setAiResult(null);
    apiPost<QuestionResult>("/api/ai/questions", { question: text, version_mode: "latest" })
      .then((res) => {
        setAiResult(res);
        setFromAi(true);
        const answer = res.answer as QueryAnswer | null | undefined;
        if (res.status === "answered" && answer) {
          const s = answer.question;
          const next: Panel = {
            metric: s.metric, group_by: s.group_by, sort: s.sort, filters: s.filters ?? {},
            limit: s.limit ?? null,
          };
          setPanel(next);
          if (s.version_mode === "latest") {
            setShown(answer);
            return undefined;
          }
          // The AI read "every version": work the same question out again for the latest
          // version of each call (Analytics only, no AI cost) and say so in the notes.
          setBusy("computing");
          return apiPost<QueryAnswer>("/api/query", toStructured(next))
            .then((latest) => setShown({ ...latest, notes: [LATEST_ONLY_NOTE, ...(latest.notes ?? [])] }));
        }
        return undefined;
      })
      .catch((err: ApiError) => setError(err))
      .finally(() => setBusy(""));
  }, []);

  /** Change one panel field and re-ask Analytics. */
  const change = (patch: Partial<Panel>) => {
    const next = { ...panel, ...patch };
    setPanel(next);
    runQuery(next);
  };

  if (!options) {
    return (
      <div>
        <h2>Ask a question</h2>
        <PageStates loading={!loadError} error={loadError} onRetry={load} />
      </div>
    );
  }

  const blocked = !status ? null : !status.ai_enabled ? QUESTIONS_OFF : status.cap_reached ? CAP_MESSAGE : null;
  // No status yet (loading or unreachable): the question box waits, the dropdowns still work.
  const closed = blocked !== null || !status;
  const text = question.trim();
  /** Put a ready-made question in the box and ask it. */
  const askPreset = (preset: string) => {
    setQuestion(preset);
    askAi(preset);
  };
  /** Close the answer panel and give focus to the header button that reopens it. */
  const closeAnswer = () => {
    setAnswerOpen(false);
    toggleRef.current?.focus();
  };
  // Something to show in the panel: an answer, what the AI said instead, an error, or a request.
  const hasAnswer = Boolean(shown || aiResult || error || busy);
  // Extra questions from the same message; shown only while the AI's result is on screen.
  const parts = fromAi && busy === "" ? aiResult?.parts ?? [] : [];
  return (
    <div>
      <PageHeader title="Ask a question">
        <div className="header-controls">
          {hasAnswer && (
            <button
              ref={toggleRef}
              type="button"
              className="ai-toggle answer-toggle"
              aria-expanded={answerOpen}
              aria-controls="ask-answer-panel"
              onClick={() => (answerOpen ? closeAnswer() : setAnswerOpen(true))}
            >
              Answer
            </button>
          )}
        </div>
      </PageHeader>
      <QuestionBox
        value={question}
        onChange={setQuestion}
        onAsk={() => askAi(text)}
        disabled={closed}
        canAsk={!closed && text.length > 0 && busy === ""}
      />
      <QuestionPicker
        quick={options.quick_questions}
        groups={options.question_groups}
        onPick={askPreset}
        disabled={closed || busy !== ""}
      />
      {statusError && <PageStates loading={false} error={statusError} onRetry={loadStatus} />}
      {blocked && <p role="status" style={{ background: "#fef3c7", padding: 8, borderRadius: 4 }}>{blocked}</p>}
      <ReadingPanel options={options} panel={panel} onChange={change} />
      {answerOpen && hasAnswer && (
        <SidePanel
          id="ask-answer-panel"
          label="Answer panel"
          title="Answer"
          closeLabel="Close answer"
          note="Numbers worked out from your call data. Change the dropdowns on the page to update this answer."
          onClose={closeAnswer}
          focusOnOpen={false}
        >
          {busy === "reading" && <p className="side-panel-message" role="status">Reading your question…</p>}
          {busy === "computing" && <p className="side-panel-message" role="status">Working out the answer…</p>}
          <PageStates loading={false} error={error} onRetry={() => retry.current()} />
          {parts.length > 0 && (
            <>
              <p className="side-panel-message" style={captionStyle}>{DROPDOWNS_FIRST_ONLY}</p>
              <h4 className="answer-question">{aiResult?.question}</h4>
            </>
          )}
          {aiResult && aiResult.status !== "answered" && <AiOutcome result={aiResult} />}
          {shown && <Answer answer={shown} aiNotes={fromAi ? aiResult?.notes ?? [] : []} fromAi={fromAi} />}
          {parts.map((part, index) => (
            <section key={`${index}-${part.question}`} aria-label={`Question ${index + 2}`}>
              <h4 className="answer-question">{part.question}</h4>
              {part.status === "answered" && part.answer
                ? <PartAnswer part={part} />
                : <AiOutcome result={part} />}
            </section>
          ))}
        </SidePanel>
      )}
    </div>
  );
}

/** Props for the question box. */
interface QuestionBoxProps {
  value: string;
  onChange: (value: string) => void;
  onAsk: () => void;
  disabled: boolean;
  canAsk: boolean;
}

/**
 * Text box (1–500 characters) with a counter and the Ask button.
 * @param props - Value, handlers and state.
 * @returns The form.
 */
function QuestionBox({ value, onChange, onAsk, disabled, canAsk }: QuestionBoxProps) {
  return (
    <form
      onSubmit={(event) => { event.preventDefault(); if (canAsk) onAsk(); }}
      style={{ marginBottom: 12 }}
    >
      <label htmlFor="ask-question" style={{ display: "block", fontWeight: 600 }}>Your question</label>
      <textarea
        id="ask-question"
        value={value}
        maxLength={MAX_QUESTION}
        rows={3}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        style={{ width: "100%", boxSizing: "border-box" }}
      />
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ color: "#555", fontSize: 12 }}>{`${value.length} / ${MAX_QUESTION}`}</span>
        <button type="submit" className="primary" disabled={!canAsk}>Ask</button>
      </div>
    </form>
  );
}

/** Props for the ready-made questions. */
interface QuestionPickerProps {
  /** Questions shown as one-click buttons. */
  quick: string[];
  /** Every ready-made question by topic, for the "Browse questions" dropdown. */
  groups: QueryOptions["question_groups"];
  /** Called with the picked question; the page fills the box and asks it. */
  onPick: (question: string) => void;
  /** True while questions are off, at the cap, or a question is being answered. */
  disabled: boolean;
}

/**
 * One-click sample questions and a "Browse questions" dropdown of every ready-made question,
 * grouped by topic. Picking either asks the question straight away.
 * @param props - The quick questions, topic groups, pick handler and disabled state.
 * @returns The picker.
 */
function QuestionPicker({ quick, groups, onPick, disabled }: QuestionPickerProps) {
  return (
    <div className="question-picker">
      <div role="group" aria-label="Sample questions" className="question-chips">
        <span className="question-chips-label">Try:</span>
        {quick.map((q) => (
          <button key={q} type="button" className="question-chip" disabled={disabled} onClick={() => onPick(q)}>
            {q}
          </button>
        ))}
      </div>
      <label className="question-browse">
        <span>Browse questions</span>
        <select
          value=""
          disabled={disabled}
          onChange={(event) => { if (event.target.value) onPick(event.target.value); }}
        >
          <option value="">Pick a question to ask…</option>
          {groups.map((g) => (
            <optgroup key={g.topic} label={g.topic}>
              {g.questions.map((q) => <option key={q} value={q}>{q}</option>)}
            </optgroup>
          ))}
        </select>
      </label>
    </div>
  );
}

/** Props for the reading panel. */
interface ReadingPanelProps {
  options: QueryOptions;
  panel: Panel;
  onChange: (patch: Partial<Panel>) => void;
}

/**
 * Dropdowns showing the question being answered. Changing one re-asks Analytics directly.
 * @param props - Options, current panel and change handler.
 * @returns The panel.
 */
function ReadingPanel({ options, panel, onChange }: ReadingPanelProps) {
  const setFilter = (field: keyof Filters, value: string) => {
    if (value === SEVERAL) return;
    onChange({ filters: { ...panel.filters, [field]: value ? [value] : [] } });
  };
  const setDate = (field: "date_from" | "date_to", value: string) =>
    onChange({ filters: { ...panel.filters, [field]: value || null } });
  const setAnswered = (value: string) =>
    onChange({ filters: { ...panel.filters, answered: value === "" ? null : value === "yes" } });
  const answered = panel.filters.answered;
  return (
    <fieldset style={{ border: "1px solid var(--line)", borderRadius: 8, padding: 12, marginBottom: 16 }}>
      <legend>What's being answered</legend>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        <Select id="ask-metric" label="Metric" value={panel.metric}
          onChange={(v) => onChange({ metric: v })}
          choices={[{ key: "", label: "Pick a metric" }, ...options.metrics]} />
        <Select id="ask-group" label="Group by" value={panel.group_by}
          onChange={(v) => onChange({ group_by: v })} choices={options.groupings} />
        <Select id="ask-sort" label="Sort" value={panel.sort} onChange={(v) => onChange({ sort: v })}
          choices={[{ key: "highest", label: "Highest first" }, { key: "lowest", label: "Lowest first" }]} />
        {FILTER_FIELDS.map(({ field, label }) => {
          const all = options[field] as { key: string; label: string }[];
          const values = (panel.filters[field] as string[] | undefined) ?? [];
          // The AI can read several values for one filter; show them all rather than only the first.
          const several = values.length > 1
            ? [{ key: SEVERAL, label: values.map((v) => all.find((o) => o.key === v)?.label ?? v).join(" + ") }]
            : [];
          return (
            <Select key={field} id={`ask-${field}`} label={label}
              value={values.length > 1 ? SEVERAL : values[0] ?? ""}
              onChange={(v) => setFilter(field, v)}
              choices={[{ key: "", label: "Any" }, ...several, ...all]} />
          );
        })}
        <Select id="ask-answered" label="Answered"
          value={answered === true ? "yes" : answered === false ? "no" : ""}
          onChange={setAnswered} choices={ANSWERED_CHOICES} />
        <DateInput id="ask-from" label="From" value={panel.filters.date_from ?? ""}
          onChange={(v) => setDate("date_from", v)} range={options.data_range} />
        <DateInput id="ask-to" label="To" value={panel.filters.date_to ?? ""}
          onChange={(v) => setDate("date_to", v)} range={options.data_range} />
      </div>
    </fieldset>
  );
}

/** Props for a labelled select. */
interface SelectProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  choices: { key: string; label: string }[];
}

/**
 * A labelled dropdown.
 * @param props - Id, label, value, handler and choices.
 * @returns The control.
 */
function Select({ id, label, value, onChange, choices }: SelectProps) {
  return (
    <span>
      <label htmlFor={id} style={{ display: "block", fontSize: 13 }}>{label}</label>
      <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
        {choices.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
      </select>
    </span>
  );
}

/** Props for a labelled date input. */
interface DateInputProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  range?: components["schemas"]["DateRange"] | null;
}

/**
 * A labelled date picker limited to the data's date range.
 * @param props - Id, label, value, handler and range.
 * @returns The control.
 */
function DateInput({ id, label, value, onChange, range }: DateInputProps) {
  return (
    <span>
      <label htmlFor={id} style={{ display: "block", fontSize: 13 }}>{label}</label>
      <input id={id} type="date" value={value} min={range?.start} max={range?.end}
        onChange={(event) => onChange(event.target.value)} />
    </span>
  );
}

/**
 * What the AI said when it didn't produce an answer: unsupported, unknown names or unreadable.
 * @param props - The AI result.
 * @returns The message block.
 */
function AiOutcome({ result }: { result: QuestionResult }) {
  return (
    <section aria-label="AI reading" className="side-panel-message">
      <p style={{ marginTop: 0 }}>{result.message}<AiLabel /></p>
      {result.status === "unsupported" && (result.examples ?? []).length > 0 && (
        <>
          <p style={{ marginBottom: 4 }}>Questions I can answer:</p>
          <ul style={{ marginTop: 0 }}>{result.examples?.map((e) => <li key={e}>{e}</li>)}</ul>
        </>
      )}
      {result.status === "unknown_names" && (
        <ul>
          {(result.unknown_names ?? []).map((u) => (
            <li key={`${u.field}-${u.name}`}>
              {`"${u.name}" isn't in the data. `}
              {u.suggestions && u.suggestions.length > 0
                ? `Did you mean: ${u.suggestions.join(", ")}?`
                : "No close match."}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/**
 * The answer to a 2nd or 3rd question in the message. When the AI read it as counting every
 * version of a call, it is worked out again for the latest version (Analytics only, no AI cost),
 * as the first question is.
 * @param props - The part's result.
 * @returns The answer, or the loading or error state.
 */
function PartAnswer({ part }: { part: QuestionResult }) {
  const given = part.answer as QueryAnswer;
  const latest = given.question.version_mode === "latest";
  const [answer, setAnswer] = useState<QueryAnswer | null>(latest ? given : null);
  const [error, setError] = useState<ApiError | null>(null);
  const load = useCallback(() => {
    if (latest) return;
    setError(null);
    apiPost<QueryAnswer>("/api/query", { ...given.question, version_mode: "latest" })
      .then((res) => setAnswer({ ...res, notes: [LATEST_ONLY_NOTE, ...(res.notes ?? [])] }))
      .catch((err: ApiError) => setError(err));
  }, [given, latest]);
  useEffect(load, [load]);
  if (error) return <PageStates loading={false} error={error} onRetry={load} />;
  if (!answer) return <p className="side-panel-message" role="status">Working out the answer…</p>;
  return <Answer answer={answer} aiNotes={part.notes ?? []} fromAi />;
}

/** Props for the answer. */
interface AnswerProps {
  answer: QueryAnswer;
  aiNotes: string[];
  fromAi: boolean;
}

/**
 * Reading sentence, notes, answer table and (when grouped) a bar chart.
 * @param props - The answer and the AI's notes.
 * @returns The answer section.
 */
function Answer({ answer, aiNotes, fromAi }: AnswerProps) {
  const grouped = answer.question.group_by !== "none";
  const notes = [...aiNotes, ...(answer.notes ?? [])];
  return (
    <section aria-label="Answer section">
      <p style={{ fontWeight: 600, marginTop: 0 }}>
        <span>{answer.reading}</span>
        {fromAi && <AiLabel />}
      </p>
      {notes.length > 0 && (
        <ul style={{ color: "#555", fontSize: 13 }}>{notes.map((n) => <li key={n}>{n}</li>)}</ul>
      )}
      {!answer.has_rows && <p>{answer.empty_message}</p>}
      {answer.has_rows && (
        <>
          <AnswerTable answer={answer} />
          <p style={{ color: "#555", fontSize: 13 }}>{CONFIDENCE_EXPLANATION}</p>
          {grouped && <AnswerChart answer={answer} />}
        </>
      )}
    </section>
  );
}

/**
 * Caption under a value: "20 of 40 answered calls" for rates, "$500.00 ÷ 12 leads" otherwise.
 * @param value - The figure.
 * @param kind - The metric kind.
 * @returns The caption, or null when the figure has no parts.
 */
function caption(value: Figure, kind: string): string | null {
  if (value.numerator === null || value.numerator === undefined
    || value.denominator === null || value.denominator === undefined) return null;
  const label = value.denominator_label ?? "";
  if (kind === "percent") return `${formatCount(value.numerator)} of ${formatCount(value.denominator)} ${label}`.trim();
  const top = kind === "seconds" ? formatByKind(value.numerator, "seconds") : formatMoney(value.numerator);
  const bottom = label === "spend" ? formatMoney(value.denominator) : `${formatCount(value.denominator)} ${label}`;
  return `${top} ÷ ${bottom}`.trim();
}

/**
 * The answer rows: group, value, caption and confidence badge, or a dash with its note.
 * @param props - The answer.
 * @returns The table.
 */
function AnswerTable({ answer }: { answer: QueryAnswer }) {
  const groupLabel = answer.question.group_by === "none" ? "" : "Group";
  return (
    <table aria-label="Answer" style={{ borderCollapse: "collapse", width: "100%", marginBottom: 8 }}>
      <thead>
        <tr>
          <th style={cellStyle}>{groupLabel}</th>
          <th style={cellStyle}>{answer.metric_label}</th>
        </tr>
      </thead>
      <tbody>
        {answer.rows.map((row) => {
          const empty = row.value.value === null || row.value.value === undefined;
          const text = caption(row.value, answer.metric_kind);
          return (
            <tr key={row.key}>
              <td style={cellStyle}>{row.label}</td>
              <td style={cellStyle}>
                <span>{formatByKind(row.value.value, answer.metric_kind)}</span>
                {!empty && <ConfidenceBadge confidence={row.value.confidence} />}
                {empty && row.value.note && <div style={captionStyle}>{row.value.note}</div>}
                {!empty && text && <div style={captionStyle}>{text}</div>}
                {!empty && row.value.note && <div style={captionStyle}>{row.value.note}</div>}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/**
 * Horizontal bar chart of the rows that have a value, in table order.
 * @param props - The answer.
 * @returns The chart.
 */
function AnswerChart({ answer }: { answer: QueryAnswer }) {
  const bars = answer.rows
    .filter((r) => r.value.value !== null && r.value.value !== undefined)
    .map((r) => ({ label: r.label, value: r.value.value as number }));
  const [boxRef, width] = useElementWidth<HTMLDivElement>(FALLBACK_CHART_WIDTH);
  // The box is always there, so its width is known even when an earlier answer had no bars.
  return (
    <div ref={boxRef} className="chart-box">
      {bars.length > 0 && <BarChart width={width} height={80 + bars.length * BAR_HEIGHT} data={bars}
        layout="vertical" margin={{ left: 4, right: 16 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis type="number" tickFormatter={(v: number) => formatByKind(v, answer.metric_kind)} />
        <YAxis type="category" dataKey="label" width={120} />
        <Tooltip formatter={(v) => formatByKind(Number(v), answer.metric_kind)} />
        <Bar dataKey="value" name={answer.metric_label} fill={BAR_COLOR} />
      </BarChart>}
    </div>
  );
}

const cellStyle = {
  borderBottom: "1px solid #eee",
  padding: "4px 8px",
  textAlign: "left",
  verticalAlign: "top",
} as const;
const captionStyle = { color: "#555", fontSize: 12 } as const;
