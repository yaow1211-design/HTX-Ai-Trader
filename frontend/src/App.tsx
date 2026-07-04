import { useCallback, useEffect, useState } from "react";
import { parseStrategy, ruleMapper } from "./lib/strategy";
import { runBacktest } from "./lib/backtest";
import { explainRisk } from "./lib/risk";
import { generateProof } from "./lib/proof";
import { generateBackendProof, runHtxPaperExecution } from "./api/backend";
import { loadLlmSettings, saveLlmSettings, tryLlm } from "./lib/llm";
import { fetchCandles, loadHbAuth, saveHbAuth } from "./api/hb";
import { presets } from "./lib/presets";
import { sampleResult } from "./lib/sample";
import { sourceTone, type Tone } from "./lib/format";
import { useHbHealth } from "./hooks/useHbHealth";
import { useBotPolling } from "./hooks/useBotPolling";
import { TopBar } from "./components/TopBar";
import { ControlPanel } from "./components/ControlPanel";
import { MetricsGrid } from "./components/MetricsGrid";
import { EquityChart } from "./components/EquityChart";
import { RiskPanel } from "./components/RiskPanel";
import { ProofPanel } from "./components/ProofPanel";
import { OrdersTable } from "./components/OrdersTable";
import { HbControllerPanel } from "./components/HbControllerPanel";
import { HbBotPanel } from "./components/HbBotPanel";
import { HbApiDebugPanel } from "./components/HbApiDebugPanel";
import type {
  BacktestResult,
  ControllerConfig,
  DemoResult,
  ExecutionLog,
  HbAuthSettings,
  Kline,
  LlmSettings,
  ProofRecord,
} from "./types";

const LEGACY_DEFAULT_EXCHANGE = "bina" + "nce";

function normalizeDemoExchange(value: unknown): string {
  const exchange = typeof value === "string" && value.trim() ? value.trim().toLowerCase() : "htx";
  return exchange === LEGACY_DEFAULT_EXCHANGE ? "htx" : exchange;
}

function normalizeControllerForDemo(controller: ControllerConfig): ControllerConfig {
  const config = { ...controller.config };
  config.exchange = normalizeDemoExchange(config.exchange);
  if ("candles_exchange" in config || controller.controllerType === "directional_trading") {
    config.candles_exchange = normalizeDemoExchange(config.candles_exchange);
  }
  return { ...controller, config };
}

function isHtxPaperExecution(executionSource: string): boolean {
  return executionSource.startsWith("htx_paper:");
}

function executionSummary(executionSource: string): string {
  return isHtxPaperExecution(executionSource)
    ? "HTX market-data backed strategy workflow"
    : "HTX market-data strategy workflow with local preview execution";
}

function executionLabel(executionSource: string): string {
  return isHtxPaperExecution(executionSource) ? "HTX paper execution" : "Local preview execution";
}

function orderSafetyLabel(executionSource: string): string {
  return isHtxPaperExecution(executionSource)
    ? "No real HTX order was sent"
    : "No real HTX order was sent. Local preview only because backend HTX paper execution was unavailable.";
}

