/**
 * "AI takeaways" side panel for the Dashboard, Spend, Agents, Paths and Scoring pages
 * (spec 4 F12, FR-314 to FR-317).
 *
 * The "AI takeaways" button in the page header opens a panel on the right of the screen and
 * writes the takeaways straight away; there is no second button inside the panel. The UI sends
 * only the page name, version mode and (on Paths) the agent filter; the AI service fetches the
 * page's figures itself and checks every figure the AI cites. Shows 3 to 5 takeaways, each with
 * its next step and the figures it is based on, under the AI-written label.
 *
 * Every page gets the same panel: a header, one note, then one body that is always a loading
 * placeholder, a message box or the takeaway cards. The panel keeps its takeaways while closed
 * (reopening costs nothing), asks for the AI status each time it opens so the key and cap
 * messages are current, and writes new takeaways when the page's figures change while it is open.
 *
 * With no key the header button is replaced by the "off" text (FR-324). At the $250 cap the panel
 * still opens and asks for the takeaways: saved ones cost nothing and are shown under the cap
 * message; with nothing saved the service refuses and the panel shows the cap message.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, apiPost, getAiStatus } from "../api/client";
import type { components } from "../api/types";
import AiLabel from "./AiLabel";
import type { VersionMode } from "./VersionToggle";

type TakeawaysResult = components["schemas"]["TakeawaysResult"];
type AiStatus = components["schemas"]["AiStatus"];

/** Pages that offer takeaways. */
export type TakeawaysPage = "dashboard" | "spend" | "agents" | "paths" | "scoring";
/** The Paths page's agent filter. */
export type TakeawaysAgentType = "all" | "human" | "ai";

/** Shown in the panel when no key is set. */
export const TAKEAWAYS_OFF = "AI takeaways are off. Add a Claude key to turn them on.";
/** Shown in the panel when the $250 cap is reached (above saved takeaways, or alone). */
export const TAKEAWAYS_CAP = "AI spend has reached the $250 cap. Nothing else will be sent.";
/** Shown while the page has no figures to read. */
export const TAKEAWAYS_NO_FIGURES = "There are no figures on this page yet, so there is nothing to sum up.";
/** Shown while the AI writes the takeaways. */
export const TAKEAWAYS_LOADING = "Writing takeaways…";
/** Class put on the body while the panel is open, so the page can make room for it. */
export const PANEL_OPEN_CLASS = "side-panel-open";

/** The AI status for the current opening: still loading, known, or not reachable. */
type StatusState = "loading" | "failed" | AiStatus;

/** Props for the panel. */
interface AiTakeawaysProps {
  /** Which page the takeaways are for. */
  page: TakeawaysPage;
  /** The page's version mode, sent with the request. */
  versionMode: VersionMode;
  /** Paths page only: whose calls the page shows. */
  agentType?: TakeawaysAgentType;
  /** False while the page has no figures (loading, error or no data). */
  available?: boolean;
}

/**
 * The header button and the side panel it opens.
 * @param props - Page, version mode, agent filter and whether the page has figures.
 * @returns The button and, when open, the panel.
 */
