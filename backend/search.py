"""Keyless web research.

No paid API and no API key: every provider here is a free public endpoint that
returns real, citable links. The big search engines wall datacenter traffic
(DuckDuckGo HTML and Bing both answer with anti-bot pages), so the tool uses
providers that stay open: DuckDuckGo Instant Answer, Wikipedia and the
StackExchange API. Each result carries its source URL so the answer can cite
where a fact came from.
"""
from __future__ import annotations

import html
import ipaddress
import re
import socket
from typing import Any, Dict, List
from urllib.parse import quote, urlparse

import httpx

UA = "NEXORA-AI/0.3 (personal agent; +https://github.com/alghythahmd1-ui/nexora-ai)"

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def _clean(text: str) -> str:
    return _WS.sub(" ", html.unescape(_TAG.sub(" ", text or ""))).strip()


def _words(query: str) -> List[str]:
    return [w for w in re.findall(r"\w+", (query or "").lower()) if len(w) > 2]


STOPWORDS = {
    "latest", "version", "versions", "python", "what", "which", "about", "using",
    "with", "from", "that", "this", "have", "does", "news", "search", "please",
    "best", "good", "more", "info", "release", "releases", "update", "updates",
}


def _distinctive(query: str) -> List[str]:
    """Latin/technical or long words: the ones that actually identify the topic."""
    return [w for w in _words(query) if re.search(r"[a-z]", w) or len(w) >= 5]


def _score(query: str, item: Dict[str, Any]) -> int:
    """Cheap relevance: query words in the title or snippet, technical words weigh more."""
    text = f"{item.get('title', '')} {item.get('snippet', '')}".lower()
    hits = 0
    for word in _words(query):
        if word in text:
            hits += 3 if word in _distinctive(query) else 1
    engine = (item.get("engine") or "").split("-")[0]
    bonus = {"duckduckgo": 3, "stackoverflow": 2, "github": 2, "pypi": 4}.get(engine, 0)
    return hits * 10 + bonus


