/**
 * Plain-fetch client for the gateway, the only API the UI talks to
 * (Constitution Principle II). The UI holds no business logic: it sends requests and
 * renders whatever the gateway returns.
 */
import type { components } from "./types";

/** Base URL of the gateway, from the Vite env (default http://localhost:8000). */
export const GATEWAY_URL: string =
  (import.meta.env.VITE_GATEWAY_URL as string | undefined) ?? "http://localhost:8000";

/** Message shown when the backend cannot be reached (spec FR-020c). */
export const UNAVAILABLE_MESSAGE =
  "The dashboard can't reach the data right now. Please try again in a minute.";

/** Error raised for any failed gateway call, carrying the plain-language message. */
export class ApiError extends Error {
  /** HTTP status, or 0 when the gateway could not be reached at all. */
  readonly status: number;
  /** Optional extra data from the Problem response (e.g. missing_columns). */
  readonly details: Record<string, unknown> | null;

  /**
   * Create an API error.
   * @param status - HTTP status code, or 0 for a network failure.
   * @param message - Plain-language message to show the marketer.
   * @param details - Optional details from the Problem response.
   */
  constructor(status: number, message: string, details: Record<string, unknown> | null = null) {
    super(message);
    this.status = status;
    this.details = details;
  }

  /** True when the backend is down or too slow; the UI then offers "Try again". */
  get isUnavailable(): boolean {
    return this.status === 0 || this.status === 502;
  }
}

/**
 * Send a request to the gateway and decode the JSON answer.
 * @param path - Path on the gateway, e.g. "/api/metrics/summary".
 * @param init - Fetch options (method, body).
 * @returns The decoded JSON body.
 * @throws ApiError with the Problem message on any non-2xx answer or network failure.
 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${GATEWAY_URL}${path}`, init);
  } catch {
    throw new ApiError(0, UNAVAILABLE_MESSAGE);
  }
  if (!response.ok) {
    let message = UNAVAILABLE_MESSAGE;
    let details: Record<string, unknown> | null = null;
    try {
      const body = (await response.json()) as { message?: string; details?: Record<string, unknown> | null };
      if (body.message) message = body.message;
      details = body.details ?? null;
    } catch {
      // Body was not JSON; keep the generic message.
    }
    throw new ApiError(response.status, message, details);
  }
  return (await response.json()) as T;
}

/**
 * GET a JSON resource from the gateway.
 * @param path - Gateway path including any query string.
 * @returns The decoded JSON body.
 */
export function apiGet<T>(path: string): Promise<T> {
  return request<T>(path);
}

/**
 * POST a JSON body to the gateway and decode the JSON answer (spec 4).
 * @param path - Gateway path.
 * @param body - Body to send as JSON.
 * @returns The decoded JSON body.
 */
export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/**
 * Upload one file to the gateway as multipart form data (field name "file").
 * @param path - Gateway path including any query string.
 * @param file - The file chosen by the marketer.
 * @returns The decoded JSON body.
 */
export function apiPostFile<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return request<T>(path, { method: "POST", body: form });
}

/**
 * Fetch the Spend page data for one version mode (spec 2).
 * @param versionMode - "latest" for one version per call, "all" for every version.
 * @returns The spend view as the gateway returns it.
 */
export function getSpend(
  versionMode: components["schemas"]["VersionMode"],
): Promise<components["schemas"]["SpendView"]> {
  return apiGet<components["schemas"]["SpendView"]>(`/api/metrics/spend?version_mode=${versionMode}`);
}

/**
 * Fetch the Agents page data for one version mode (spec 3).
 * @param versionMode - "latest" for one version per call, "all" for every version.
 * @returns The agents view as the gateway returns it.
 */
export function getAgents(
  versionMode: components["schemas"]["VersionMode"],
): Promise<components["schemas"]["AgentsView"]> {
  return apiGet<components["schemas"]["AgentsView"]>(`/api/metrics/agents?version_mode=${versionMode}`);
}

/**
 * Fetch the Paths page data (spec 3).
 * @param versionMode - "latest" for one version per call, "all" for every version.
 * @param agentType - "all", "human" or "ai" agents' calls.
 * @returns The paths view as the gateway returns it.
 */
export function getPaths(
  versionMode: components["schemas"]["VersionMode"],
  agentType: components["schemas"]["AgentTypeFilter"],
): Promise<components["schemas"]["PathsView"]> {
  return apiGet<components["schemas"]["PathsView"]>(
    `/api/metrics/paths?version_mode=${versionMode}&agent_type=${agentType}`,
  );
}

/**
 * Fetch the Scoring page data for one version mode (spec 3).
 * @param versionMode - "latest" for one version per call, "all" for every version.
 * @returns The scoring view, including the AI judge section.
 */
export function getScoring(
  versionMode: components["schemas"]["VersionMode"],
): Promise<components["schemas"]["ScoringView"]> {
  return apiGet<components["schemas"]["ScoringView"]>(`/api/metrics/scoring?version_mode=${versionMode}`);
}

/**
 * Fetch whether AI is on and how much the judge has spent (spec 3). Never includes the key.
 * @returns The AI status.
 */
export function getAiStatus(): Promise<components["schemas"]["AiStatus"]> {
  return apiGet<components["schemas"]["AiStatus"]>("/api/ai/status");
}

/**
 * Run the AI judge on the sample (spec 3). Calls already judged are skipped at no cost.
 * @returns The run result.
 */
export function runJudge(): Promise<components["schemas"]["JudgeRunResult"]> {
  return request<components["schemas"]["JudgeRunResult"]>("/api/ai/judge-runs", { method: "POST" });
}

/**
 * Fetch the AI spend report (spec 4 F11). Works with no key.
 * @returns The spend report.
 */
export function getAiSpend(): Promise<components["schemas"]["SpendReport"]> {
  return apiGet<components["schemas"]["SpendReport"]>("/api/ai/spend");
}

/**
 * Fetch the AI spend report as markdown text, for the "Download report" button (spec 4 F11).
 * @returns The markdown.
 * @throws ApiError when the gateway or the AI service can't be reached.
 */
export async function getAiSpendMarkdown(): Promise<string> {
  let response: Response;
  try {
    response = await fetch(`${GATEWAY_URL}/api/ai/spend/report.md`);
  } catch {
    throw new ApiError(0, UNAVAILABLE_MESSAGE);
  }
  if (!response.ok) throw new ApiError(response.status, UNAVAILABLE_MESSAGE);
  return response.text();
}
