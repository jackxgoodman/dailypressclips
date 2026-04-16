"""
News article fetcher.

Primary source  : NewsAPI (https://newsapi.org) — requires a free API key.
Fallback source : Google News RSS — no key required.

For each topic the fetcher returns up to `max_articles_per_topic` Article
objects published within the prior 24 hours from non-blacklisted domains.

Whitelisted domains that produce zero topic hits are fetched separately and
returned under the special '__whitelist__' key so the composer can present
them in a dedicated section.
"""

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import quote_plus, urlparse

import feedparser
import requests

logger = logging.getLogger(__name__)

NEWSAPI_BASE = "https://newsapi.org/v2/everything"
GOOGLE_NEWS_SEARCH = (
    "https://news.google.com/rss/search"
    "?q={query}&hl=en-US&gl=US&ceid=US:en"
)
GOOGLE_NEWS_DOMAIN_SEARCH = (
    "https://news.google.com/rss/search"
    "?q=site:{domain}+{query}&hl=en-US&gl=US&ceid=US:en"
)

REQUEST_TIMEOUT = 15
FEEDPARSER_AGENT = "DailyPressClips/1.0 (news digest bot)"

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Article:
    title: str
    url: str
    source: str
    domain: str
    published_at: str   # Human-readable, e.g. "Apr 16, 2026"
    excerpt: str
    topic: Optional[str] = None


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------


def _extract_domain(url: str) -> str:
    """Return the bare domain (no www, no path) from a URL."""
    try:
        netloc = urlparse(url).netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc
    except Exception:
        return ""


def _domain_matches(domain: str, pattern: str) -> bool:
    """True if *domain* equals *pattern* or is a subdomain of it."""
    return domain == pattern or domain.endswith(f".{pattern}")


def _is_blacklisted(domain: str, blacklist: list) -> bool:
    return any(_domain_matches(domain, bl) for bl in blacklist)


def _covered_by_whitelist(wl_domain: str, covered: set) -> bool:
    """True if *wl_domain* already has at least one article in *covered*."""
    return any(
        _domain_matches(d, wl_domain) or _domain_matches(wl_domain, d)
        for d in covered
    )


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


def _truncate(text: str, max_chars: int = 280) -> str:
    """Truncate to *max_chars* at a word boundary."""
    text = _strip_html(text)
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    boundary = cut.rfind(" ")
    if boundary > max_chars * 0.75:
        cut = cut[:boundary]
    return cut + "\u2026"  # …


def _fmt_newsapi_date(date_str: str) -> str:
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%b %-d, %Y")
    except Exception:
        return date_str or ""


def _fmt_rss_date(date_str: str) -> str:
    if not date_str:
        return ""
    try:
        import email.utils as eu
        dt = eu.parsedate_to_datetime(date_str)
        return dt.strftime("%b %-d, %Y")
    except Exception:
        return date_str