def _dedupe(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, out = set(), []
    for item in items:
        url = (item.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(item)
    return out


async def _instant_answer(client: httpx.AsyncClient, query: str) -> List[Dict[str, Any]]:
    response = await client.get(
        "https://api.duckduckgo.com/",
        params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
    )
    if response.status_code != 200:
        return []
    data = response.json()
    out: List[Dict[str, Any]] = []
    if data.get("AbstractText"):
        out.append(
            {
                "title": data.get("Heading") or query,
                "url": data.get("AbstractURL") or "",
                "snippet": data["AbstractText"][:400],
                "engine": "duckduckgo",
            }
        )
    for topic in data.get("RelatedTopics", []) or []:
        if isinstance(topic, dict) and topic.get("FirstURL"):
            out.append(
                {
                    "title": _clean(topic.get("Text", ""))[:120] or topic["FirstURL"],
                    "url": topic["FirstURL"],
                    "snippet": _clean(topic.get("Text", ""))[:300],
                    "engine": "duckduckgo",
                }
            )
        for nested in (topic.get("Topics", []) if isinstance(topic, dict) else []) or []:
            if nested.get("FirstURL"):
                out.append(
                    {
                        "title": _clean(nested.get("Text", ""))[:120],
                        "url": nested["FirstURL"],
                        "snippet": _clean(nested.get("Text", ""))[:300],
                        "engine": "duckduckgo",
                    }
                )
    return out


async def _wikipedia(client: httpx.AsyncClient, query: str, lang: str) -> List[Dict[str, Any]]:
    response = await client.get(
        f"https://{lang}.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": 3,
            "utf8": 1,
        },
    )
    if response.status_code != 200:
        return []
    payload = response.json()
    out = []
    for hit in (payload.get("query", {}) or {}).get("search", []) or []:
        title = hit.get("title", "")
        out.append(
            {
                "title": f"Wikipedia ({lang}): {title}",
                "url": f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
                "snippet": _clean(hit.get("snippet", ""))[:300],
                "engine": f"wikipedia-{lang}",
            }
        )
    return out


async def _stackexchange(client: httpx.AsyncClient, query: str) -> List[Dict[str, Any]]:
    response = await client.get(
        "https://api.stackexchange.com/2.3/search/advanced",
        params={
            "order": "desc",
            "sort": "relevance",
            "q": query,
            "site": "stackoverflow",
            "pagesize": 3,
            "filter": "default",
        },
    )
    if response.status_code != 200:
        return []
    payload = response.json()
    out = []
    for item in payload.get("items", []) or []:
        out.append(
            {
                "title": _clean(item.get("title", ""))[:140],
                "url": item.get("link", ""),
                "snippet": "Stack Overflow, score %s, %s answers"
                % (item.get("score"), item.get("answer_count")),
                "engine": "stackoverflow",
            }
        )
    return out


async def _github(client: httpx.AsyncClient, query: str) -> List[Dict[str, Any]]:
    response = await client.get(
        "https://api.github.com/search/repositories",
        params={"q": query, "sort": "stars", "order": "desc", "per_page": 3},
        headers={"Accept": "application/vnd.github+json"},
    )
    if response.status_code != 200:
        return []
    out = []
    for item in (response.json().get("items") or [])[:3]:
        out.append(
            {
                "title": f"GitHub: {item.get('full_name')}",
                "url": item.get("html_url", ""),
                "snippet": (item.get("description") or "")[:220],
                "engine": "github",
            }
        )
    return out


async def _pypi(client: httpx.AsyncClient, query: str) -> List[Dict[str, Any]]:
    """Latest release of any package the query names (real version facts, no key)."""
    out: List[Dict[str, Any]] = []
    for token in _distinctive(query)[:4]:
        if token in STOPWORDS or not re.fullmatch(r"[a-zA-Z0-9_.-]{2,40}", token):
            continue
        try:
            response = await client.get(f"https://pypi.org/pypi/{token}/json")
        except Exception:
            continue
        if response.status_code != 200:
            continue
        info = (response.json() or {}).get("info") or {}
        if not info.get("version"):
            continue
        out.append(
            {
                "title": f"PyPI: {info.get('name')} {info.get('version')}",
                "url": f"https://pypi.org/project/{info.get('name')}/",
                "snippet": (info.get("summary") or "")[:200],
                "engine": "pypi",
            }
        )
        break
    return out


async def web_search(query: str, limit: int = 5, timeout: float = 12.0) -> Dict[str, Any]:
    """Search the free providers and return citable results."""
    query = (query or "").strip()
    if not query:
        return {"query": query, "results": [], "providers": [], "note": "empty query"}

    latin = [w for w in _distinctive(query) if re.search(r"[a-z]", w) and w not in STOPWORDS]
    term = " ".join(latin) if latin else query

    headers = {"User-Agent": UA, "Accept": "application/json"}
    collected: List[Dict[str, Any]] = []
    used: List[str] = []
    failed: List[str] = []

    async with httpx.AsyncClient(timeout=timeout, headers=headers, follow_redirects=True) as client:
        for name, call in (
            ("duckduckgo", _instant_answer(client, term)),
            ("wikipedia-ar", _wikipedia(client, term, "ar")),
            ("wikipedia-en", _wikipedia(client, term, "en")),
            ("stackoverflow", _stackexchange(client, term)),
            ("github", _github(client, term)),
            ("pypi", _pypi(client, query)),
        ):
            try:
                items = await call
                if items:
                    used.append(name)
                    collected.extend(items)
            except Exception:
                failed.append(name)

    unique = _dedupe(collected)
    ranked = sorted(unique, key=lambda item: _score(query, item), reverse=True)
    relevant = [item for item in ranked if _score(query, item) > 0]
    distinct = _distinctive(query)
    if distinct and relevant:
        focused = [
            item
            for item in relevant
            if any(word in f"{item.get('title', '')} {item.get('snippet', '')}".lower() for word in distinct)
        ]
        if focused:
            relevant = focused
    results = (relevant or ranked)[: max(1, min(limit, 8))]
    note = ""
    if not results:
        note = (
            "مفيش نتائج من المصادر المجانية المتاحة. جرّب صياغة أقصر أو بالإنجليزي."
        )
    return {"query": query, "term": term, "results": results, "providers": used, "failed": failed, "note": note}


def _is_public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        address = info[4][0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    return True


async def fetch_page(url: str, timeout: float = 15.0, limit: int = 4000) -> Dict[str, Any]:
    """Fetch a page and return readable text, refusing internal addresses."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return {"error": "unsupported url"}
    if not _is_public_host(parsed.hostname):
        return {"error": "refused: host is not public"}

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers={"User-Agent": UA}) as client:
        response = await client.get(url)
    text = _clean(response.text)
    title_match = re.search(r"<title[^>]*>(.*?)</title>", response.text or "", re.S | re.I)
    return {
        "url": url,
        "status": response.status_code,
        "title": _clean(title_match.group(1)) if title_match else "",
        "text": text[:limit],
        "truncated": len(text) > limit,
    }
