"""Unit Tests for r/respectthreads Master List Parser & Slug Generation"""

import unittest
from src.backend.crawler.masterlist_parser import (
    create_skeleton_record,
    parse_wiki_html,
    parse_respect_thread_title,
)
from src.backend.crawler.slugify import (
    generate_character_slug,
    generate_verse_slug,
    generate_version_slug,
)

SAMPLE_WIKI_HTML = """
<div class="wiki-page-content">
    <h3 id="wiki_jujutsu_kaisen">Jujutsu Kaisen</h3>
    <p><em>Adults</em></p>
    <ul>
        <li><a href="https://redd.it/16qr5qe">Satoru Gojo</a></li>
        <li><a href="https://redd.it/1awdpjn">Ryomen Sukuna</a></li>
    </ul>
    <p><em>Tokyo High</em></p>
    <ul>
        <li><a href="https://redd.it/1fs37f9">Yuji Itadori</a></li>
    </ul>
    <h3 id="wiki_dragon_ball">Dragon Ball</h3>
    <ul>
        <li><a href="https://redd.it/6t50li">Son Goku</a></li>
        <li><a href="https://redd.it/7s82y4">Son Goku (Super Saiyan 4)</a></li>
    </ul>
</div>
"""


class TestMasterlistParser(unittest.TestCase):
    def test_parse_wiki_html(self):
        entries = parse_wiki_html(SAMPLE_WIKI_HTML)
        self.assertEqual(len(entries), 5)

        gojo = next(e for e in entries if e["raw_character_name"] == "Satoru Gojo")
        self.assertEqual(gojo["verse_name"], "Jujutsu Kaisen")
        self.assertEqual(gojo["url"], "https://redd.it/16qr5qe")

        sukuna = next(e for e in entries if e["raw_character_name"] == "Ryomen Sukuna")
        self.assertEqual(sukuna["verse_name"], "Jujutsu Kaisen")
        self.assertEqual(sukuna["url"], "https://redd.it/1awdpjn")

    def test_create_skeleton_record_with_content(self):
        sample_content = {
            "title": "Respect Satoru Gojo (Jujutsu Kaisen)",
            "url": "https://www.reddit.com/r/respectthreads/comments/16qr5qe/respect_satoru_gojo_jujutsu_kaisen/",
            "raw_content": "Respect Satoru Gojo!\nThroughout heaven and earth, I alone am the honored one.",
            "feat_links": [
                {"text": "Honored one", "url": "https://imgur.com/a/hsCDytN"},
                {"text": "Limitless", "url": "https://imgur.com/a/MRcxSTs"},
            ],
            "content_length": 14310,
        }

        record = create_skeleton_record(
            verse_name="Jujutsu Kaisen",
            raw_character_name="Satoru Gojo",
            url="https://redd.it/16qr5qe",
            content_data=sample_content,
        )

        self.assertEqual(record.verse_name, "Jujutsu Kaisen")
        self.assertEqual(record.verse_slug, "jujutsu-kaisen")
        self.assertEqual(record.character_name, "Satoru Gojo")
        self.assertEqual(record.character_slug, "jujutsu-kaisen-satoru-gojo")
        self.assertEqual(record.version_name, "Base")
        self.assertEqual(record.version_slug, "jujutsu-kaisen-satoru-gojo-base")
        self.assertEqual(record.source_url, sample_content["url"])
        self.assertEqual(record.raw_masterlist_data["canonical_masterlist_link"], "https://redd.it/16qr5qe")
        self.assertEqual(record.raw_masterlist_data["content_length_chars"], 14310)
        self.assertEqual(len(record.raw_masterlist_data["feat_links"]), 2)
        self.assertIn("Throughout heaven and earth", record.raw_masterlist_data["raw_content"])

    def test_slug_generation_and_versions(self):
        verse_slug = generate_verse_slug("Dragon Ball")
        self.assertEqual(verse_slug, "dragon-ball")

        char_slug = generate_character_slug(verse_slug, "Son Goku")
        self.assertEqual(char_slug, "dragon-ball-son-goku")

        base_ver_slug = generate_version_slug(char_slug, "Base")
        self.assertEqual(base_ver_slug, "dragon-ball-son-goku-base")

        ssj4_ver_slug = generate_version_slug(char_slug, "Super Saiyan 4")
        self.assertEqual(ssj4_ver_slug, "dragon-ball-son-goku-super-saiyan-4")


if __name__ == "__main__":
    import json
    from pathlib import Path

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestMasterlistParser)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Export test summary and records to JSON
    results_dir = Path(__file__).resolve().parents[1] / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / "test_masterlist_parser_results.json"

    test_data = {
        "tests_run": result.testsRun,
        "was_successful": result.wasSuccessful(),
        "failures_count": len(result.failures),
        "errors_count": len(result.errors),
        "failures": [str(f) for f in result.failures],
        "errors": [str(e) for e in result.errors],
    }
    out_file.write_text(json.dumps(test_data, indent=2), encoding="utf-8")
    print(f"\n📊 Test results saved to JSON: {out_file.resolve()}")