def _rss_within_24h(date_str: str) -> bool:
    """Return True when the RSS date is within the last 24 hours (or unparseable)."""
    if not date_str:
        return True
    try:
        import email.utils as eu
        dt = eu.parsedate_to_datetime(date_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
        return dt >= cutoff
    except Exception:
        return True


def _clean_google_title(title: str, source_name: str) -> str:
    """Google News appends ' - Source Name' to titles; strip it."""
    if source_name and title.endswith(f" - {source_name}"):
        return title[: -(len(source_name) + 3)].strip()
    return title


# ---------------------------------------------------------------------------
# NewsAPI fetcher
# ---------------------------------------------------------------------------


def _fetch_newsapi(
    query: str,
    api_key: str,
    blacklist: list,
    max_results: int,
    domains: Optional[str] = None,
) -> list:
    """Return up to *max_results* Article objects from NewsAPI."""
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    params = {
        "q": query,
        "from": since,
        "language": "en",
        "sortBy": "relevancy",
        "pageSize": min(max_results * 4, 40),
        "apiKey": api_key,
    }
    if domains:
        params["domains"] = domains

    try:
        resp = requests.get(NEWSAPI_BASE, params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        logger.warning("NewsAPI request failed for %r: %s", query, exc)
        return []

    articles = []
    for item in data.get("articles", []):
        url = item.get("url", "")
        if not url or url == "https://removed.com":
            continue
        domain = _extract_domain(url)
        if not domain or _is_blacklisted(domain, blacklist):
            continue
        # NewsAPI appends " - Source" to titles; strip the last segment
        raw_title = item.get("title") or ""
        title = raw_title.rsplit(" - ", 1)[0].strip()
        excerpt = _truncate(item.get("description") or "")
        if not title:
            continue
        articles.append(
            Article(
                title=title,
                url=url,
                source=item.get("source", {}).get("name") or domain,
                domain=domain,
                published_at=_fmt_newsapi_date(item.get("publishedAt", "")),
                excerpt=excerpt,
            )
        )
        if len(articles) >= max_results:
            break
    return articles


# ---------------------------------------------------------------------------
# Google News RSS fetcher
# ---------------------------------------------------------------------------


def _fetch_rss(query: str, blacklist: list, max_results: int) -> list:
    """Return up to *max_results* Article objects from Google News RSS."""
    url = GOOGLE_NEWS_SEARCH.format(query=quote_plus(query))
    try:
        feed = feedparser.parse(url, agent=FEEDPARSER_AGENT)
    except Exception as exc:
        logger.warning("RSS parse failed for %r: %s", query, exc)
        return []

    articles = []
    for entry in feed.entries:
        entry_url = entry.get("link", "")
        if not entry_url:
            continue

        # Source info
        try:
            source_name = entry.source.title or ""
            source_url = entry.source.href or ""
        except AttributeError:
            source_name = ""
            source_url = ""

        domain = _extract_domain(source_url) or _extract_domain(entry_url)
        if domain and _is_blacklisted(domain, blacklist):
            continue

        published = entry.get("published", "")
        if not _rss_within_24h(published):
            continue

        title = _clean_google_title(entry.get("title", ""), source_name)
        excerpt = _truncate(entry.get("summary", ""))
        if not title:
            continue

        articles.append(
            Article(
                title=title,
                url=entry_url,
                source=source_name or domain,
                domain=domain,
                published_at=_fmt_rss_date(published),
                excerpt=excerpt,
            )
        )
        if len(articles) >= max_results:
            break
    return articles


# ---------------------------------------------------------------------------
# Whitelist-specific fetcher
# ---------------------------------------------------------------------------


def _fetch_for_domain(domain: str, topics: list, api_key: str) -> list:
    """
    Return 1–2 articles from *domain* that are relevant to *topics*.
    Falls back to any recent article from the domain when nothing matches.
    """
    query = " OR ".join(f'"{t}"' for t in topics[:5]) if topics else "news"

    if api_key:
        articles = _fetch_newsapi(query, api_key, blacklist=[], max_results=2, domains=domain)
        if articles:
            return articles

    # Google News RSS with site: filter
    rss_url = GOOGLE_NEWS_DOMAIN_SEARCH.format(
        domain=domain, query=quote_plus(topics[0] if topics else "news")
    )
    try:
        feed = feedparser.parse(rss_url, agent=FEEDPARSER_AGENT)
    except Exception as exc:
        logger.warning("RSS domain fetch failed for %s: %s", domain, exc)
        return []

    articles = []
    for entry in feed.entries[:2]:
        entry_url = entry.get("link", "")
        if not entry_url:
            continue
        try:
            source_name = entry.source.title or domain
        except AttributeError:
            source_name = domain
        published = entry.get("published", "")
        title = _clean_google_title(entry.get("title", ""), source_name)
        if not title:
            continue
        articles.append(
            Article(
                title=title,
                url=entry_url,
                source=source_name,
                domain=domain,
                published_at=_fmt_rss_date(published),
                excerpt=_truncate(entry.get("summary", "")),
            )
        )
    return articles


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def fetch_all_articles(cfg: dict) -> dict:
    """
    Fetch articles for every topic in *cfg*, respecting blacklist/whitelist rules.

    Returns a dict whose keys are topic strings (from cfg['topics']) plus the
    special key '__whitelist__' for any articles pulled specifically to satisfy
    whitelist coverage requirements.  Each value is a list of Article objects.
    """
    topics: list = cfg.get("topics", [])
    api_key: str = cfg.get("news_api_key", "")
    blacklist: list = cfg.get("blacklist", [])
    whitelist: list = cfg.get("whitelist", [])
    max_per_topic: int = cfg.get("max_articles_per_topic", 5)

    result: dict = {}
    covered_domains: set = set()

    # ---- Topic articles ------------------------------------------------
    for topic in topics:
        print(f"  Fetching: {topic}...")
        articles: list = []

        if api_key:
            articles = _fetch_newsapi(topic, api_key, blacklist, max_per_topic)

        if not articles:
            articles = _fetch_rss(topic, blacklist, max_per_topic)

        # Tag each article with its topic and track covered domains
        for a in articles:
            a.topic = topic
            if a.domain:
                covered_domains.add(a.domain)

        result[topic] = articles

    # ---- Whitelist coverage --------------------------------------------
    missing_wl = [
        wl for wl in whitelist if not _covered_by_whitelist(wl, covered_domains)
    ]

    whitelist_extras: list = []
    for wl_domain in missing_wl:
        print(f"  Fetching whitelisted source: {wl_domain}...")
        extras = _fetch_for_domain(wl_domain, topics, api_key)
        for a in extras:
            a.topic = None  # will appear in "Trusted Sources" section
        whitelist_extras.extend(extras)

    if whitelist_extras:
        result["__whitelist__"] = whitelist_extras

    return result
