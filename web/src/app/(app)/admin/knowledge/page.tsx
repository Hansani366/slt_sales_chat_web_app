"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { btn, Card, ErrorNote, Page, PageTitle } from "@/components/ui";
import { api, ApiError, type Downvoted, type DocumentRow, type ScrapeRun } from "@/lib/api";
import { dateTime, ddmmyyyy } from "@/lib/format";

// FR-028 to FR-034: upload, replace and remove documents. Start the website scraper. Review thumbs down answers.
export default function KnowledgePage() {
  const [docs, setDocs] = useState<DocumentRow[] | null>(null);
  const [runs, setRuns] = useState<ScrapeRun[]>([]);
  const [downvoted, setDownvoted] = useState<Downvoted[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const uploadRef = useRef<HTMLInputElement>(null);
  const replaceRef = useRef<HTMLInputElement>(null);
  const replaceId = useRef<number | null>(null);

  const load = useCallback(() => {
    api<DocumentRow[]>("/api/admin/documents").then(setDocs).catch((e: ApiError) => setError(e.message));
    api<ScrapeRun[]>("/api/admin/scrape/runs").then(setRuns).catch(() => undefined);
    api<Downvoted[]>("/api/admin/feedback/down").then(setDownvoted).catch(() => undefined);
  }, []);

  useEffect(load, [load]);

  // While a scrape runs, check its state every 5 seconds.
  const running = runs[0]?.status === "running";
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => {
      api<ScrapeRun[]>("/api/admin/scrape/runs")
        .then((r) => {
          setRuns(r);
          if (r[0]?.status !== "running") load();
        })
        .catch(() => undefined);
    }, 5000);
    return () => window.clearInterval(timer);
  }, [running, load]);

  async function sendFile(file: File, documentId: number | null) {
    const form = new FormData();
    form.append("file", file);
    setBusy(documentId === null ? "upload" : `replace-${documentId}`);
    setError(null);
    try {
      await api(documentId === null ? "/api/admin/documents" : `/api/admin/documents/${documentId}`, {
        method: documentId === null ? "POST" : "PUT",
        body: form,
      });
      load();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setBusy(null);
    }
  }

  async function remove(doc: DocumentRow) {
    if (!window.confirm(`Remove "${doc.title}"? The agent stops using it at once.`)) return;
    try {
      await api(`/api/admin/documents/${doc.id}`, { method: "DELETE" });
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  }

  async function scrape() {
    setError(null);
    try {
      const run = await api<ScrapeRun>("/api/admin/scrape", { method: "POST" });
      setRuns((r) => [run, ...r]);
    } catch (e) {
      setError((e as ApiError).message);
    }
  }

  const uploads = docs?.filter((d) => d.source_type === "upload") ?? [];
  const pages = docs?.filter((d) => d.source_type === "web") ?? [];
  const last = runs[0];

  return (
    <Page wide>
      <PageTitle title="Knowledge base" subtitle="The agent answers only from these documents and pages.">
        <div className="flex flex-wrap gap-2">
          <input
            ref={uploadRef}
            type="file"
            accept=".pdf,.txt,.md"
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) sendFile(file, null);
            }}
          />
          <input
            ref={replaceRef}
            type="file"
            accept=".pdf,.txt,.md"
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file && replaceId.current !== null) sendFile(file, replaceId.current);
            }}
          />
          <button className={btn.primary} onClick={() => uploadRef.current?.click()} disabled={busy !== null}>
            {busy === "upload" ? "Uploading..." : "Upload document"}
          </button>
          <button className={btn.secondary} onClick={scrape} disabled={running}>
            {running ? "Scraping..." : "Scrape website now"}
          </button>
        </div>
      </PageTitle>
      <ErrorNote message={error} />

      {/* FR-029 and FR-045: the report of the last run */}
      <Card className="mb-5">
        <h2 className="mb-2 text-sm font-semibold">Website scraper</h2>
        {!last ? (
          <p className="text-sm text-muted">The scraper has not run yet. It reads the SLT business pages and follows robots.txt.</p>
        ) : (
          <div className="text-sm">
            <p>
              Last run: <strong>{dateTime(last.started_at)}</strong> ·{" "}
              <span className={last.status === "failed" ? "text-danger" : last.status === "running" ? "text-warn" : "text-accent"}>
                {last.status}
              </span>
            </p>
            {last.status !== "running" && (
              <>
                <div className="mt-2 flex flex-wrap gap-2 text-xs">
                  <Stat label="Added" value={last.pages_added} />
                  <Stat label="Changed" value={last.pages_changed} />
                  <Stat label="Unchanged" value={last.report.unchanged ?? 0} />
                  <Stat label="Removed" value={last.pages_removed} />
                  <Stat label="Failed" value={last.pages_failed} warn={last.pages_failed > 0} />
                  <Stat label="Short pages" value={last.report.short_pages?.length ?? 0} warn={(last.report.short_pages?.length ?? 0) > 0} />
                </div>
                {last.report.stopped_at_limit && <p className="mt-2 text-xs text-warn">The run stopped at the page limit.</p>}
                {last.report.error && <p className="mt-2 text-xs text-danger">Error: {last.report.error}</p>}
                <UrlList title="Pages with less than 50 words (check for a layout change)" items={last.report.short_pages?.map((p) => `${p.url} (${p.words} words)`)} />
                <UrlList title="Failed pages" items={last.report.failed?.map((p) => `${p.url}: ${p.error}`)} />
                <UrlList title="Removed pages" items={last.report.removed} />
              </>
            )}
          </div>
        )}
      </Card>

      <DocTable
        title="Uploaded documents"
        empty="No uploaded documents. Upload the price lists that SLT sends."
        docs={docs === null ? null : uploads}
        busy={busy}
        onReplace={(d) => {
          replaceId.current = d.id;
          replaceRef.current?.click();
        }}
        onRemove={remove}
      />
      <DocTable title="Scraped website pages" empty="No pages yet. Run the scraper." docs={docs === null ? null : pages} busy={busy} onRemove={remove} />

      {/* FR-034 */}
      <Card className="mt-5">
        <h2 className="mb-2 text-sm font-semibold">Answers with a thumbs down</h2>
        {downvoted.length === 0 ? (
          <p className="text-sm text-muted">No answer has a thumbs down.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {downvoted.map((d) => (
              <li key={d.message_id} className="rounded-xl border border-line p-3 text-sm">
                <div className="text-xs text-muted">{dateTime(d.created_at)}</div>
                <div className="mt-1 font-medium">Q: {d.question}</div>
                <div className="mt-1 line-clamp-3 whitespace-pre-wrap text-muted">A: {d.answer}</div>
                {d.sources.length > 0 && <div className="mt-1 text-xs text-muted">Sources: {d.sources.map((s) => s.title).join(" · ")}</div>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </Page>
  );
}

function Stat({ label, value, warn = false }: { label: string; value: number; warn?: boolean }) {
  return (
    <span className={`rounded-full px-2.5 py-1 ${warn ? "bg-warn-soft text-warn" : "bg-brand-soft text-brand-dark"}`}>
      {label}: <strong>{value}</strong>
    </span>
  );
}

function UrlList({ title, items }: { title: string; items?: string[] }) {
  if (!items || items.length === 0) return null;
  return (
    <details className="mt-2 text-xs">
      <summary className="cursor-pointer font-medium">
        {title} ({items.length})
      </summary>
      <ul className="mt-1 flex flex-col gap-0.5 break-all text-muted">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </details>
  );
}

function DocTable({
  title,
  empty,
  docs,
  busy,
  onReplace,
  onRemove,
}: {
  title: string;
  empty: string;
  docs: DocumentRow[] | null;
  busy: string | null;
  onReplace?: (d: DocumentRow) => void;
  onRemove: (d: DocumentRow) => void;
}) {
  return (
    <Card className="mb-5">
      <h2 className="mb-3 text-sm font-semibold">
        {title} {docs && <span className="font-normal text-muted">({docs.length})</span>}
      </h2>
      {docs === null ? (
        <p className="text-sm text-muted">Loading...</p>
      ) : docs.length === 0 ? (
        <p className="text-sm text-muted">{empty}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-muted">
              <tr>
                <th className="py-2 pr-3 font-medium">Name</th>
                <th className="py-2 pr-3 font-medium">Type</th>
                <th className="py-2 pr-3 font-medium">Chunks</th>
                <th className="py-2 pr-3 font-medium">Last updated</th>
                <th className="py-2 font-medium">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.id} className="border-t border-line">
                  <td className="max-w-xs py-2 pr-3">
                    <div className="truncate font-medium" title={d.title}>
                      {d.title}
                    </div>
                    {d.source_url && <div className="truncate text-xs text-muted">{d.source_url}</div>}
                  </td>
                  <td className="py-2 pr-3 uppercase text-muted">{d.file_type}</td>
                  <td className="py-2 pr-3">{d.chunk_count}</td>
                  <td className="whitespace-nowrap py-2 pr-3">{ddmmyyyy(d.updated_at)}</td>
                  <td className="whitespace-nowrap py-2 text-right">
                    {onReplace && (
                      <button className={`${btn.small} mr-1.5`} onClick={() => onReplace(d)} disabled={busy !== null}>
                        {busy === `replace-${d.id}` ? "Replacing..." : "Replace"}
                      </button>
                    )}
                    <button className={`${btn.small} text-danger`} onClick={() => onRemove(d)}>
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
