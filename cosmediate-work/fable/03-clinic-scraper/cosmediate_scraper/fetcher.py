"""Polite HTTP fetching: robots.txt, per-host rate limit, size and time limits."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

# Fill in a real contact address and publish the /bot page before any production run.
USER_AGENT = "CosmediateResearchBot/0.1 (+https://cosmediate.nl/bot)"
DEFAULT_DELAY = 5.0  # seconds between two requests to the same host
MAX_BYTES = 2_000_000
TIMEOUT = 15


@dataclass
class FetchResult:
    url: str
    status: int  # 0 = network error, -1 = blocked by robots.txt
    html: str = ""
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.status == 200 and bool(self.html)


class RateLimiter:
    """Waits so that requests to one host are at least `delay` seconds apart."""

    def __init__(self, delay: float = DEFAULT_DELAY,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.delay = delay
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}

    def wait(self, host: str, delay: float | None = None) -> float:
        delay = self.delay if delay is None else max(delay, self.delay)
        now = self._clock()
        last = self._last.get(host)
        waited = 0.0
        if last is not None and now - last < delay:
            waited = delay - (now - last)
            self._sleep(waited)
        self._last[host] = self._clock()
        return waited


class PoliteFetcher:
    """GET pages while obeying robots.txt and a per-host delay.

    robots.txt handling:
      200           -> parse and obey (including Crawl-delay if larger than ours)
      401 / 403     -> treat the whole host as disallowed
      404 / 410     -> no robots.txt, allowed
      other / error -> treat as disallowed for this run (be conservative)
    """

    def __init__(self, user_agent: str = USER_AGENT, delay: float = DEFAULT_DELAY,
                 session: requests.Session | None = None, limiter: RateLimiter | None = None):
        self.user_agent = user_agent
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Language": "nl,en;q=0.8"})
        self.limiter = limiter or RateLimiter(delay)
        self._robots: dict[str, RobotFileParser | bool] = {}

    def _robots_for(self, scheme: str, host: str) -> RobotFileParser | bool:
        if host in self._robots:
            return self._robots[host]
        self.limiter.wait(host)
        verdict: RobotFileParser | bool
        try:
            resp = self.session.get(f"{scheme}://{host}/robots.txt", timeout=TIMEOUT)
            if resp.status_code == 200:
                parser = RobotFileParser()
                parser.parse(resp.text.splitlines())
                verdict = parser
            elif resp.status_code in (404, 410):
                verdict = True
            else:
                verdict = False
        except requests.RequestException:
            verdict = False
        self._robots[host] = verdict
        return verdict

    def allowed(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        robots = self._robots_for(parsed.scheme, parsed.netloc)
        if isinstance(robots, bool):
            return robots
        return robots.can_fetch(self.user_agent, url)

    def fetch(self, url: str) -> FetchResult:
        parsed = urlparse(url)
        if not self.allowed(url):
            return FetchResult(url, -1, error="blocked by robots.txt or robots.txt unavailable")
        robots = self._robots.get(parsed.netloc)
        crawl_delay = None
        if isinstance(robots, RobotFileParser):
            cd = robots.crawl_delay(self.user_agent)
            crawl_delay = float(cd) if cd else None
        self.limiter.wait(parsed.netloc, crawl_delay)
        try:
            resp = self.session.get(url, timeout=TIMEOUT, stream=True, allow_redirects=True)
            # A redirect may land on another host (www, new domain): its robots.txt applies too.
            if resp.url and urlparse(resp.url).netloc != parsed.netloc and not self.allowed(resp.url):
                return FetchResult(resp.url, -1, error="redirect target blocked by robots.txt")
            ctype = resp.headers.get("Content-Type", "")
            if resp.status_code != 200:
                return FetchResult(resp.url, resp.status_code, error=f"HTTP {resp.status_code}")
            if "html" not in ctype and ctype:
                return FetchResult(resp.url, resp.status_code, error=f"not html: {ctype}")
            body = resp.raw.read(MAX_BYTES, decode_content=True)
            encoding = resp.encoding or "utf-8"
            return FetchResult(resp.url, 200, body.decode(encoding, errors="replace"))
        except requests.RequestException as exc:
            return FetchResult(url, 0, error=type(exc).__name__)