export default function App() {
  const [strategyText, setStrategyText] = useState<string>(presets.balanced);
  const [activePreset, setActivePreset] = useState<string>("balanced");
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DemoResult | null>(null);
  const [llmSettings, setLlmSettings] = useState<LlmSettings | null>(() => loadLlmSettings());
  const [hbAuth, setHbAuth] = useState<HbAuthSettings>(() => loadHbAuth());
  const [executionSource, setExecutionSource] = useState("local_preview");
  const [statusMessages, setStatusMessages] = useState<string[]>([]);

  const hbHealth = useHbHealth();
  const bot = useBotPolling();

  const handleRunDemo = useCallback(async () => {
    setRunning(true);
    setError(null);
    setExecutionSource("local_preview");
    setStatusMessages([]);
    try {
      const strategy = parseStrategy(strategyText);
      const { controller: ruleController, warnings } = ruleMapper(strategyText);
      let controller: ControllerConfig = normalizeControllerForDemo(ruleController);

      const settings = loadLlmSettings();
      if (settings) {
        const llmController = await tryLlm(strategyText, settings);
        if (llmController) {
          controller = normalizeControllerForDemo({
            ...llmController,
            warnings: [...warnings, ...(llmController.warnings ?? [])],
            generatedBy: "llm",
          });
        } else {
          controller.warnings = [...warnings, "llm_unavailable: call_failed_or_invalid_response"];
        }
      }

      const cfg = controller.config as Record<string, unknown>;
      const exchange = normalizeDemoExchange(cfg.exchange ?? cfg.candles_exchange);
      const tradingPair = String(cfg.trading_pair ?? strategy.symbol.replace("/", "-"));
      const interval = String(cfg.candles_interval ?? strategy.timeframe);

      let klines: Kline[] = [];
      let dataSource = "local_sample";
      try {
        const fetched = await fetchCandles(exchange, tradingPair, interval, 120);
        klines = fetched.klines;
        if (klines.length >= 2) dataSource = fetched.source;
        else klines = [];
      } catch {
        klines = [];
      }

      let backtest: BacktestResult;
      let executionLogs: ExecutionLog[];
      if (klines.length >= 2) {
        backtest = runBacktest(strategy, klines, dataSource);
        executionLogs = backtest.trades.map((t) => ({
          timestamp: t.exitTime,
          event: "trade_closed",
          status: t.exitReason,
          symbol: strategy.symbol,
          price: t.exitPrice,
          quantity: t.quantity,
          message: `Local preview trade closed with net PnL ${t.netPnl}. No real HTX order was sent.`,
        }));
      } else {
        backtest = { ...sampleResult.backtest, dataSource: "local_sample_preview" };
        executionLogs = sampleResult.executionLogs;
      }

      const riskReport = explainRisk(strategy, backtest);
      let nextExecutionLogs = executionLogs;
      let nextExecutionSource = "local_preview";
      let engineName = "local_preview";
      let nextProof: ProofRecord;

      try {
        const paperResult = await runHtxPaperExecution(strategy, 30);
        nextExecutionLogs = paperResult.executionLogs;
        nextExecutionSource = `${paperResult.engine}:${paperResult.source}`;
        engineName = paperResult.engine;
      } catch (runError) {
        const message = runError instanceof Error ? runError.message : String(runError);
        setStatusMessages((current) => [
          ...current,
          `HTX paper execution unavailable, using local preview: ${message}`,
        ]);
      }

      try {
        nextProof = await generateBackendProof(strategy, backtest, nextExecutionLogs, "v1");
      } catch (proofError) {
        const message = proofError instanceof Error ? proofError.message : String(proofError);
        setStatusMessages((current) => [
          ...current,
          `Backend proof unavailable, using local proof preview: ${message}`,
        ]);
        nextProof = await generateProof(strategy, backtest, nextExecutionLogs);
      }

      setExecutionSource(nextExecutionSource);

      setResult({
        input: strategyText,
        strategy,
        market: { symbol: strategy.symbol, timeframe: strategy.timeframe, source: dataSource },
        backtest,
        risk: riskReport,
        executionLogs: nextExecutionLogs,
        proof: nextProof,
        hummingbot: controller,
        engine: { name: engineName },
        paperTradeDeployable: riskReport.executionRecommendation !== "do_not_execute_live",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setRunning(false);
    }
  }, [strategyText, hbHealth.reachable]);

  useEffect(() => {
    void handleRunDemo();
    // mount-only: preset switch should NOT auto-rerun; user clicks Run Demo explicitly
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onPresetChange = useCallback((key: string) => {
    setActivePreset(key);
    setStrategyText(presets[key] ?? presets.balanced);
  }, []);

  const onLlmSave = useCallback(
    (s: LlmSettings) => {
      saveLlmSettings(s);
      setLlmSettings(s);
    },
    [],
  );

  const onHbAuthSave = useCallback(
    (s: HbAuthSettings) => {
      saveHbAuth(s);
      setHbAuth(s);
      hbHealth.refresh();
    },
    [hbHealth],
  );

  const backtest = result?.backtest ?? null;
  const risk = result?.risk ?? null;
  const proof = result?.proof ?? null;
  const executionLogs = result?.executionLogs ?? [];
  const controller = result?.hummingbot ?? null;
  const dataSource = result?.backtest?.dataSource ?? "";
  const marketMeta = result ? `${result.strategy.symbol} · ${result.strategy.timeframe}` : "";
  const engineText = result?.engine?.name ?? "local_preview";

  const runTone: Tone = running
    ? "warn"
    : error
      ? "danger"
      : result
        ? "ok"
        : "warn";
  const runText = running
    ? "running"
    : error
      ? "failed"
      : result
        ? "complete"
        : "sample";

  const engineTone: Tone = engineText === "htx_paper" ? "ok" : "warn";

  return (
    <main className="app-shell">
      <TopBar
        hbHealth={hbHealth}
        llmSettings={llmSettings}
        hbAuth={hbAuth}
        onLlmSave={onLlmSave}
        onHbAuthSave={onHbAuthSave}
      />
      <div className="workspace-grid">
        <ControlPanel
          strategyText={strategyText}
          onStrategyTextChange={setStrategyText}
          activePreset={activePreset}
          onPresetChange={onPresetChange}
          onRun={handleRunDemo}
          running={running}
          error={error}
          strategy={result?.strategy ?? null}
          runTone={runTone}
          runText={runText}
        />
        <div className="main-panel">
          <article className="info-panel">
            <div className="panel-head tight">
              <h2>Execution Workflow</h2>
              <span className="mono-chip">{executionSource}</span>
            </div>
            <p className="risk-summary">{executionSummary(executionSource)}</p>
            <dl className="hash-list">
              <div>
                <dt>Execution</dt>
                <dd>{executionLabel(executionSource)}</dd>
              </div>
              <div>
                <dt>Order Safety</dt>
                <dd>{orderSafetyLabel(executionSource)}</dd>
              </div>
            </dl>
            {statusMessages.map((message, index) => (
              <div key={`${index}-${message}`} className="error-box">{message}</div>
            ))}
          </article>
          <MetricsGrid backtest={backtest} />
          <EquityChart
            equityCurve={backtest?.equityCurve ?? []}
            marketMeta={marketMeta}
            engineText={engineText}
            engineTone={engineTone}
            dataSource={dataSource}
            dataSourceTone={sourceTone(dataSource)}
          />
          <div className="detail-grid">
            <RiskPanel risk={risk} />
            <ProofPanel proof={proof} />
          </div>
          <OrdersTable logs={executionLogs} executionSource={executionSource} />
          <HbControllerPanel controller={controller} hbReachable={hbHealth.reachable} />
          <HbBotPanel bot={bot} controller={controller} hbReachable={hbHealth.reachable} />
          <HbApiDebugPanel />
        </div>
      </div>
    </main>
  );
}
