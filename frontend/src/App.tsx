/**
 * App shell: page title plus navigation between Dashboard, Ask a question, Spend, Agents, Paths,
 * Scoring, Call History and AI spend, with Upload data at the right end of the bar.
 */
import { useState } from "react";
import UploadPage from "./pages/UploadPage";
import DashboardPage from "./pages/DashboardPage";
import AskPage from "./pages/AskPage";
import CallHistoryPage from "./pages/CallHistoryPage";
import SpendPage from "./pages/SpendPage";
import AgentsPage from "./pages/AgentsPage";
import PathsPage from "./pages/PathsPage";
import ScoringPage from "./pages/ScoringPage";
import AiSpendPage from "./pages/AiSpendPage";

/** The pages a marketer can switch between. */
type PageKey = "upload" | "dashboard" | "ask" | "spend" | "agents" | "paths" | "scoring" | "history" | "ai-spend";

const PAGES: { key: PageKey; label: string }[] = [
  { key: "dashboard", label: "Dashboard" },
  { key: "ask", label: "Ask a question" },
  { key: "spend", label: "Spend" },
  { key: "agents", label: "Agents" },
  { key: "paths", label: "Paths" },
  { key: "scoring", label: "Scoring" },
  { key: "history", label: "Call history" },
  { key: "ai-spend", label: "AI spend" },
  { key: "upload", label: "Upload data" },
];

/**
 * Root component. Shows the navigation bar and the selected page.
 * @returns The app layout.
 */
export default function App() {
  const [page, setPage] = useState<PageKey>("upload");
  return (
    <>
      <header className="app-bar">
        <div className="app-bar-inner">
          <h1 className="app-title">
            Inbound Call <span>Performance</span>
          </h1>
          <nav aria-label="Main" className="tabs">
            {PAGES.map((p) => (
              <button
                key={p.key}
                type="button"
                aria-current={page === p.key ? "page" : undefined}
                onClick={() => setPage(p.key)}
                className={p.key === "upload" ? "tab-end" : undefined}
              >
                {p.label}
              </button>
            ))}
          </nav>
        </div>
      </header>
      <main className="app-main">
        {page === "upload" && <UploadPage />}
        {page === "dashboard" && <DashboardPage />}
        {page === "ask" && <AskPage />}
        {page === "spend" && <SpendPage />}
        {page === "agents" && <AgentsPage />}
        {page === "paths" && <PathsPage />}
        {page === "scoring" && <ScoringPage />}
        {page === "history" && <CallHistoryPage />}
        {page === "ai-spend" && <AiSpendPage />}
      </main>
    </>
  );
}
