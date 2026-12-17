import re

import httpx
from ddgs import DDGS

_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"


def web_search(query: str, max_results: int = 5) -> dict:
    """Search the web with DuckDuckGo (no API key) and return titles, URLs and snippets."""
    max_results = max(1, min(max_results, 10))
    with DDGS() as ddgs:
        results = list(ddgs.text(query, max_results=max_results))
    cleaned = []
    for r in results:
        url = r.get("href") or ""
        if url.startswith("/"):
            url = f"https://duckduckgo.com{url}"
        cleaned.append({"title": r.get("title"), "url": url, "snippet": r.get("body")})
    return {"results": cleaned}


def fetch_page(url: str, max_chars: int = 6000) -> dict:
    """Fetch one web page with httpx and return its readable text (tags stripped), truncated."""
    if not url.startswith(("http://", "https://")):
        raise ValueError("url must start with http:// or https://")
    resp = httpx.get(url, headers={"User-Agent": _UA}, timeout=20, follow_redirects=True)
    resp.raise_for_status()
    text = _strip_html(resp.text)
    return {"url": str(resp.url), "status": resp.status_code, "text": text[:max_chars]}


def _strip_html(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    html = re.sub(r"\s+", " ", html)
    return html.strip()
