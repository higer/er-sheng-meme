"""
二圣 Meme 分析系统 - 推文抓取模块
支持 Nitter HTML 解析 + RSSHub 备用
"""
import re
import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass, asdict, field
from typing import Optional

import httpx
from bs4 import BeautifulSoup
from loguru import logger

import config


@dataclass
class Tweet:
    """推文数据结构"""
    id: str
    author: str
    text: str
    timestamp: str
    url: str
    likes: int = 0
    retweets: int = 0
    replies: int = 0
    hashtags: list = field(default_factory=list)
    cashtags: list = field(default_factory=list)

    def content_hash(self) -> str:
        return hashlib.md5(f"{self.author}:{self.text[:100]}".encode()).hexdigest()


# ---------------------------------------------------------------------------
# 持久化 - 记录已抓取的推文 ID，避免重复推送
# ---------------------------------------------------------------------------
SEEN_FILE = config.DATA_DIR / "seen_tweets.json"


def _load_seen() -> set:
    if SEEN_FILE.exists():
        return set(json.loads(SEEN_FILE.read_text()))
    return set()


def _save_seen(seen: set):
    # 只保留最近 2000 条
    trimmed = sorted(seen)[-2000:]
    SEEN_FILE.write_text(json.dumps(trimmed, ensure_ascii=False))


# ---------------------------------------------------------------------------
# HTTP 客户端
# ---------------------------------------------------------------------------
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


def _get_client() -> httpx.Client:
    return httpx.Client(
        headers=HEADERS,
        follow_redirects=True,
        timeout=httpx.Timeout(20.0),
    )


# ---------------------------------------------------------------------------
# 方式 1：Nitter HTML 抓取
# ---------------------------------------------------------------------------
def _parse_nitter_html(html: str, username: str) -> list[Tweet]:
    """解析 Nitter 页面 HTML，提取推文列表"""
    soup = BeautifulSoup(html, "lxml")
    tweets = []

    for item in soup.select(".timeline-item"):
        # 跳过置顶 / 转推标识
        pinned = item.select_one(".pinned")
        if pinned:
            continue

        content_el = item.select_one(".tweet-content")
        if not content_el:
            continue

        text = content_el.get_text(separator=" ", strip=True)

        # 提取推文链接 -> 推文 ID
        link_el = item.select_one("a.tweet-link")
        tweet_url = ""
        tweet_id = ""
        if link_el:
            href = link_el.get("href", "")
            tweet_url = f"https://x.com{href}" if href.startswith("/") else href
            match = re.search(r"/status/(\d+)", href)
            if match:
                tweet_id = match.group(1)

        if not tweet_id:
            tweet_id = hashlib.md5(text[:80].encode()).hexdigest()[:16]

        # 时间
        time_el = item.select_one("span.tweet-date a")
        timestamp = ""
        if time_el:
            title = time_el.get("title", "")
            timestamp = title if title else time_el.get_text(strip=True)

        # 互动数据
        def _parse_stat(selector: str) -> int:
            el = item.select_one(selector)
            if el:
                num = re.sub(r"[^\d]", "", el.get_text())
                return int(num) if num else 0
            return 0

        likes = _parse_stat(".icon-heart + .tweet-stat-num, .tweet-stat .icon-heart")
        retweets = _parse_stat(".icon-retweet + .tweet-stat-num, .tweet-stat .icon-retweet")
        replies = _parse_stat(".icon-comment + .tweet-stat-num, .tweet-stat .icon-comment")

        # 提取 hashtags 和 cashtags
        hashtags = re.findall(r"#(\w+)", text)
        cashtags = re.findall(r"\$([A-Za-z]{2,10})", text)

        tweets.append(Tweet(
            id=tweet_id,
            author=username,
            text=text,
            timestamp=timestamp,
            url=tweet_url,
            likes=likes,
            retweets=retweets,
            replies=replies,
            hashtags=hashtags,
            cashtags=cashtags,
        ))

    return tweets


