/**
 * "AI takeaways" side panel for the Dashboard, Spend, Agents, Paths and Scoring pages
 * (spec 4 F12, FR-314 to FR-317).
 *
 * A button in the page header opens a panel on the right of the screen. The UI sends only the
 * page name, version mode and (on Paths) the agent filter; the AI service fetches the page's
 * figures itself and checks every figure the AI cites. Shows 3 to 5 takeaways, each with its
 * next step and the figures it is based on, under the AI-written label. The panel keeps its
 * takeaways while closed, and asks for the AI status each time it opens, so the key and cap
 * messages are current.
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

/** Shown in place of the button when no key is set. */
export const TAKEAWAYS_OFF = "AI takeaways are off. Add a Claude key to turn them on.";
/** Shown in place of the button when the $250 cap is reached. */
export const TAKEAWAYS_CAP = "AI spend has reached the $250 cap. Nothing else will be sent.";
/** Shown while the page has no figures to read. */
export const TAKEAWAYS_NO_FIGURES = "There are no figures on this page yet, so there is nothing to sum up.";
/** Class put on the body while the panel is open, so the page can make room for it. */
export const PANEL_OPEN_CLASS = "side-panel-open";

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
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [result, setResult] = useState<TakeawaysResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  // Ask for the AI status each time the panel opens, so key and cap messages are current.
  useEffect(() => {
    if (!open) return;
    getAiStatus().then(setStatus).catch(() => setStatus(null));
  }, [open]);

  // Different figures (version mode, page or agent filter): clear the old takeaways.
  useEffect(() => {
    setResult(null);
    setError(null);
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
    setBusy(true);
    setError(null);
    setResult(null);
    const body: Record<string, string> = { page, version_mode: versionMode };
    if (page === "paths") body.agent_type = agentType;
    apiPost<TakeawaysResult>("/api/ai/takeaways", body)
      .then(setResult)
      .catch((err: ApiError) => setError(err))
      .finally(() => setBusy(false));
  }, [page, versionMode, agentType]);

  const blocked = status && !status.ai_enabled ? TAKEAWAYS_OFF : status?.cap_reached ? TAKEAWAYS_CAP : null;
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
            <h3>AI takeaways</h3>
            <button ref={closeRef} type="button" className="side-panel-close" aria-label="Close AI takeaways" onClick={close}>
              ×
            </button>
          </div>
          <p className="side-panel-note">
            Next steps written by AI from the figures on this page. Every figure the AI cites is checked against the page.
          </p>
          {blocked ? <p>{blocked}</p> : !available ? <p>{TAKEAWAYS_NO_FIGURES}</p> : (
            <button type="button" className="primary" onClick={run} disabled={busy || !status}>Get AI takeaways</button>
          )}
          {busy && <p>Writing takeaways…</p>}
          {error && (
            <div role="alert" style={{ color: "#a40000" }}>
              <p>{error.message}</p>
              {error.isUnavailable && <button type="button" onClick={run}>Try again</button>}
            </div>
          )}
          {result && result.status !== "ok" && <p>{result.message}</p>}
          {result && result.status === "ok" && (
            <>
              <p className="side-panel-note">
                Written by AI from this page's figures; every figure was checked against the page.
                <AiLabel />
                {result.cached && " Saved takeaways for this data (no new AI cost)."}
              </p>
              <ul aria-label="AI takeaways" className="takeaway-list">
                {result.takeaways?.map((t) => (
                  <li key={t.statement}>
                    <div className="takeaway-statement">{t.statement}</div>
                    <div>{`Next step: ${t.next_step}`}</div>
                    <div className="takeaway-figures">
                      {t.figures.map((f) => <span key={f.label}>{`${f.label}: ${f.shown_value}`}</span>)}
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
        </aside>
      )}
    </>
  );
}
