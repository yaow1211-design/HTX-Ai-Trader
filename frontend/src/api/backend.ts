import type {
  BacktestResult,
  BackendProofRecord,
  ExecutionLog,
  HtxPaperExecutionResult,
  Strategy,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const text = await response.text();
  let payload: unknown = undefined;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = text;
    }
  }
  if (!response.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? String((payload as { detail?: unknown }).detail)
        : `HTTP ${response.status}`;
    throw new Error(`${path} failed: ${detail}`);
  }
  return payload as T;
}

export async function runHtxPaperExecution(
  strategy: Strategy,
  limit = 30,
): Promise<HtxPaperExecutionResult> {
  return postJson<HtxPaperExecutionResult>("/api/trade/htx-paper", { strategy, limit });
}

export async function generateBackendProof(
  strategy: Strategy,
  backtest: BacktestResult,
  executionLogs: ExecutionLog[],
  version = "v1",
): Promise<BackendProofRecord> {
  return postJson<BackendProofRecord>("/api/proof/hash", {
    strategy,
    backtest,
    executionLogs,
    version,
  });
}
