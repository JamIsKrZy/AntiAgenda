"""Best effort character portrait lookup using Wikipedia's public API."""

import logging
from typing import Any, Optional

import httpx

logger = logging.getLogger("antiagenda.parser.image_fetcher")
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"


async def fetch_character_image(character_name: str, verse_name: str = "") -> Optional[dict[str, str]]:
    """Return a Wikipedia thumbnail and article URL, or None if no image is found."""
    query = " ".join(part for part in (character_name.strip(), verse_name.strip()) if part)
    if not character_name.strip():
        return None

    params: dict[str, Any] = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": 0,
        "gsrlimit": 5,
        "prop": "pageimages",
        "piprop": "thumbnail",
        "pithumbsize": 600,
        "redirects": 1,
    }
    headers = {"User-Agent": "AntiAgenda/1.0 (character portrait lookup)"}
    try:
        async with httpx.AsyncClient(timeout=8.0, headers=headers) as client:
            response = await client.get(WIKIPEDIA_API, params=params)
            response.raise_for_status()
            pages = response.json().get("query", {}).get("pages", {})
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("Wikipedia image lookup failed for %r: %s", character_name, exc)
        return None

    # Prefer the most relevant search result with an available thumbnail.
    for page in sorted(pages.values(), key=lambda item: item.get("index", 999)):
        thumbnail = page.get("thumbnail", {}).get("source")
        if thumbnail:
            return {
                "image_url": thumbnail,
                "image_source_url": "https://en.wikipedia.org/?curid=" + str(page["pageid"]),
            }
    return None
