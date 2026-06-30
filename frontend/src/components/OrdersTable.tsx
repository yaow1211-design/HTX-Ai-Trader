import { formatNumber } from "../lib/format";
import type { ExecutionLog } from "../types";

interface Props {
  logs: ExecutionLog[];
  executionSource: string;
}

function isHtxPaperExecution(executionSource: string): boolean {
  return executionSource.startsWith("htx_paper:");
}

export function OrdersTable({ logs, executionSource }: Props) {
  const usingHtxPaperExecution = isHtxPaperExecution(executionSource);
  const heading = usingHtxPaperExecution ? "HTX paper execution" : "Local preview execution";
  const subline = usingHtxPaperExecution
    ? "No real HTX order was sent"
    : "No real HTX order was sent. Local preview only because backend HTX paper execution was unavailable.";
  const emptyMessage = usingHtxPaperExecution
    ? "No HTX paper execution logs"
    : "No local preview execution logs. No real HTX order was sent.";

  return (
    <section className="table-section">
      <div className="panel-head">
        <h2>{heading}</h2>
        <span className="mono-chip">{logs.length} logs</span>
      </div>
      <p className="subline">{subline}</p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Event</th>
              <th>Status</th>
              <th>Price</th>
              <th>Qty</th>
            </tr>
          </thead>
          <tbody>
            {logs.length === 0 ? (
              <tr>
                <td colSpan={5} className="empty-cell">{emptyMessage}</td>
              </tr>
            ) : (
              logs.map((log, i) => (
                <tr key={i}>
                  <td>{log.timestamp}</td>
                  <td>{log.event}</td>
                  <td>{log.status}</td>
                  <td>{formatNumber(log.price, 2)}</td>
                  <td>{formatNumber(log.quantity, 8)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
