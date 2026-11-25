"""Deterministic Slug Generation Utility

Generates consistent, URL-safe, lowercase slugs for verses, characters,
and character versions to guarantee collision-free relational lineage.
"""

import re
import unicodedata


def slugify_text(text: str) -> str:
    """Convert arbitrary text into a normalized, URL-safe slug.

    Examples:
        "Dragon Ball Z" -> "dragon-ball-z"
        "Spider-Man (Earth-616)" -> "spider-man-earth-616"
        "Goku (Super Saiyan 4)" -> "goku-super-saiyan-4"
    """
    if not text:
        return "unknown"

    # Normalize unicode characters (e.g. accents)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    # Convert to lowercase
    text = text.lower()
    # Replace parentheses and brackets with hyphens
    text = re.sub(r"[()\[\]{}]", "-", text)
    # Remove characters that are not alphanumeric, hyphens, or whitespace
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    # Replace whitespace and underscores with a single hyphen
    text = re.sub(r"[\s_]+", "-", text)
    # Collapse multiple consecutive hyphens into one
    text = re.sub(r"-+", "-", text)
    # Strip leading and trailing hyphens
    text = text.strip("-")

    return text or "unknown"


def generate_verse_slug(verse_name: str) -> str:
    """Generate slug for a verse / universe."""
    return slugify_text(verse_name)


def generate_character_slug(verse_slug: str, character_name: str) -> str:
    """Generate slug for a character scoped by verse.

    Example:
        ("dragon-ball", "Son Goku") -> "dragon-ball-son-goku"
    """
    clean_char = slugify_text(character_name)
    # If character name already includes the verse prefix, avoid duplication
    if clean_char.startswith(f"{verse_slug}-"):
        return clean_char
    return f"{verse_slug}-{clean_char}"


def generate_version_slug(character_slug: str, version_name: str) -> str:
    """Generate slug for a character version scoped by character.

    Example:
        ("dragon-ball-son-goku", "Super Saiyan 4") -> "dragon-ball-son-goku-super-saiyan-4"
        ("dragon-ball-son-goku", "Base") -> "dragon-ball-son-goku-base"
    """
    clean_ver = slugify_text(version_name)
    if clean_ver == "base" or clean_ver == "":
        return f"{character_slug}-base"
    if clean_ver.startswith(f"{character_slug}-"):
        return clean_ver
    return f"{character_slug}-{clean_ver}"
