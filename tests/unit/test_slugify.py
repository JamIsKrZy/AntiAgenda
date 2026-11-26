"""Unit Tests for Deterministic Slug Generation (TICKET-009).

Tests:
1. `slugify_text` normalization, unicode stripping, punctuation handling.
2. `generate_verse_slug` consistency.
3. `generate_character_slug` verse prefix scoping without duplication.
4. `generate_version_slug` character prefix scoping and base fallback.
"""

import pytest

from src.backend.crawler.slugify import (
    generate_character_slug,
    generate_verse_slug,
    generate_version_slug,
    slugify_text,
)


def test_slugify_basic_text():
    """Verify standard lowercase and hyphen replacement."""
    assert slugify_text("Dragon Ball Z") == "dragon-ball-z"
    assert slugify_text("Spider-Man") == "spider-man"
    assert slugify_text("Jujutsu Kaisen") == "jujutsu-kaisen"


def test_slugify_unicode_and_accents():
    """Verify accents and unicode are cleanly transliterated or stripped."""
    assert slugify_text("Pokémon") == "pokemon"
    assert slugify_text("Goku (超サイヤ人)") == "goku"
    assert slugify_text("Léon: The Professional") == "leon-the-professional"


def test_slugify_special_characters_and_parentheses():
    """Verify parentheses and special symbols collapse cleanly into hyphens."""
    assert slugify_text("Thor (Earth-616) [Classic]") == "thor-earth-616-classic"
    assert slugify_text("Iron Man #55 @ Marvel!") == "iron-man-55-marvel"
    assert slugify_text("   ---Multiple---Spaces & Hyphens---   ") == "multiple-spaces-hyphens"


def test_slugify_empty_fallback():
    """Verify empty or non-string inputs fallback safely."""
    assert slugify_text("") == "unknown"
    assert slugify_text("   ") == "unknown"
    assert slugify_text("!@#$%^&*()") == "unknown"


def test_generate_verse_slug():
    """Verify verse slug generation matches expected convention."""
    assert generate_verse_slug("Marvel Comics") == "marvel-comics"
    assert generate_verse_slug("DC Universe") == "dc-universe"


def test_generate_character_slug():
    """Verify character slugs are properly scoped by verse to prevent global collisions."""
    assert generate_character_slug("dragon-ball", "Son Goku") == "dragon-ball-son-goku"
    assert generate_character_slug("marvel-comics", "Thor Odinson") == "marvel-comics-thor-odinson"

    # Avoid duplicate verse prefix if already included
    assert (
        generate_character_slug("dragon-ball", "dragon-ball-son-goku")
        == "dragon-ball-son-goku"
    )


def test_generate_version_slug():
    """Verify version slugs are properly scoped by character slug."""
    char_slug = "dragon-ball-son-goku"

    assert generate_version_slug(char_slug, "Super Saiyan 4") == "dragon-ball-son-goku-super-saiyan-4"
    assert generate_version_slug(char_slug, "Base") == "dragon-ball-son-goku-base"
    assert generate_version_slug(char_slug, "base") == "dragon-ball-son-goku-base"

    # Avoid duplicate prefix
    assert (
        generate_version_slug(char_slug, "dragon-ball-son-goku-ssj")
        == "dragon-ball-son-goku-ssj"
    )
