"""Thread Content Fetcher for Respect Threads

Resolves canonical source URLs (redd.it shortlinks, full Reddit threads, external citations)
and extracts the post body text, headers, and media citations.
Uses RedditClient (Playwright Firefox) to bypass anti-bot and cloud IP restrictions.
"""

import logging
import re
from typing import Any, Dict, List, Optional
import httpx

from src.backend.crawler.reddit_client import RedditClient

logger = logging.getLogger("antiagenda.parser.fetcher")


class ThreadFetcher:
    """Service to resolve character version source_url and retrieve raw thread content."""

    def __init__(self, reddit_client: Optional[RedditClient] = None):
        self._reddit_client = reddit_client
        self._owns_client = reddit_client is None

    async def _get_client(self) -> RedditClient:
        if self._reddit_client is None:
            self._reddit_client = RedditClient()
        return self._reddit_client

    async def fetch(self, source_url: str) -> Optional[Dict[str, Any]]:
        """Fetch the raw respect thread content and metadata from a source URL.

        Args:
            source_url: Canonical link, e.g. https://redd.it/16qr5qe or full reddit URL.

        Returns:
            Dict containing title, url, raw_content, feat_links, and content_length,
            or None if retrieval failed.
        """
        clean_url = source_url.strip()
        if not clean_url:
            logger.warning("Empty source_url passed to ThreadFetcher.")
            return None

        # 1. Attempt fast HTTP JSON fetch for Reddit posts (if Reddit permits)
        http_result = await self._try_http_reddit_json(clean_url)
        if http_result:
            return http_result

        # 2. Robust fallback via Playwright RedditClient (handles JS PoW and DOM hydration)
        client = await self._get_client()
        result = await client.fetch_thread_content(clean_url)
        if result and result.get("raw_content"):
            result["raw_content"] = self._clean_content(result["raw_content"])
            return result

        logger.error(f"Failed to fetch respect thread content from: {clean_url}")
        return None

    async def _try_http_reddit_json(self, url: str) -> Optional[Dict[str, Any]]:
        """Try fetching Reddit post directly via JSON API endpoint."""
        # Extract post ID from shortlink redd.it/<id> or /comments/<id>
        post_id = None
        match_short = re.search(r"redd\.it/([a-zA-Z0-9]+)", url)
        if match_short:
            post_id = match_short.group(1)
        else:
            match_long = re.search(r"/comments/([a-zA-Z0-9]+)", url)
            if match_long:
                post_id = match_long.group(1)

        if not post_id:
            return None

        json_url = f"https://www.reddit.com/comments/{post_id}.json"
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AntiAgenda/1.0.0 (by /u/rusperres)",
            "Accept": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as http_client:
                resp = await http_client.get(json_url, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and len(data) > 0:
                        post_data = data[0].get("data", {}).get("children", [{}])[0].get("data", {})
                        title = post_data.get("title", "")
                        selftext = post_data.get("selftext", "")
                        permalink = post_data.get("permalink", "")
                        canonical_url = f"https://www.reddit.com{permalink}" if permalink else url

                        if selftext:
                            # Extract external markdown links: [text](http://...)
                            links: List[Dict[str, str]] = []
                            for m in re.finditer(r"\[([^\]]+)\]\((https?://[^\)]+)\)", selftext):
                                links.append({"text": m.group(1).strip(), "url": m.group(2).strip()})

                            return {
                                "title": title,
                                "url": canonical_url,
                                "canonical_url": url,
                                "raw_content": self._clean_content(selftext),
                                "feat_links": links,
                                "content_length": len(selftext),
                                "fetched_via": "http_json",
                            }
        except Exception:
            # Silently fall back to Playwright
            pass

        return None

    def _clean_content(self, raw_text: str) -> str:
        """Normalize line endings and collapse excessive consecutive blank lines."""
        text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        # Collapse 3 or more blank lines into 2
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    async def close(self) -> None:
        """Close underlying browser client if owned."""
        if self._owns_client and self._reddit_client is not None:
            await self._reddit_client.close()
            self._reddit_client = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
