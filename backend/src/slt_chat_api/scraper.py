"""Scraper for the SLT business website (FR-038 to FR-046, SRS section 3.9.5).

SLT gave written approval before the first run (ISD-015). The rules:

- Read robots.txt before each run and skip every path it does not allow (FR-039).
- Follow only links under /en/business and the extra category pages (FR-038).
- Send one request at a time and wait at least 2 seconds between two (FR-040).
- Send a User-Agent that names Cybergate and the project (FR-041).
- Keep only the main text of each page with trafilatura (FR-042). The first
  version saved the menu and footer of every page (diary week 13).
- Embed only the pages whose text changed and remove pages that return 404 (FR-044).
- Write a report after each run (FR-045). Stop after 300 pages (FR-046).

Scraped text is untrusted data. The agent prompt treats it as data and not as
instructions (ISD-004).
"""

import asyncio
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable
from datetime import timedelta
from urllib.parse import urljoin, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx
import trafilatura
from bs4 import BeautifulSoup
from sqlalchemy import select

from . import config
from .db import SessionLocal, in_thread
from .ingest import remove_document, save_document, sha
from .models import Document, ScrapeRun, utcnow

log = logging.getLogger("slt_chat_api.scraper")

SKIP_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip", ".doc", ".docx", ".xls", ".xlsx", ".mp4")
STALE_RUN = timedelta(hours=2)  # a "running" row older than this is from a crashed process

_tasks: set[asyncio.Task] = set()  # keeps a reference so a running task is not garbage collected


def normalize(url: str) -> str:
    """Drop the query and the fragment and a trailing slash. Keep the path as it is."""
    p = urlparse(url)
    path = p.path.rstrip("/") or "/"
    return urlunparse((p.scheme.lower(), p.netloc.lower(), path, "", "", ""))


