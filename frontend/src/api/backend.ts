import type {
  BacktestResult,
  ExecutionLog,
  HtxPaperExecutionResult,
  Strategy,
  ProofRecord,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

function toBackendStrategy(strategy: Strategy) {
  return {
    symbol: strategy.symbol,
    timeframe: strategy.timeframe,
    capital: strategy.capital,
    entry: {
      type: strategy.entry.type,
      dropPercent: strategy.entry.drop_percent,
    },
    exit: {
      takeProfitPercent: strategy.exit.take_profit_percent,
      stopLossPercent: strategy.exit.stop_loss_percent,
    },
    risk: {
      maxDrawdownPercent: strategy.risk.max_drawdown_percent,
      positionSizePercent: strategy.risk.position_size_percent,
      riskLevel: strategy.risk.risk_level,
    },
    template: strategy.template,
    version: strategy.version,
  };
}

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
      typeof payload === "string"
        ? payload
        : payload && typeof payload === "object" && "detail" in payload
          ? String((payload as { detail?: unknown }).detail)
          : text || `HTTP ${response.status}`;
    throw new Error(`${path} failed: ${detail}`);
  }
  return payload as T;
}

export async function runHtxPaperExecution(
  strategy: Strategy,
  limit = 30,
): Promise<HtxPaperExecutionResult> {
  return postJson<HtxPaperExecutionResult>("/api/trade/htx-paper", { strategy: toBackendStrategy(strategy), limit });
}

export async function generateBackendProof(
  strategy: Strategy,
  backtest: BacktestResult,
  executionLogs: ExecutionLog[],
  version = "v1",
): Promise<ProofRecord> {
  return postJson<ProofRecord>("/api/proof/hash", {
    strategy: toBackendStrategy(strategy),
    backtest,
    executionLogs,
    version,
  });
}
