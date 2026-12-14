"""Public & Official Financial RSS Aggregator (strictly ToS-compliant, zero fabricated headlines)."""

from __future__ import annotations

import asyncio
import hashlib
import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from backend.app.providers.base import ProviderResult
from backend.app.services.data_quality import QualityStatus, global_cache, retry_async

RSS_FEEDS: list[dict[str, str]] = [
    {
        "url": "https://www.federalreserve.gov/feeds/press_all.xml",
        "publisher": "Federal Reserve Board",
        "default_category": "Federal Reserve",
    },
    {
        "url": "https://www.federalreserve.gov/feeds/speeches.xml",
        "publisher": "Federal Reserve Speeches",
        "default_category": "Federal Reserve",
    },
    {
        "url": "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
        "publisher": "MarketWatch RSS",
        "default_category": "Global financial markets",
    },
    {
        "url": "https://finance.yahoo.com/news/rssindex",
        "publisher": "Yahoo Finance RSS",
        "default_category": "Global financial markets",
    },
]

_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_text(raw: str | None) -> str:
    """Strip HTML tags and unescape entities safely before storing/displaying external text."""
    if not raw:
        return ""
    cleaned = _TAG_RE.sub(" ", html.unescape(raw))
    return " ".join(cleaned.split())[:1000]


def classify_category_and_instruments(title: str, summary: str, default_cat: str) -> tuple[str, str]:
    text = f"{title} {summary}".lower()
    instruments: list[str] = []
    if any(k in text for k in ("gold", "xau", "bullion", "precious metal")):
        instruments.append("XAUUSD")
        instruments.append("GC")
    if any(k in text for k in ("dollar", "dxy", "greenback", "usd")):
        instruments.append("DXY")
    if any(k in text for k in ("treasury", "yield", "bond", "10-year", "tips")):
        instruments.append("US10Y")
    if not instruments:
        instruments.append("XAUUSD")

    if any(k in text for k in ("gold", "bullion", "xau")):
        cat = "Gold"
    elif any(k in text for k in ("federal reserve", "fomc", "powell", "fed ", "rate decision", "monetary policy")):
        cat = "Federal Reserve"
    elif any(k in text for k in ("inflation", "cpi", "pce", "price index")):
        cat = "Inflation"
    elif any(k in text for k in ("payroll", "nfp", "unemployment", "jobs", "labor")):
        cat = "Employment"
    elif any(k in text for k in ("treasury", "bond yield", "10-year", "real yield")):
        cat = "Treasury"
    elif any(k in text for k in ("war", "tariff", "sanction", "geopolit", "conflict", "middle east")):
        cat = "Geopolitics"
    elif any(k in text for k in ("dollar", "dxy", "usd")):
        cat = "USD"
    else:
        cat = default_cat

    return cat, ", ".join(dict.fromkeys(instruments))


def deterministic_headline_sentiment(title: str) -> str:
    """Optional keyword cue ONLY (never treated as confirmed market impact)."""
    t = title.lower()
    gold_support = ("rate cut", "dovish", "inflation cools", "safe haven", "dollar falls", "gold rises", "geopolitical tension")
    gold_headwind = ("rate hike", "hawkish", "hot inflation", "dollar surges", "yields surge", "gold falls", "strong payrolls")
    if any(k in t for k in gold_support):
        return "SUPPORTIVE_CUE"
    if any(k in t for k in gold_headwind):
        return "HEADWIND_CUE"
    return "NEUTRAL_CUE"


def compute_article_hash(title: str, url: str) -> str:
    norm = f"{title.strip().lower()}|{url.strip().lower()}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