class Scraper:
    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.site = config.SCRAPER_SITE.rstrip("/")
        self.host = urlparse(self.site).netloc.lower()
        self.start_path = config.SCRAPER_START_PATH.rstrip("/")
        self.start_url = normalize(self.site + self.start_path)
        self.extra_urls = [normalize(self.site + "/" + p.lstrip("/")) for p in config.SCRAPER_EXTRA_PAGES]
        self.transport = transport
        self.sleep = sleep
        self._last_done: float | None = None
        self.report: dict = {
            "added": [],
            "changed": [],
            "removed": [],
            "failed": [],
            "short_pages": [],
            "skipped_by_robots": [],
            "unchanged": 0,
            "pages_fetched": 0,
            "stopped_at_limit": False,
        }

    # ---------- Rules ----------
    def in_scope(self, url: str) -> bool:
        p = urlparse(url)
        if p.scheme not in ("http", "https") or p.netloc.lower() != self.host:
            return False
        if p.path.lower().endswith(SKIP_EXTENSIONS):
            return False
        url = normalize(url)
        path = urlparse(url).path
        return path == self.start_path or path.startswith(self.start_path + "/") or url in self.extra_urls

    async def _get(self, client: httpx.AsyncClient, url: str) -> httpx.Response:
        """One request at a time with at least SCRAPER_DELAY_S between two (FR-040)."""
        if self._last_done is not None:
            wait = config.SCRAPER_DELAY_S - (time.monotonic() - self._last_done)
            if wait > 0:
                await self.sleep(wait)
        log.info("GET %s", url)  # the request time is in the log line (TC-037)
        try:
            return await client.get(url)
        finally:
            self._last_done = time.monotonic()

    async def _robots(self, client: httpx.AsyncClient) -> RobotFileParser:
        res = await self._get(client, self.site + "/robots.txt")
        robots = RobotFileParser()
        if res.status_code == 200:
            robots.parse(res.text.splitlines())
        elif res.status_code in (401, 403):
            robots.disallow_all = True
        else:
            robots.allow_all = True  # no robots.txt means no rules
        robots.modified()
        return robots

    # ---------- One page ----------
    @staticmethod
    def extract(html: str, url: str) -> tuple[str, str, list[str]]:
        """Return (title, main text, links). trafilatura drops menus and footers (FR-042)."""
        soup = BeautifulSoup(html, "html.parser")
        title = (soup.title.string or "").strip() if soup.title else ""
        links = [urljoin(url, a["href"]) for a in soup.find_all("a", href=True)]
        # favor_precision: without it a short page falls back to the whole page with the menu.
        text = (
            trafilatura.extract(
                html,
                url=url,
                include_tables=True,
                include_comments=False,
                favor_precision=True,
                prune_xpath=["//nav", "//header", "//footer"],
            )
            or ""
        )
        return title or urlparse(url).path, text, links

    async def _save_page(self, url: str, title: str, text: str) -> str:
        text_sha = sha(text)

        def upsert() -> tuple[int, str]:
            with SessionLocal() as db, db.begin():
                doc = db.scalar(select(Document).where(Document.source_url == url))
                if doc is None:
                    doc = Document(title=title[:300], source_type="web", source_url=url, file_type="html")
                    db.add(doc)
                    db.flush()
                    return doc.id, "added"
                doc.title = title[:300]
                if doc.content_sha == text_sha:
                    doc.updated_at = utcnow()  # FR-043: the scrape date is the "last updated" date
                    return doc.id, "unchanged"
                return doc.id, "changed"

        document_id, status = await in_thread(upsert)
        if status == "unchanged":
            return status
        try:
            await save_document(document_id, text)
        except Exception:
            if status == "added":
                await in_thread(remove_document, document_id)
            raise
        return status

    # ---------- The run ----------
    async def run(self) -> dict:
        def known_urls() -> list[str]:
            with SessionLocal() as db:
                return list(db.scalars(select(Document.source_url).where(Document.source_type == "web")))

        known = set(await in_thread(known_urls))
        headers = {"User-Agent": config.SCRAPER_USER_AGENT}
        async with httpx.AsyncClient(
            headers=headers, timeout=30, follow_redirects=True, transport=self.transport
        ) as client:
            robots = await self._robots(client)
            # Known pages go in the queue too. So a page that now returns 404 is found and removed.
            queue = deque(dict.fromkeys([self.start_url, *self.extra_urls, *sorted(u for u in known if self.in_scope(u))]))
            seen = set(queue)
            while queue:
                if self.report["pages_fetched"] >= config.SCRAPER_MAX_PAGES:
                    self.report["stopped_at_limit"] = True  # FR-046
                    break
                url = queue.popleft()
                if not robots.can_fetch(config.SCRAPER_USER_AGENT, url):
                    self.report["skipped_by_robots"].append(url)
                    continue
                self.report["pages_fetched"] += 1
                for link in await self._page(client, url, known):
                    if link not in seen:
                        seen.add(link)
                        queue.append(link)
        return self.report

    async def _page(self, client: httpx.AsyncClient, url: str, known: set[str]) -> list[str]:
        """Handle one page. Return the in-scope links found on it."""
        try:
            res = await self._get(client, url)
        except httpx.HTTPError as exc:
            self.report["failed"].append({"url": url, "error": exc.__class__.__name__})
            return []
        if res.status_code in (404, 410):
            if url in known:
                await in_thread(self._remove_page, url)
                self.report["removed"].append(url)
            else:
                self.report["failed"].append({"url": url, "error": f"HTTP {res.status_code}"})
            return []
        if res.status_code != 200 or "html" not in res.headers.get("content-type", ""):
            self.report["failed"].append({"url": url, "error": f"HTTP {res.status_code}"})
            return []
        if not self.in_scope(str(res.url)):
            self.report["failed"].append({"url": url, "error": "redirected out of scope"})
            return []

        title, text, links = self.extract(res.text, url)
        in_scope_links = [normalize(link) for link in links if self.in_scope(link)]
        words = len(text.split())
        if words == 0:
            self.report["failed"].append({"url": url, "error": "no main text"})
            return in_scope_links
        if words < config.SCRAPER_MIN_WORDS:
            self.report["short_pages"].append({"url": url, "words": words})  # may mean a layout change
        try:
            status = await self._save_page(url, title, text)
        except Exception as exc:
            log.warning("Saving %s failed: %s", url, exc.__class__.__name__)
            self.report["failed"].append({"url": url, "error": f"save failed: {exc.__class__.__name__}"})
            return in_scope_links
        if status == "unchanged":
            self.report["unchanged"] += 1
        else:
            self.report[status].append(url)
        return in_scope_links

    @staticmethod
    def _remove_page(url: str) -> None:
        with SessionLocal() as db:
            document_id = db.scalar(select(Document.id).where(Document.source_url == url))
        if document_id is not None:
            remove_document(document_id)


# ---------- Runs started from the admin page (FR-029) ----------
def start_run() -> int | None:
    """Create a run row. Return None when another run is still going."""
    with SessionLocal() as db, db.begin():
        running = db.scalar(select(ScrapeRun).where(ScrapeRun.status == "running"))
        if running is not None:
            started = running.started_at
            if started.tzinfo is None:  # SQLite drops the time zone
                started = started.replace(tzinfo=utcnow().tzinfo)
            if utcnow() - started < STALE_RUN:
                return None
            running.status = "failed"
            running.finished_at = utcnow()
        run = ScrapeRun(status="running")
        db.add(run)
        db.flush()
        return run.id


async def run_scrape(run_id: int, scraper: Scraper | None = None) -> None:
    scraper = scraper or Scraper()
    status = "done"
    try:
        report = await scraper.run()
    except Exception as exc:
        log.exception("Scraper run %s failed", run_id)
        report = {**scraper.report, "error": exc.__class__.__name__}
        status = "failed"

    def finish() -> None:
        with SessionLocal() as db, db.begin():
            run = db.get(ScrapeRun, run_id)
            run.status = status
            run.finished_at = utcnow()
            run.pages_added = len(report["added"])
            run.pages_changed = len(report["changed"])
            run.pages_removed = len(report["removed"])
            run.pages_failed = len(report["failed"])
            run.report = report

    await in_thread(finish)
    log.info(
        "Scraper run %s %s: %s added, %s changed, %s removed, %s failed",
        run_id, status, len(report["added"]), len(report["changed"]), len(report["removed"]), len(report["failed"]),
    )


def start_in_background(run_id: int) -> None:
    task = asyncio.create_task(run_scrape(run_id))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
