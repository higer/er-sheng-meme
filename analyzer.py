"""
二圣 Meme 分析系统 - 热点分析模块
基于 jieba 分词 + TF 关键词提取，识别推文中的高频话题
"""
import re
from collections import Counter
from dataclasses import dataclass

import jieba
import jieba.analyse
from loguru import logger

import config
from scraper import Tweet


@dataclass
class HotTopic:
    """热点话题"""
    keyword: str
    score: float
    source_authors: list[str]
    sample_tweets: list[Tweet]
    related_hashtags: list[str]
    related_cashtags: list[str]

    def search_queries(self) -> list[str]:
        """生成用于搜索 meme 代币的关键词列表"""
        queries = [self.keyword]
        queries.extend(self.related_cashtags)
        queries.extend(self.related_hashtags[:3])
        return list(dict.fromkeys(queries))  # 去重保序


def _clean_text(text: str) -> str:
    """清洗推文文本"""
    # 去除 URL
    text = re.sub(r"https?://\S+", "", text)
    # 去除 @mentions
    text = re.sub(r"@\w+", "", text)
    # 去除多余空白
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _is_crypto_keyword(word: str) -> bool:
    """判断是否为加密货币相关高价值词"""
    return word.lower() in config.CRYPTO_BOOST_WORDS


def extract_topics(tweets: list[Tweet], top_n: int = 8) -> list[HotTopic]:
    """
    从推文列表中提取热点话题

    策略：
    1. jieba TF-IDF 提取中文关键词
    2. 正则提取英文关键词 / 代币名
    3. 合并 hashtag 和 cashtag 频率
    4. 综合排序
    """
    if not tweets:
        return []

    all_hashtags: Counter = Counter()
    all_cashtags: Counter = Counter()
    keyword_counter: Counter = Counter()
    keyword_tweets: dict[str, list[Tweet]] = {}
    keyword_authors: dict[str, set] = {}

    for tweet in tweets:
        cleaned = _clean_text(tweet.text)

        # --- jieba TF-IDF ---
        tags = jieba.analyse.extract_tags(cleaned, topK=10, withWeight=True)
        for word, weight in tags:
            if word.lower() in config.STOPWORDS or len(word) < 2:
                continue
            w_lower = word.lower()
            boost = 2.0 if _is_crypto_keyword(w_lower) else 1.0
            keyword_counter[w_lower] += weight * boost
            keyword_tweets.setdefault(w_lower, []).append(tweet)
            keyword_authors.setdefault(w_lower, set()).add(tweet.author)

        # --- 英文代币名 / 特殊词（2-10字母全大写或首字母大写） ---
        en_tokens = re.findall(r"\b([A-Z][A-Za-z]{1,9})\b", tweet.text)
        for tok in en_tokens:
            t_lower = tok.lower()
            if t_lower in config.STOPWORDS:
                continue
            boost = 3.0 if _is_crypto_keyword(t_lower) else 1.0
            keyword_counter[t_lower] += boost
            keyword_tweets.setdefault(t_lower, []).append(tweet)
            keyword_authors.setdefault(t_lower, set()).add(tweet.author)

        # --- hashtags / cashtags ---
        for h in tweet.hashtags:
            all_hashtags[h.lower()] += 1
        for c in tweet.cashtags:
            all_cashtags[c.upper()] += 1
            # cashtag 直接作为高价值关键词
            c_lower = c.lower()
            keyword_counter[c_lower] += 5.0
            keyword_tweets.setdefault(c_lower, []).append(tweet)
            keyword_authors.setdefault(c_lower, set()).add(tweet.author)

    # --- 如果两位都提到同一关键词，权重加成 ---
    for kw, authors in keyword_authors.items():
        if len(authors) > 1:
            keyword_counter[kw] *= 1.5

    # --- 输出 Top N ---
    topics = []
    for kw, score in keyword_counter.most_common(top_n):
        sample = keyword_tweets.get(kw, [])[:3]
        authors = list(keyword_authors.get(kw, set()))

        # 收集与该关键词共现的 hashtag / cashtag
        related_ht = []
        related_ct = []
        for t in keyword_tweets.get(kw, []):
            related_ht.extend(t.hashtags)
            related_ct.extend(t.cashtags)

        topics.append(HotTopic(
            keyword=kw,
            score=round(score, 2),
            source_authors=authors,
            sample_tweets=sample,
            related_hashtags=list(dict.fromkeys(h.lower() for h in related_ht))[:5],
            related_cashtags=list(dict.fromkeys(c.upper() for c in related_ct))[:5],
        ))

    logger.info(f"提取到 {len(topics)} 个热点话题")
    for t in topics[:5]:
        logger.debug(f"  [{t.score}] {t.keyword} (by {t.source_authors})")

    return topics