class RssNewsAdapter:
    """Aggregates public RSS news feeds with duplicate prevention and strict timestamp checks."""

    provider_id = "rss_news"

    async def fetch_all_feeds(self, max_per_feed: int = 20) -> ProviderResult:
        cache_key = "rss:news:all"
        cached = global_cache.get(cache_key)
        if isinstance(cached, ProviderResult):
            return cached

        t0 = time.perf_counter()
        articles: list[dict[str, Any]] = []
        seen_hashes: set[str] = set()
        errors: list[str] = []

        async with httpx.AsyncClient(
            timeout=7.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 M4DI-Gold-Terminal/1.0"},
        ) as client:

            async def _fetch_one(feed: dict[str, str]) -> tuple[dict[str, str], list[dict[str, Any]], str]:
                try:
                    resp = await client.get(feed["url"])
                    resp.raise_for_status()
                    return feed, self._parse_xml_feed(resp.text, feed["publisher"], feed["default_category"], max_per_feed), ""
                except Exception as exc:
                    return feed, [], f"{feed['publisher']}: {type(exc).__name__}"

            outcomes = await asyncio.gather(*(_fetch_one(f) for f in RSS_FEEDS))
            for _feed, parsed, err in outcomes:
                if err:
                    errors.append(err)
                for art in parsed:
                    if art["content_hash"] not in seen_hashes:
                        seen_hashes.add(art["content_hash"])
                        articles.append(art)

        articles.sort(key=lambda x: x["published_utc"], reverse=True)
        latency = round((time.perf_counter() - t0) * 1000, 1)
        status = QualityStatus.LIVE if articles else QualityStatus.OFFLINE
        res = ProviderResult(
            provider_id=self.provider_id,
            symbol="NEWS",
            instrument_type="NEWS",
            status=status,
            timestamp_utc=datetime.now(timezone.utc),
            latency_ms=latency,
            data={"articles": articles, "feed_errors": errors},
            error="; ".join(errors) if not articles and errors else "",
        )
        if articles:
            global_cache.set(cache_key, res, ttl_sec=180)
        return res

    @staticmethod
    def _parse_xml_feed(xml_text: str, publisher: str, default_cat: str, max_items: int) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        root = ET.fromstring(xml_text)

        # RSS 2.0 <channel><item>
        rss_items = root.findall(".//item")
        # Atom <entry> fallback
        atom_entries = root.findall(".//{http://www.w3.org/2005/Atom}entry")

        for elem in (rss_items or atom_entries)[:max_items]:
            title_el = elem.find("title")
            if title_el is None:
                title_el = elem.find("{http://www.w3.org/2005/Atom}title")
            link_el = elem.find("link")
            if link_el is None:
                link_el = elem.find("{http://www.w3.org/2005/Atom}link")
            pub_el = elem.find("pubDate")
            if pub_el is None:
                pub_el = elem.find("{http://www.w3.org/2005/Atom}updated")
            desc_el = elem.find("description")
            if desc_el is None:
                desc_el = elem.find("{http://www.w3.org/2005/Atom}summary")

            title = sanitize_text(title_el.text if title_el is not None else "")
            link = ""
            if link_el is not None:
                link = (link_el.attrib.get("href") or link_el.text or "").strip()
            if not title or not link or not link.startswith(("http://", "https://")):
                continue

            pub_raw = (pub_el.text or "").strip() if pub_el is not None else ""
            pub_dt = _parse_rss_datetime(pub_raw)
            if pub_dt is None:
                # Never fabricate publication timestamps; skip entries lacking verifiable pub dates
                continue

            summary = sanitize_text(desc_el.text if desc_el is not None else "")
            cat, rel_inst = classify_category_and_instruments(title, summary, default_cat)
            items.append(
                {
                    "content_hash": compute_article_hash(title, link),
                    "title": title[:350],
                    "publisher": publisher,
                    "url": link[:500],
                    "category": cat,
                    "related_instruments": rel_inst,
                    "summary": summary[:600],
                    "sentiment_label": deterministic_headline_sentiment(title),
                    "sentiment_source": "DETERMINISTIC",
                    "published_utc": pub_dt,
                }
            )
        return items


def _parse_rss_datetime(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None