def fetch_via_nitter(username: str) -> list[Tweet]:
    """依次尝试多个 Nitter 实例抓取推文"""
    client = _get_client()
    for instance in config.NITTER_INSTANCES:
        url = f"{instance}/{username}"
        try:
            logger.info(f"尝试 Nitter 实例: {url}")
            resp = client.get(url)
            if resp.status_code == 200:
                tweets = _parse_nitter_html(resp.text, username)
                if tweets:
                    logger.success(f"从 {instance} 获取到 {len(tweets)} 条推文 (@{username})")
                    return tweets
                logger.warning(f"页面解析为空: {instance}")
            else:
                logger.warning(f"HTTP {resp.status_code}: {instance}")
        except Exception as e:
            logger.warning(f"Nitter 实例失败 {instance}: {e}")
    client.close()
    return []


# ---------------------------------------------------------------------------
# 方式 2：RSSHub 备用
# ---------------------------------------------------------------------------
def fetch_via_rsshub(username: str) -> list[Tweet]:
    """通过 RSSHub 的 Twitter 路由获取推文"""
    client = _get_client()
    for instance in config.RSSHUB_INSTANCES:
        url = f"{instance}/twitter/user/{username}"
        try:
            logger.info(f"尝试 RSSHub: {url}")
            resp = client.get(url)
            if resp.status_code == 200:
                tweets = _parse_rsshub_xml(resp.text, username)
                if tweets:
                    logger.success(f"从 RSSHub 获取到 {len(tweets)} 条推文 (@{username})")
                    return tweets
        except Exception as e:
            logger.warning(f"RSSHub 失败 {instance}: {e}")
    client.close()
    return []


def _parse_rsshub_xml(xml_text: str, username: str) -> list[Tweet]:
    """解析 RSS XML"""
    soup = BeautifulSoup(xml_text, "lxml-xml")
    tweets = []
    for item in soup.find_all("item"):
        title = item.find("title")
        link = item.find("link")
        desc = item.find("description")
        pub_date = item.find("pubDate")

        text = title.get_text(strip=True) if title else ""
        if desc:
            # 从 description 提取纯文本（可能含 HTML）
            desc_soup = BeautifulSoup(desc.get_text(), "html.parser")
            full_text = desc_soup.get_text(separator=" ", strip=True)
            if len(full_text) > len(text):
                text = full_text

        tweet_url = link.get_text(strip=True) if link else ""
        match = re.search(r"/status/(\d+)", tweet_url)
        tweet_id = match.group(1) if match else hashlib.md5(text[:80].encode()).hexdigest()[:16]

        hashtags = re.findall(r"#(\w+)", text)
        cashtags = re.findall(r"\$([A-Za-z]{2,10})", text)

        tweets.append(Tweet(
            id=tweet_id,
            author=username,
            text=text,
            timestamp=pub_date.get_text(strip=True) if pub_date else "",
            url=tweet_url,
            hashtags=hashtags,
            cashtags=cashtags,
        ))
    return tweets


# ---------------------------------------------------------------------------
# 统一入口
# ---------------------------------------------------------------------------
def fetch_tweets(username: str) -> list[Tweet]:
    """
    按优先级尝试获取推文：Nitter -> RSSHub
    返回去重后的新推文列表
    """
    seen = _load_seen()

    tweets = fetch_via_nitter(username)
    if not tweets:
        logger.info(f"Nitter 全部失败，尝试 RSSHub (@{username})")
        tweets = fetch_via_rsshub(username)

    if not tweets:
        logger.error(f"所有数据源均失败 (@{username})")
        return []

    # 去重
    new_tweets = [t for t in tweets if t.id not in seen]
    for t in new_tweets:
        seen.add(t.id)
    _save_seen(seen)

    logger.info(f"@{username}: {len(new_tweets)} 条新推文 / {len(tweets)} 条总计")
    return new_tweets


def fetch_all_targets() -> dict[str, list[Tweet]]:
    """抓取所有目标账号的推文"""
    result = {}
    for username in config.TARGET_ACCOUNTS:
        result[username] = fetch_tweets(username)
    return result
