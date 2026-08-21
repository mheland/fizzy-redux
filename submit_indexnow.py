#!/usr/bin/env python3
"""
IndexNow submission script for magnushelander.se

Submits URLs to the IndexNow API (https://www.indexnow.org/) so Bing, Yandex
and other participating search engines pick up new/changed content without
waiting for their next crawl. Adapted from imago-website-v3/upload_to_bunny.py,
which does the same thing for a static Astro build — this version works
against a live Ghost site instead, pulling the URL list from Ghost's own
sitemap rather than a local dist/ folder.

A key file hosted in a subfolder can only validate URLs under that same
subfolder (see indexnow.org/documentation), so the key must live at the
theme root, not under assets/. Ghost serves non-.hbs files sitting in the
active theme's root directory directly (confirmed via ddd.txt), so
<key>.txt here ends up reachable at https://magnushelander.se/<key>.txt,
which covers the whole site.

Usage:
    python3 submit_indexnow.py                # submit every URL in the sitemap
    python3 submit_indexnow.py /some-post/     # submit one specific path
"""

import sys
from pathlib import Path
from typing import List, Optional
from urllib.parse import urljoin
from xml.etree import ElementTree

import requests

SITE_URL = "https://magnushelander.se"
KEY_DIR = Path(__file__).parent
SITEMAPS = ["sitemap-pages.xml", "sitemap-posts.xml"]

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def detect_key() -> Optional[str]:
    """Find the 32-char hex IndexNow key file in assets/built/."""
    for f in KEY_DIR.glob("*.txt"):
        if len(f.stem) == 32 and all(c in "0123456789abcdef" for c in f.stem.lower()):
            return f.stem
    return None


def fetch_sitemap_urls() -> List[str]:
    """Pull every <loc> out of Ghost's own sitemap-pages.xml / sitemap-posts.xml."""
    urls = []
    for name in SITEMAPS:
        resp = requests.get(f"{SITE_URL}/{name}", timeout=30)
        resp.raise_for_status()
        root = ElementTree.fromstring(resp.content)
        for loc in root.findall(".//sm:url/sm:loc", SITEMAP_NS):
            if loc.text:
                urls.append(loc.text.strip())
    return urls


def submit(urls: List[str], key: str) -> bool:
    if not urls:
        print("No URLs to submit.")
        return True

    payload = {
        "host": SITE_URL.replace("https://", "").replace("http://", ""),
        "key": key,
        "keyLocation": f"{SITE_URL}/{key}.txt",
        "urlList": urls,
    }

    print(f"Submitting {len(urls)} URL(s) to IndexNow...")
    for i, url in enumerate(urls, 1):
        print(f"  {i}. {url}")

    try:
        resp = requests.post(
            "https://api.indexnow.org/IndexNow",
            json=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=30,
        )
    except requests.exceptions.RequestException as e:
        print(f"✗ Network error: {e}")
        return False

    if resp.status_code in (200, 202):
        print(f"✓ Submitted successfully (status {resp.status_code})")
        return True

    print(f"✗ Submission failed: {resp.status_code}")
    if resp.text:
        print(f"  Response: {resp.text}")
    return False


def main():
    key = detect_key()
    if not key:
        print(f"✗ No IndexNow key file found in {KEY_DIR}")
        print("  Expected a 32-char hex .txt file, e.g. assets/built/<key>.txt")
        sys.exit(1)

    print(f"Using IndexNow key: {key}")
    print(f"Key location: {SITE_URL}/{key}.txt\n")

    if len(sys.argv) > 1:
        # explicit path(s) passed on the command line
        urls = [urljoin(SITE_URL + "/", p.lstrip("/")) for p in sys.argv[1:]]
    else:
        urls = fetch_sitemap_urls()

    success = submit(urls, key)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
