from typing import Any

from duckduckgo_search import DDGS


def web_search_summaries(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """Lightweight web snippets for NL intent enrichment (no API key)."""
    out: list[dict[str, Any]] = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                out.append(
                    {
                        "title": r.get("title"),
                        "href": r.get("href"),
                        "body": r.get("body"),
                    }
                )
    except Exception as e:
        out.append({"title": "search_error", "href": "", "body": str(e)})
    return out
