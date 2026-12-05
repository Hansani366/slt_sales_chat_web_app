"""Website scraper (FR-038 to FR-046, TC-036 to TC-040).

A fake SLT site runs on httpx.MockTransport. No request leaves the machine.
"""

import httpx
import pytest

from slt_chat_api import config, scraper
from slt_chat_api.db import SessionLocal
from slt_chat_api.models import Chunk, Document, ScrapeRun

SITE = "https://www.slt.lk"
MENU = "<nav><a href='/en/business'>Business</a> <a href='/en/personal'>Personal</a> Home Menu Login Help Shop</nav>"
FOOTER = "<footer>Copyright Sri Lanka Telecom footer text. Contact us. Careers. Privacy policy.</footer>"
LONG = "The service gives fast and secure links between branch offices with a service level agreement. " * 6


def page(title: str, body: str, links: str = "") -> str:
    return (
        f"<html><head><title>{title}</title></head><body>{MENU}<main><article><h1>{title}</h1>"
        f"<p>{body}</p>{links}</article></main>{FOOTER}</body></html>"
    )


class FakeSite:
    def __init__(self) -> None:
        self.pages = {
            "/en/business": page(
                "Business",
                LONG,
                "<a href='/en/business/ipvpn'>IP VPN</a> <a href='/en/business/fibre#top'>Fibre</a> "
                "<a href='/en/business/private/prices'>Private</a> <a href='/en/personal/peo-tv'>PEO TV</a> "
                "<a href='https://other.example.com/en/business/x'>Other</a> <a href='/en/business/brochure.pdf'>PDF</a>",
            ),
            "/en/business/ipvpn": page("IP VPN", "IP VPN connects all branches. " + LONG),
            "/en/business/fibre": page("Fibre", "Fibre for business. " + LONG, "<a href='/en/business/short'>Short</a>"),
            "/en/business/short": page("Short", "Contact your account manager."),
            "/en/Cyber%20Security": page("Cyber Security", "Managed firewall and security services. " + LONG),
        }
        self.requests: list[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.raw_path.decode().split("?")[0]
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /admin/\nDisallow: /en/business/private/\n")
        if path in self.pages:
            return httpx.Response(200, html=self.pages[path])
        return httpx.Response(404, html="<html><body>Not found</body></html>")

    def paths(self) -> list[str]:
        return [r.url.raw_path.decode() for r in self.requests]


@pytest.fixture
def site(fake_embeddings, monkeypatch) -> FakeSite:
    monkeypatch.setattr(config, "SCRAPER_SITE", SITE)
    monkeypatch.setattr(config, "SCRAPER_DELAY_S", 0)
    return FakeSite()


async def run(site: FakeSite, **kwargs) -> dict:
    run_id = scraper.start_run()
    s = scraper.Scraper(transport=httpx.MockTransport(site.handler), **kwargs)
    await scraper.run_scrape(run_id, s)
    with SessionLocal() as db:
        return db.get(ScrapeRun, run_id).report


async def test_scope_and_robots_and_user_agent(site):  # TC-036, FR-038, FR-039, FR-041
    report = await run(site)
    assert sorted(report["added"]) == sorted(
        [f"{SITE}/en/business", f"{SITE}/en/business/ipvpn", f"{SITE}/en/business/fibre", f"{SITE}/en/business/short", f"{SITE}/en/Cyber%20Security"]
    )
    assert report["skipped_by_robots"] == [f"{SITE}/en/business/private/prices"]
    assert all(p == "/robots.txt" or p.startswith("/en/business") or p == "/en/Cyber%20Security" for p in site.paths())
    assert site.paths()[0] == "/robots.txt"
    assert all(r.headers["user-agent"] == config.SCRAPER_USER_AGENT for r in site.requests)
    assert "Cybergate" in config.SCRAPER_USER_AGENT


async def test_main_text_only(site):  # TC-040 and FR-042
    await run(site)
    with SessionLocal() as db:
        text = " ".join(c.content for c in db.query(Chunk))
        doc = db.query(Document).filter_by(source_url=f"{SITE}/en/business/ipvpn").one()
    assert "IP VPN connects all branches" in text
    assert "Copyright" not in text and "Home Menu Login" not in text
    assert doc.title == "IP VPN" and doc.source_type == "web"


async def test_short_pages_are_listed(site):  # FR-045
    report = await run(site)
    assert report["short_pages"] == [{"url": f"{SITE}/en/business/short", "words": 5}]


async def test_second_run_embeds_nothing(site, fake_embeddings):  # TC-038 and FR-044
    await run(site)
    fake_embeddings.embedded.clear()
    report = await run(site)
    assert report["added"] == [] and report["changed"] == [] and report["unchanged"] == 5
    assert fake_embeddings.embedded == []
    site.pages["/en/business/ipvpn"] = page("IP VPN", "IP VPN now has a new option. " + LONG)
    report = await run(site)
    assert report["changed"] == [f"{SITE}/en/business/ipvpn"]


async def test_removed_page(site):  # TC-039 and FR-044
    await run(site)
    del site.pages["/en/business/fibre"]
    site.pages["/en/business"] = site.pages["/en/business"].replace("<a href='/en/business/fibre#top'>Fibre</a>", "")
    report = await run(site)
    assert report["removed"] == [f"{SITE}/en/business/fibre"]
    with SessionLocal() as db:
        assert db.query(Document).filter_by(source_url=f"{SITE}/en/business/fibre").count() == 0
        assert db.query(Chunk).filter(Chunk.source == f"{SITE}/en/business/fibre").count() == 0


async def test_page_limit(site, monkeypatch):  # FR-046
    monkeypatch.setattr(config, "SCRAPER_MAX_PAGES", 2)
    report = await run(site)
    assert report["pages_fetched"] == 2 and report["stopped_at_limit"]


async def test_wait_between_requests(site, monkeypatch):  # TC-037 and FR-040
    monkeypatch.setattr(config, "SCRAPER_DELAY_S", 2.0)
    waits: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    await run(site, sleep=fake_sleep)
    assert len(waits) == len(site.requests) - 1
    assert all(w > 1.9 for w in waits)


async def test_only_one_run_at_a_time(site):
    first = scraper.start_run()
    assert first is not None and scraper.start_run() is None
