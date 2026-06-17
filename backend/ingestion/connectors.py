"""Live Israeli legal-source connectors (ported from notebook cells 31 & 55).

Each connector yields records of the shape:
    {source, doc_type, title, text, url, license}
These are fed to app.services.corpus_ingest.ingest_records. Network access (and a
HuggingFace token for LevMuchnik) is required; failures degrade gracefully.
"""
from __future__ import annotations

import logging
from collections.abc import Iterator

from ingestion.polite_client import PoliteClient

logger = logging.getLogger("ingestion")


class HebrewWikisourceLaws:
    """Israeli statutes from he.wikisource.org (CC-BY-SA)."""

    API = "https://he.wikisource.org/w/api.php"
    CATEGORY = "קטגוריה:חוקי_מדינת_ישראל"

    def __init__(self, client: PoliteClient, max_laws: int = 200):
        self.client = client
        self.max_laws = max_laws

    def _titles(self) -> list[str]:
        titles: list[str] = []
        cmcontinue = None
        while len(titles) < self.max_laws:
            params = {
                "action": "query",
                "list": "categorymembers",
                "cmtitle": self.CATEGORY,
                "cmlimit": "500",
                "format": "json",
            }
            if cmcontinue:
                params["cmcontinue"] = cmcontinue
            data = self.client.get_json(self.API, params=params)
            if not data:
                break
            members = data.get("query", {}).get("categorymembers", [])
            titles.extend(m["title"] for m in members)
            cmcontinue = data.get("continue", {}).get("cmcontinue")
            if not cmcontinue:
                break
        return titles[: self.max_laws]

    def _extract(self, title: str) -> str | None:
        params = {
            "action": "query",
            "prop": "extracts",
            "explaintext": "1",
            "titles": title,
            "format": "json",
        }
        data = self.client.get_json(self.API, params=params)
        if not data:
            return None
        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            return page.get("extract")
        return None

    def collect(self) -> Iterator[dict]:
        for title in self._titles():
            text = self._extract(title)
            if text and len(text) > 200:
                yield {
                    "source": "he.wikisource.org",
                    "doc_type": "statute",
                    "title": title,
                    "text": text,
                    "url": f"https://he.wikisource.org/wiki/{title}",
                    "license": "CC-BY-SA",
                }


class DataGovILLegal:
    """Legal datasets from the Israeli open-data portal (CKAN)."""

    API = "https://data.gov.il/api/3/action/package_search"

    def __init__(self, client: PoliteClient, queries=("משפט", "חוק", "פסיקה"), rows: int = 20):
        self.client = client
        self.queries = queries
        self.rows = rows

    def collect(self) -> Iterator[dict]:
        for q in self.queries:
            data = self.client.get_json(self.API, params={"q": q, "rows": self.rows})
            if not data:
                continue
            for pkg in data.get("result", {}).get("results", []):
                yield {
                    "source": "data.gov.il",
                    "doc_type": "dataset",
                    "title": pkg.get("title", ""),
                    "text": pkg.get("notes", "") or "",
                    "url": f"https://data.gov.il/dataset/{pkg.get('name', '')}",
                    "license": pkg.get("license_title", "open"),
                }


class LevMuchnikSupremeCourt:
    """~751K Israeli Supreme Court documents (HF Hub, OpenRAIL). Heavy; needs token."""

    REPO = "LevMuchnik/SupremeCourtOfIsrael"

    def __init__(self, max_docs: int = 3000, skip_technical: bool = True, min_chars: int = 400, hf_token: str | None = None):
        self.max_docs = max_docs
        self.skip_technical = skip_technical
        self.min_chars = min_chars
        self.hf_token = hf_token

    def collect(self) -> Iterator[dict]:
        try:
            from datasets import load_dataset
        except Exception as e:  # noqa: BLE001
            logger.warning("`datasets` not installed (pip install -e '.[ml]'): %s", e)
            return
        try:
            ds = load_dataset(self.REPO, split="train", streaming=True, token=self.hf_token)
        except Exception as e:  # noqa: BLE001
            logger.warning("LevMuchnik load failed (%s). Check HF access/terms.", e)
            return
        count = 0
        for row in ds:
            if count >= self.max_docs:
                break
            if self.skip_technical and row.get("Technical") in (True, 1, "1", "True"):
                continue
            text = row.get("text") or ""
            if len(text) < self.min_chars:
                continue
            title = row.get("html_title") or row.get("CaseDesc") or f"verdict_{count}"
            yield {
                "source": "hf:LevMuchnik/SupremeCourtOfIsrael",
                "doc_type": "verdict",
                "title": str(title)[:200],
                "text": text,
                "url": "https://huggingface.co/datasets/LevMuchnik/SupremeCourtOfIsrael",
                "license": "OpenRAIL",
            }
            count += 1
        logger.info("LevMuchnik: yielded %d documents.", count)
