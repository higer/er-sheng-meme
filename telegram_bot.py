"""
二圣 Meme 分析系统 - Telegram 推送模块
格式化消息并通过 Telegram Bot API 推送
"""
import httpx
from loguru import logger

import config
from analyzer import HotTopic
from meme_tracker import MemeToken
from scraper import Tweet


def _send_message(text: str, parse_mode: str = "HTML") -> bool:
    """发送 Telegram 消息"""
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        logger.error("Telegram Bot Token 或 Chat ID 未配置")
        return False

    url = f"{config.TELEGRAM_API_URL}/sendMessage"
    payload = {
        "chat_id": config.TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, json=payload)
            data = resp.json()
            if data.get("ok"):
                logger.info("Telegram 消息发送成功")
                return True
            else:
                logger.error(f"Telegram API 错误: {data.get('description')}")
                return False
    except Exception as e:
        logger.error(f"Telegram 发送失败: {e}")
        return False


def _escape_html(text: str) -> str:
    """转义 HTML 特殊字符"""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def format_report(
    topics: list[HotTopic],
    meme_tokens: dict[str, list[MemeToken]],
    all_tweets: dict[str, list[Tweet]],
) -> list[str]:
    """
    格式化推送报告，返回消息列表（Telegram 单条消息限 4096 字符，需分段）
    """
    messages = []

    # --- 头部总览 ---
    header = (
        "🔥 <b>二圣 Meme 热点速报</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
    )

    # 推文统计
    total_tweets = sum(len(ts) for ts in all_tweets.values())
    for username, tweets in all_tweets.items():
        label = config.ACCOUNT_LABELS.get(username, username)
        header += f"📢 <b>{label}</b> (@{username}): {len(tweets)} 条新推文\n"

    header += f"\n📊 <b>识别到 {len(topics)} 个热点话题</b>\n"

    if not topics:
        header += "\n暂无新的热点话题。"
        messages.append(header)
        return messages

    # 热点关键词概览
    top_keywords = " | ".join(
        f"<code>{t.keyword}</code>" for t in topics[:6]
    )
    header += f"🏷️ {top_keywords}\n"
    messages.append(header)

    # --- 每个热点话题详情 ---
    for i, topic in enumerate(topics[:5], 1):
        msg = f"\n{'─' * 20}\n"
        msg += f"<b>#{i} {_escape_html(topic.keyword.upper())}</b>"
        msg += f"  (热度: {topic.score})\n"

        # 来源标注
        authors = [config.ACCOUNT_LABELS.get(a, a) for a in topic.source_authors]
        msg += f"👤 提及者: {', '.join(authors)}\n"

        # 相关标签
        if topic.related_hashtags:
            msg += f"🏷️ #{' #'.join(topic.related_hashtags[:3])}\n"
        if topic.related_cashtags:
            msg += f"💰 {'  '.join('$' + c for c in topic.related_cashtags[:3])}\n"

        # 原文摘要
        if topic.sample_tweets:
            msg += "\n📝 <b>原文摘要:</b>\n"
            for t in topic.sample_tweets[:2]:
                label = config.ACCOUNT_LABELS.get(t.author, t.author)
                snippet = _escape_html(t.text[:150])
                if len(t.text) > 150:
                    snippet += "..."
                msg += f"  • <i>{label}:</i> {snippet}\n"
                if t.url:
                    msg += f"    🔗 <a href=\"{t.url}\">查看原文</a>\n"

        # 相关 Meme 代币
        tokens = meme_tokens.get(topic.keyword, [])
        if tokens:
            msg += f"\n🪙 <b>BSC 相关 Meme 代币:</b>\n"
            for t in tokens[:3]:
                change_emoji = "📈" if (t.price_change_24h or 0) >= 0 else "📉"
                msg += (
                    f"\n  <b>{_escape_html(t.symbol)}</b> ({_escape_html(t.name)})\n"
                    f"  💵 价格: {t.display_price}\n"
                    f"  {change_emoji} 24h: {t.display_change}\n"
                    f"  📊 24h量: {t.display_volume}\n"
                    f"  💧 流动性: {t.display_liquidity}\n"
                    f"  🏦 DEX: {t.dex}\n"
                    f"  📋 <code>{t.address}</code>\n"
                    f"  🔗 <a href=\"{t.url}\">DexScreener</a>\n"
                )
        else:
            msg += "\n🪙 暂未发现 BSC 链上相关 Meme 代币\n"

        messages.append(msg)

    # --- 免责声明 ---
    disclaimer = (
        "\n━━━━━━━━━━━━━━━━━━\n"
        "⚠️ <i>以上数据仅供参考，不构成投资建议。"
        "Meme 代币风险极高，请 DYOR。</i>\n"
        f"🤖 二圣 Meme 分析系统 | 每 {config.FETCH_INTERVAL_MINUTES} 分钟更新"
    )
    messages.append(disclaimer)

    return messages


def push_report(
    topics: list[HotTopic],
    meme_tokens: dict[str, list[MemeToken]],
    all_tweets: dict[str, list[Tweet]],
) -> bool:
    """
    生成并推送完整报告到 Telegram
    """
    messages = format_report(topics, meme_tokens, all_tweets)

    success = True
    for msg in messages:
        # Telegram 限制 4096 字符
        if len(msg) > 4096:
            # 分段发送
            chunks = [msg[i:i+4000] for i in range(0, len(msg), 4000)]
            for chunk in chunks:
                if not _send_message(chunk):
                    success = False
        else:
            if not _send_message(msg):
                success = False

    return success


def push_error_alert(error_msg: str) -> bool:
    """推送错误告警"""
    text = (
        "⚠️ <b>二圣 Meme 系统告警</b>\n\n"
        f"错误: {_escape_html(error_msg)}\n\n"
        "请检查系统日志。"
    )
    return _send_message(text)
