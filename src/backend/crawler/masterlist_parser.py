"""r/respectthreads Master List & Thread Title Parser

Extracts structured verse, character, and version records from respect thread
wiki pages, post titles, and thread body content.
"""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from bs4 import BeautifulSoup
from pydantic import BaseModel

from src.backend.crawler.slugify import (
    generate_character_slug,
    generate_verse_slug,
    generate_version_slug,
)


class SkeletonRecord(BaseModel):
    verse_name: str
    verse_slug: str
    character_name: str
    character_slug: str
    version_name: str
    version_slug: str
    source_url: str
    raw_masterlist_data: Dict[str, Any]


def parse_wiki_html(html: str) -> List[Dict[str, Any]]:
    """Parse an r/respectthreads wiki HTML page into raw verse/character link entries.
    
    Walks wiki headings (<h2/h3/h4>) as verses and parses list items (<li><a href="...">)
    as character entries with canonical links (e.g. https://redd.it/16qr5qe).
    """
    soup = BeautifulSoup(html, "html.parser")
    entries = []
    seen_urls = set()

    # Find wiki body container
    content_container = soup.find("div", class_="wiki-page-content")
    if not content_container:
        content_container = soup.find("div", slot="text-body")
    if not content_container:
        content_container = soup

    headings = content_container.find_all(["h1", "h2", "h3", "h4"])
    for h in headings:
        verse_name = h.get_text().strip()
        # Clean heading text
        verse_name = re.sub(r"\[edit\]|\(\s*edit\s*\)", "", verse_name, flags=re.IGNORECASE).strip()
        if not verse_name or verse_name.lower().startswith("table of contents") or verse_name.lower() in ["other", "navigation"]:
            continue

        elem = h.find_next_sibling()
        while elem and elem.name not in ["h1", "h2", "h3"]:
            for a in elem.find_all("a", href=True):
                href = a["href"].strip()
                char_text = a.get_text().strip()

                # Filter valid respect thread links
                is_rt_link = (
                    "redd.it/" in href
                    or "reddit.com/r/respectthreads/comments/" in href
                    or "reddit.com/comments/" in href
                )

                if is_rt_link and char_text and href not in seen_urls:
                    seen_urls.add(href)
                    entries.append({
                        "verse_name": verse_name,
                        "raw_character_name": char_text,
                        "url": href,
                    })

            elem = elem.find_next_sibling()

    return entries


def create_skeleton_record(
    verse_name: str,
    raw_character_name: str,
    url: str,
    content_data: Optional[Dict[str, Any]] = None,
) -> SkeletonRecord:
    """Create a normalized SkeletonRecord from masterlist metadata and optional fetched content."""
    clean_char = raw_character_name.strip()

    # Strip [Respect] prefix if present
    clean_char = re.sub(r"^\[?\s*respect\s*\]?\s*[:-]?\s*", "", clean_char, flags=re.IGNORECASE).strip()

    # Check for embedded version in parentheses: e.g. "Son Goku (Super Saiyan 4)"
    version_name = "Base"
    character_name = clean_char

    match = re.search(r"^(.*?)\s*[\(\[]([^()\[\]]+)[\)\]]\s*$", clean_char)
    if match:
        base_name = match.group(1).strip()
        meta = match.group(2).strip()
        # If meta is not the verse itself, treat as version
        if meta.lower() != verse_name.lower():
            if "," in meta:
                parts = [p.strip() for p in meta.split(",", 1)]
                version_name = parts[1]
            else:
                version_name = meta
            character_name = base_name

    # Check common power-up prefixes: "Super Saiyan 4 Goku" -> Char: Goku, Ver: Super Saiyan 4
    form_match = re.search(
        r"^(Super Saiyan \d+|Ultra Instinct|Gear \d+|Bankai|Sage Mode)\s+(.*)$",
        character_name,
        flags=re.IGNORECASE,
    )
    if form_match:
        version_name = form_match.group(1).strip()
        character_name = form_match.group(2).strip()

    verse_slug = generate_verse_slug(verse_name)
    character_slug = generate_character_slug(verse_slug, character_name)
    version_slug = generate_version_slug(character_slug, version_name)

    source_url = url
    if content_data and content_data.get("url"):
        source_url = content_data["url"]

    raw_data: Dict[str, Any] = {
        "source": "r/respectthreads",
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "parsed_verse": verse_name,
        "parsed_character": character_name,
        "parsed_version": version_name,
        "canonical_masterlist_link": url,
    }

    if content_data:
        raw_data["reddit_title"] = content_data.get("title", f"Respect {character_name}")
        raw_data["raw_content"] = content_data.get("raw_content", "")
        raw_data["feat_links"] = content_data.get("feat_links", [])
        raw_data["content_length_chars"] = content_data.get("content_length", len(raw_data.get("raw_content", "")))

    return SkeletonRecord(
        verse_name=verse_name,
        verse_slug=verse_slug,
        character_name=character_name,
        character_slug=character_slug,
        version_name=version_name,
        version_slug=version_slug,
        source_url=source_url,
        raw_masterlist_data=raw_data,
    )


def parse_respect_thread_title(title: str, url: str = "", author: str = "") -> Optional[SkeletonRecord]:
    """Legacy parser for standard r/respectthreads titles (used for file-based seed ingestion)."""
    clean_title = title.strip()
    clean_title = re.sub(r"^\[?\s*respect\s*\]?\s*[:-]?\s*", "", clean_title, flags=re.IGNORECASE).strip()
    if not clean_title:
        return None

    match = re.search(r"^(.*?)\s*[\(\[]([^()\[\]]+)[\)\]]\s*$", clean_title)
    if match:
        raw_char = match.group(1).strip()
        raw_meta = match.group(2).strip()
        if "," in raw_meta:
            parts = [p.strip() for p in raw_meta.split(",", 1)]
            verse_name = parts[0]
            version_name = parts[1]
        else:
            verse_name = raw_meta
            version_name = "Base"
        character_name = raw_char
    else:
        character_name = clean_title
        verse_name = "General / Standalone"
        version_name = "Base"

    verse_slug = generate_verse_slug(verse_name)
    character_slug = generate_character_slug(verse_slug, character_name)
    version_slug = generate_version_slug(character_slug, version_name)

    raw_data = {
        "reddit_title": title,
        "parsed_character": character_name,
        "parsed_verse": verse_name,
        "parsed_version": version_name,
        "reddit_author": author,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "source": "r/respectthreads",
    }

    return SkeletonRecord(
        verse_name=verse_name,
        verse_slug=verse_slug,
        character_name=character_name,
        character_slug=character_slug,
        version_name=version_name,
        version_slug=version_slug,
        source_url=url,
        raw_masterlist_data=raw_data,
    )


def parse_thread_batch(threads: List[Dict[str, Any]]) -> List[SkeletonRecord]:
    """Parse a batch of Reddit thread dictionaries into SkeletonRecords."""
    skeletons = []
    seen_version_slugs = set()

    for item in threads:
        title = item.get("title", "")
        url = item.get("url", "")
        author = item.get("author", "")

        record = parse_respect_thread_title(title=title, url=url, author=author)
        if record and record.version_slug not in seen_version_slugs:
            seen_version_slugs.add(record.version_slug)
            skeletons.append(record)

    return skeletons
