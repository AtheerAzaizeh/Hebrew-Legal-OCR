"""Polite HTTP client (ported from notebook cell 29/44).

robots.txt compliance + rate limiting + on-disk caching + retries. Used by the
live legal-source connectors. Kept dependency-light (requests only).
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
import urllib.robotparser as robotparser
from pathlib import Path
from urllib.parse import urlparse

import requests

logger = logging.getLogger("ingestion")

USER_AGENT = "ORC-He-LegalResearch/1.0 (academic; contact: atheersnm@gmail.com)"


class PoliteClient:
    def __init__(self, user_agent: str = USER_AGENT, min_interval: float = 1.0, cache_dir=None):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self.min_interval = min_interval
        self._last = 0.0
        self._robots: dict[str, robotparser.RobotFileParser] = {}
        self.cache_dir = Path(cache_dir or "./.http_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _throttle(self) -> None:
        delta = time.time() - self._last
        if delta < self.min_interval:
            time.sleep(self.min_interval - delta)
        self._last = time.time()

    def _allowed(self, url: str) -> bool:
        parts = urlparse(url)
        root = f"{parts.scheme}://{parts.netloc}"
        rp = self._robots.get(root)
        if rp is None:
            rp = robotparser.RobotFileParser()
            rp.set_url(f"{root}/robots.txt")
            try:
                rp.read()
            except Exception:  # noqa: BLE001 — if robots unreachable, allow
                rp = None
            self._robots[root] = rp
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    def get(self, url: str, params=None, use_cache: bool = True, retries: int = 3) -> str | None:
        key = hashlib.sha1((url + str(params)).encode()).hexdigest()
        cache_path = self.cache_dir / f"{key}.txt"
        if use_cache and cache_path.exists():
            return cache_path.read_text(encoding="utf-8")
        if not self._allowed(url):
            logger.warning("robots.txt disallows: %s", url)
            return None
        for attempt in range(retries):
            try:
                self._throttle()
                r = self.session.get(url, params=params, timeout=30)
                r.raise_for_status()
                cache_path.write_text(r.text, encoding="utf-8")
                return r.text
            except Exception as e:  # noqa: BLE001
                logger.warning("GET failed (%d/%d) %s: %s", attempt + 1, retries, url, e)
                time.sleep(2 ** attempt)
        return None

    def get_json(self, url: str, params=None, use_cache: bool = True, retries: int = 3) -> dict | None:
        raw = self.get(url, params=params, use_cache=use_cache, retries=retries)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None
