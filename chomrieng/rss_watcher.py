from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

import requests


@dataclass(frozen=True)
class FeedItem:
    title: str
    url: str
    published: str = ""
    feed_title: str = ""


def parse_feed_xml(xml_text: str) -> list[FeedItem]:
    """Parse YouTube channel Atom feeds and standard RSS/podcast feeds."""
    raw = (xml_text or "").strip()
    if not raw:
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []

    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1].lower()

    items: list[FeedItem] = []
    root_tag = local(root.tag)

    # Atom feed (YouTube channels: https://www.youtube.com/feeds/videos.xml?channel_id=...)
    if root_tag == "feed":
        feed_title = ""
        for ch in root:
            if local(ch.tag) == "title" and ch.text:
                feed_title = ch.text.strip()
                break
        for el in root:
            if local(el.tag) != "entry":
                continue
            title = ""
            url = ""
            published = ""
            for child in el:
                name = local(child.tag)
                if name == "title" and child.text:
                    title = child.text.strip()
                elif name == "published" and child.text:
                    published = child.text.strip()
                elif name == "link":
                    href = (child.attrib.get("href") or "").strip()
                    if href and not url:
                        url = href
            if url:
                items.append(FeedItem(title=title or url, url=url, published=published, feed_title=feed_title))
        return items

    # RSS 2.0 feed
    channel = next((c for c in root if local(c.tag) == "channel"), root)
    feed_title = ""
    for ch in channel:
        if local(ch.tag) == "title" and ch.text:
            feed_title = ch.text.strip()
            break
    for el in channel:
        if local(el.tag) != "item":
            continue
        title = ""
        url = ""
        published = ""
        for child in el:
            name = local(child.tag)
            if name == "title" and child.text:
                title = child.text.strip()
            elif name == "pubdate" and child.text:
                published = child.text.strip()
            elif name == "link" and child.text and not url:
                url = child.text.strip()
            elif name == "enclosure":
                enc_url = (child.attrib.get("url") or "").strip()
                if enc_url:
                    url = enc_url
        if url:
            items.append(FeedItem(title=title or url, url=url, published=published, feed_title=feed_title))
    return items


def fetch_feed_items(feed_url: str, timeout: int = 10, limit: int = 10) -> list[FeedItem]:
    clean = (feed_url or "").strip()
    if not clean.startswith(("http://", "https://")):
        return []
    resp = requests.get(
        clean,
        headers={"User-Agent": "Mozilla/5.0 (compatible; KHUN-Download-Manager/6.0)"},
        timeout=timeout,
    )
    resp.raise_for_status()
    return parse_feed_xml(resp.text)[:limit]
