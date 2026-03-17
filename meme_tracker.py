"""
二圣 Meme 分析系统 - BSC Meme 代币追踪模块
通过 DexScreener API 搜索与热点关键词相关的 BSC 链上代币
"""
import re
from dataclasses import dataclass
from typing import Optional

import httpx
from loguru import logger

import config
from analyzer import HotTopic


@dataclass
class MemeToken:
    """Meme 代币信息"""
    name: str
    symbol: str
    address: str
    chain: str
    pair_address: str
    dex: str
    price_usd: Optional[str]
    price_change_24h: Optional[float]
    volume_24h: Optional[float]
    liquidity_usd: Optional[float]
    market_cap: Optional[float]
    created_at: Optional[str]
    url: str
    matched_keyword: str

    @property
    def display_price(self) -> str:
        if self.price_usd:
            return f"${self.price_usd}"
        return "N/A"

    @property
    def display_change(self) -> str:
        if self.price_change_24h is not None:
            sign = "+" if self.price_change_24h >= 0 else ""
            return f"{sign}{self.price_change_24h:.1f}%"
        return "N/A"

    @property
    def display_volume(self) -> str:
        if self.volume_24h is not None:
            if self.volume_24h >= 1_000_000:
                return f"${self.volume_24h / 1_000_000:.1f}M"
            elif self.volume_24h >= 1_000:
                return f"${self.volume_24h / 1_000:.1f}K"
            return f"${self.volume_24h:.0f}"
        return "N/A"

    @property
    def display_liquidity(self) -> str:
        if self.liquidity_usd is not None:
            if self.liquidity_usd >= 1_000_000:
                return f"${self.liquidity_usd / 1_000_000:.1f}M"
            elif self.liquidity_usd >= 1_000:
                return f"${self.liquidity_usd / 1_000:.1f}K"
            return f"${self.liquidity_usd:.0f}"
        return "N/A"


def search_tokens_by_keyword(keyword: str) -> list[MemeToken]:
    """
    通过 DexScreener 搜索 API 查找 BSC 链上与关键词匹配的代币
    """
    url = f"{config.DEXSCREENER_BASE_URL}/latest/dex/search"
    params = {"q": keyword}

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:
        logger.warning(f"DexScreener 搜索失败 [{keyword}]: {e}")
        return []

    pairs = data.get("pairs", [])
    if not pairs:
        return []

    tokens = []
    for pair in pairs:
        chain_id = pair.get("chainId", "")
        if chain_id != config.TARGET_CHAIN:
            continue

        base_token = pair.get("baseToken", {})
        price_change = pair.get("priceChange", {})
        txns = pair.get("txns", {})
        liquidity = pair.get("liquidity", {})

        token = MemeToken(
            name=base_token.get("name", "Unknown"),
            symbol=base_token.get("symbol", "???"),
            address=base_token.get("address", ""),
            chain=chain_id,
            pair_address=pair.get("pairAddress", ""),
            dex=pair.get("dexId", "unknown"),
            price_usd=pair.get("priceUsd"),
            price_change_24h=price_change.get("h24"),
            volume_24h=pair.get("volume", {}).get("h24"),
            liquidity_usd=liquidity.get("usd"),
            market_cap=pair.get("marketCap"),
            created_at=pair.get("pairCreatedAt"),
            url=pair.get("url", f"https://dexscreener.com/{chain_id}/{pair.get('pairAddress', '')}"),
            matched_keyword=keyword,
        )
        tokens.append(token)

    # 按流动性排序，流动性越高越靠前
    tokens.sort(key=lambda t: t.liquidity_usd or 0, reverse=True)
    return tokens


def find_meme_tokens(topics: list[HotTopic], max_per_topic: int = 5) -> dict[str, list[MemeToken]]:
    """
    根据热点话题列表，批量搜索 BSC 链上相关 meme 代币

    返回: {topic_keyword: [MemeToken, ...]}
    """
    result = {}

    for topic in topics:
        all_tokens = []
        seen_addresses = set()

        for query in topic.search_queries():
            tokens = search_tokens_by_keyword(query)
            for t in tokens:
                if t.address not in seen_addresses:
                    seen_addresses.add(t.address)
                    all_tokens.append(t)

        # 过滤：只保留有一定流动性的代币（防止纯 rug）
        filtered = [
            t for t in all_tokens
            if (t.liquidity_usd or 0) >= 100  # 至少 $100 流动性
        ]

        if filtered:
            result[topic.keyword] = filtered[:max_per_topic]
            logger.info(
                f"话题 [{topic.keyword}] 找到 {len(filtered)} 个代币 "
                f"(展示前 {min(len(filtered), max_per_topic)} 个)"
            )

    return result
