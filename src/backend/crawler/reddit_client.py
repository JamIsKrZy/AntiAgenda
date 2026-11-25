"""Reddit Client for r/respectthreads Crawling & Scraping

Uses Playwright with headless Firefox to reliably bypass Reddit anti-bot Proof-of-Work
challenges, follow canonical redd.it shortlinks, and extract full post markdown / content.
Supports optional Reddit login via REDDIT_USERNAME and REDDIT_PASSWORD in .env.
"""

import asyncio
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from bs4 import BeautifulSoup
from playwright.async_api import Browser, BrowserContext, Playwright, async_playwright


class RedditClient:
    """Async headless client for crawling r/respectthreads wiki and threads."""

    WIKI_BASE = "https://www.reddit.com/r/respectthreads/wiki"
    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
    )

    def __init__(self):
        self.username = os.getenv("REDDIT_USERNAME")
        self.password = os.getenv("REDDIT_PASSWORD")
        self.user_agent = os.getenv("REDDIT_USER_AGENT", self.DEFAULT_USER_AGENT)
        
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._logged_in: bool = False

    async def _init_browser(self) -> BrowserContext:
        """Initialize playwright browser and context if not already active."""
        if self._context is None:
            if self._playwright is None:
                self._playwright = await async_playwright().start()
            if self._browser is None:
                self._browser = await self._playwright.firefox.launch(headless=True)
            self._context = await self._browser.new_context(
                user_agent=self.user_agent,
                viewport={"width": 1280, "height": 800},
            )
        return self._context

    async def login_if_configured(self) -> bool:
        """Attempt to log in to Reddit using REDDIT_USERNAME and REDDIT_PASSWORD if configured."""
        if self._logged_in:
            return True
        if not self.username or not self.password:
            return False

        try:
            context = await self._init_browser()
            page = await context.new_page()
            print(f"🔑 Attempting Reddit login for user: {self.username}...")
            await page.goto("https://www.reddit.com/login", wait_until="load", timeout=30000)
            await asyncio.sleep(3)

            # Modern Reddit login form
            user_input = page.locator('input[name="username"], input#login-username, input[type="text"]').first
            pass_input = page.locator('input[name="password"], input#login-password, input[type="password"]').first

            if await user_input.count() > 0 and await pass_input.count() > 0:
                await user_input.fill(self.username)
                await pass_input.fill(self.password)
                submit_button = page.locator('button[type="submit"]').first
                if await submit_button.count() > 0:
                    await submit_button.click()
                    await asyncio.sleep(4)
                print("✅ Login form submitted successfully.")
                self._logged_in = True
            await page.close()
            return True
        except Exception as exc:
            print(f"⚠️ Reddit login encountered an exception (continuing in guest mode): {exc}")
            return False

    async def fetch_wiki_html(self, category: str = "anime") -> str:
        """Fetch raw HTML of an r/respectthreads wiki masterlist page.
        
        Args:
            category: Wiki subpage, e.g. "anime", "comics", "literature", "video_games".
        """
        context = await self._init_browser()
        page = await context.new_page()
        wiki_url = f"{self.WIKI_BASE}/{category.strip('/')}"
        
        print(f"🌐 Fetching masterlist wiki from: {wiki_url}...")
        try:
            await page.goto(wiki_url, wait_until="load", timeout=45000)
            # Allow time for Reddit Proof-of-Work challenge and DOM hydration
            await asyncio.sleep(4)
            html = await page.content()
            return html
        finally:
            await page.close()

    async def fetch_thread_content(self, thread_url: str) -> Optional[Dict[str, Any]]:
        """Fetch respect thread body markdown/text and citations for a character.
        
        Follows shortlinks (e.g. https://redd.it/16qr5qe) to the resolved Reddit post.
        """
        context = await self._init_browser()
        page = await context.new_page()
        
        clean_url = thread_url.strip()
        print(f"📄 Fetching thread content from: {clean_url}...")
        
        try:
            await page.goto(clean_url, wait_until="load", timeout=30000)
            # Allow challenge solve and shreddit post hydration
            await asyncio.sleep(4)
            
            resolved_url = page.url
            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            
            # Extract title
            title = ""
            h1 = soup.find("h1")
            if h1:
                title = h1.get_text().strip()
            elif soup.title:
                title = soup.title.string.strip()
                title = title.replace(" : r/respectthreads", "").replace(" - Reddit", "")

            # In modern Reddit (shreddit), post content is in slot="text-body"
            post_body = soup.find("div", slot="text-body")
            if not post_body:
                post_body = soup.find("shreddit-post")
            if not post_body:
                post_body = soup.find("div", class_="entry")

            raw_content = ""
            feat_links = []
            if post_body:
                raw_content = post_body.get_text(separator="\n").strip()
                # Extract all external feat citations/links (e.g. imgur, streamable, mangadex)
                for a in post_body.find_all("a", href=True):
                    href = a["href"].strip()
                    txt = a.get_text().strip()
                    if href.startswith("http") and not href.startswith("https://www.reddit.com/r/respectthreads/wiki"):
                        feat_links.append({"text": txt or "source", "url": href})

            return {
                "title": title,
                "url": resolved_url,
                "canonical_url": clean_url,
                "raw_content": raw_content,
                "feat_links": feat_links,
                "content_length": len(raw_content),
                "scraped_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            print(f"⚠️ Failed to fetch thread content from {clean_url}: {exc}")
            return None
        finally:
            await page.close()

    async def close(self) -> None:
        """Close browser context and playwright runtime."""
        if self._context:
            await self._context.close()
            self._context = None
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