export default function AiTakeaways({ page, versionMode, agentType = "all", available = true }: AiTakeawaysProps) {
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<StatusState>("loading");
  // Known before the panel opens, so the header can show the "off" text instead of the button.
  const [keyOff, setKeyOff] = useState(false);
  const [result, setResult] = useState<TakeawaysResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  // Counts requests, so an answer for figures the page no longer shows is ignored.
  const requestRef = useRef(0);

  // Ask once on mount whether a key is set; with no key the header shows the "off" text.
  useEffect(() => {
    let live = true;
    getAiStatus()
      .then((s) => live && setKeyOff(s.ai_enabled === false))
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);

  // Ask for the AI status each time the panel opens, so key and cap messages are current.
  useEffect(() => {
    if (!open) return undefined;
    let live = true;
    setStatus("loading");
    getAiStatus()
      .then((s) => live && setStatus(s))
      .catch(() => live && setStatus("failed"));
    return () => {
      live = false;
    };
  }, [open]);

  // Different figures (version mode, page or agent filter): drop the old takeaways and any
  // answer still on its way, so the panel writes new ones for what the page now shows.
  useEffect(() => {
    requestRef.current += 1;
    setResult(null);
    setError(null);
    setBusy(false);
  }, [versionMode, page, agentType]);

  // While open: make room for the panel, move focus into it, and close on Escape.
  useEffect(() => {
    if (!open) return undefined;
    document.body.classList.add(PANEL_OPEN_CLASS);
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.classList.remove(PANEL_OPEN_CLASS);
      document.removeEventListener("keydown", onKey);
    };
    // close() only sets state and moves focus, so it need not re-run this effect.
  }, [open]);

  /** Close the panel and give focus back to the header button. */
  function close() {
    setOpen(false);
    toggleRef.current?.focus();
  }

  const run = useCallback(() => {
    const id = ++requestRef.current;
    setBusy(true);
    setError(null);
    setResult(null);
    const body: Record<string, string> = { page, version_mode: versionMode };
    if (page === "paths") body.agent_type = agentType;
    apiPost<TakeawaysResult>("/api/ai/takeaways", body)
      .then((r) => id === requestRef.current && setResult(r))
      .catch((err: ApiError) => id === requestRef.current && setError(err))
      .finally(() => id === requestRef.current && setBusy(false));
  }, [page, versionMode, agentType]);

  const known = typeof status === "object" ? status : null;
  // At the cap the request still goes out: the service answers saved takeaways for free and
  // refuses (409) anything new, so only a missing key blocks the request.
  const blocked = known && !known.ai_enabled ? TAKEAWAYS_OFF : null;
  const atCap = Boolean(known?.cap_reached);
  const ready = open && status !== "loading" && !blocked && available;

  // Write takeaways as soon as the panel is open and allowed, unless it already has an answer.
  // A failed request waits for "Try again", so it is not repeated on its own.
  useEffect(() => {
    if (ready && !result && !error && !busy) run();
  }, [ready, result, error, busy, run]);

  /**
   * The panel body: the cap message when the cap is reached, then one of a message box, the
   * loading placeholder, or the cards.
   * @returns The body.
   */
  function body() {
    const capNote = atCap && !blocked && !error
      ? <p className="side-panel-message">{TAKEAWAYS_CAP}</p>
      : null;
    return <>{capNote}{content()}</>;
  }

  /**
   * One of a message box, the loading placeholder, or the cards.
   * @returns The content.
   */
  function content() {
    if (blocked) return <p className="side-panel-message">{blocked}</p>;
    if (!available) return <p className="side-panel-message">{TAKEAWAYS_NO_FIGURES}</p>;
    if (error) {
      return (
        <div role="alert" className="side-panel-message side-panel-error">
          <p>{error.message}</p>
          {/* 409 means the service refused (off or at the cap): trying again would not help. */}
          {error.status !== 409 && <button type="button" onClick={run}>Try again</button>}
        </div>
      );
    }
    if (result && result.status !== "ok") {
      return (
        <div className="side-panel-message">
          <p>{result.message}</p>
          <button type="button" onClick={run}>Try again</button>
        </div>
      );
    }
    if (result) {
      return (
        <>
          <ul aria-label="AI takeaways" className="takeaway-list">
            {result.takeaways?.map((t) => (
              <li key={t.statement} className="takeaway-card">
                <div className="takeaway-statement">{t.statement}</div>
                <div className="takeaway-next"><span>Next step:</span> {t.next_step}</div>
                <div className="takeaway-figures">
                  {t.figures.map((f) => <span key={f.label}>{`${f.label}: ${f.shown_value}`}</span>)}
                </div>
              </li>
            ))}
          </ul>
          {result.cached && <p className="side-panel-note">Saved takeaways for this data (no new AI cost).</p>}
        </>
      );
    }
    return (
      <div className="takeaway-loading" aria-busy="true">
        <p className="side-panel-note">{TAKEAWAYS_LOADING}</p>
        {[0, 1, 2].map((i) => <div key={i} className="takeaway-card takeaway-skeleton" aria-hidden="true" />)}
      </div>
    );
  }

  if (keyOff) return <span className="ai-off" role="status">{TAKEAWAYS_OFF}</span>;

  return (
    <>
      <button
        ref={toggleRef}
        type="button"
        className="ai-toggle"
        aria-expanded={open}
        aria-controls="ai-takeaways-panel"
        onClick={() => (open ? close() : setOpen(true))}
      >
        AI takeaways
      </button>
      {open && (
        <aside id="ai-takeaways-panel" className="side-panel" aria-label="AI takeaways panel">
          <div className="side-panel-head">
            <h3>AI takeaways<AiLabel /></h3>
            <button ref={closeRef} type="button" className="side-panel-close" aria-label="Close AI takeaways" onClick={close}>
              ×
            </button>
          </div>
          <p className="side-panel-note">
            Next steps written by AI from the figures on this page. Every figure the AI cites is checked against the page.
          </p>
          <div className="side-panel-body">{body()}</div>
        </aside>
      )}
    </>
  );
}
