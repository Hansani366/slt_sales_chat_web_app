"use client";

import { useEffect, useState } from "react";

import { Card, ErrorNote, Page, PageTitle } from "@/components/ui";
import { api, ApiError, type ReportSummary } from "@/lib/api";
import { ddmmyyyy, usd } from "@/lib/format";

// FR-035 to FR-037. Numbers only. The sales manager does not see chat text.
export default function ReportsPage() {
  const [data, setData] = useState<ReportSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<ReportSummary>("/api/reports/summary").then(setData).catch((e: ApiError) => setError(e.message));
  }, []);

  if (!data) {
    return <Page wide>{error ? <ErrorNote message={error} /> : <p className="text-sm text-muted">Loading...</p>}</Page>;
  }

  const thisWeek = data.weeks.length - 1;
  const maxChats = Math.max(1, ...data.chats_per_user.map((u) => u.counts[thisWeek]));

  return (
    <Page wide>
      <PageTitle title="Reports" subtitle="Usage of the app by the sales team." />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <h2 className="text-sm font-semibold">Chats per user this week</h2>
          <p className="mb-3 text-xs text-muted">Week from {ddmmyyyy(data.weeks[thisWeek])}</p>
          {data.chats_per_user.length === 0 ? (
            <p className="text-sm text-muted">No users.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {data.chats_per_user.map((u) => (
                <li key={u.user} className="text-sm">
                  <div className="mb-0.5 flex justify-between gap-2">
                    <span className="truncate">{u.user}</span>
                    <span className="font-semibold">{u.counts[thisWeek]}</span>
                  </div>
                  <div className="h-2.5 rounded-full bg-brand-soft">
                    <div className="h-2.5 rounded-full bg-brand" style={{ width: `${(u.counts[thisWeek] / maxChats) * 100}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          )}
          <WeeksTable data={data} />
        </Card>

        <Card>
          <h2 className="text-sm font-semibold">LLM cost per day (last 30 days)</h2>
          <p className="mb-3 text-xs text-muted">
            Today: <strong>{usd(data.cost_today_usd)}</strong>
            {data.daily_limit_usd > 0 && <> of the daily limit {usd(data.daily_limit_usd)}</>}
          </p>
          <CostChart days={data.cost_per_day} />
        </Card>

        <Card className="lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold">Most used product documents (last 8 weeks)</h2>
          {data.top_products.length === 0 ? (
            <p className="text-sm text-muted">No answers yet.</p>
          ) : (
            <ol className="flex flex-col gap-1.5 text-sm">
              {data.top_products.map((p, i) => (
                <li key={p.title} className="flex justify-between gap-3">
                  <span className="truncate">
                    {i + 1}. {p.title}
                  </span>
                  <span className="shrink-0 text-muted">{p.answers} answers</span>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </Page>
  );
}

function WeeksTable({ data }: { data: ReportSummary }) {
  return (
    <details className="mt-4 text-xs">
      <summary className="cursor-pointer font-medium">Last 8 weeks</summary>
      <div className="mt-2 overflow-x-auto">
        <table className="text-left">
          <thead className="text-muted">
            <tr>
              <th className="py-1 pr-3 font-medium">User</th>
              {data.weeks.map((w) => (
                <th key={w} className="whitespace-nowrap py-1 pr-2 font-medium">
                  {ddmmyyyy(w).slice(0, 5)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.chats_per_user.map((u) => (
              <tr key={u.user} className="border-t border-line">
                <td className="whitespace-nowrap py-1 pr-3">{u.user}</td>
                {u.counts.map((c, i) => (
                  <td key={i} className="py-1 pr-2 text-center">
                    {c}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function CostChart({ days }: { days: ReportSummary["cost_per_day"] }) {
  if (days.length === 0) return <p className="text-sm text-muted">No LLM cost recorded yet.</p>;
  const width = 600;
  const height = 180;
  const pad = 24;
  const max = Math.max(...days.map((d) => d.cost_usd), 0.0001);
  const x = (i: number) => (days.length === 1 ? width / 2 : pad + (i * (width - 2 * pad)) / (days.length - 1));
  const y = (v: number) => height - pad - (v / max) * (height - 2 * pad);
  const points = days.map((d, i) => `${x(i)},${y(d.cost_usd)}`).join(" ");
  return (
    <figure>
      <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full" role="img" aria-label="LLM cost per day">
        <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} stroke="var(--line)" />
        <polyline points={points} fill="none" stroke="var(--brand)" strokeWidth="2.5" />
        {days.map((d, i) => (
          <circle key={d.date} cx={x(i)} cy={y(d.cost_usd)} r="3.5" fill="var(--accent)">
            <title>{`${ddmmyyyy(d.date)}: ${usd(d.cost_usd)} (${d.tokens_in + d.tokens_out} tokens)`}</title>
          </circle>
        ))}
        <text x={pad} y={14} fontSize="11" fill="var(--muted)">
          max {usd(max)}
        </text>
      </svg>
      <figcaption className="mt-1 flex justify-between text-xs text-muted">
        <span>{ddmmyyyy(days[0].date)}</span>
        <span>{ddmmyyyy(days[days.length - 1].date)}</span>
      </figcaption>
    </figure>
  );
}
