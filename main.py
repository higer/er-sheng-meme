"""
二圣 Meme 分析系统 - 主入口
"""
import sys
import signal
import argparse
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler
from loguru import logger

import config
from scraper import fetch_all_targets
from analyzer import extract_topics
from meme_tracker import find_meme_tokens
from telegram_bot import push_report, push_error_alert


# ---------------------------------------------------------------------------
# 日志配置
# ---------------------------------------------------------------------------
logger.remove()
logger.add(
    sys.stderr,
    level=config.LOG_LEVEL,
    format="<green>{time:HH:mm:ss}</green> | <level>{level:<7}</level> | {message}",
)
logger.add(
    config.DATA_DIR / "system.log",
    rotation="5 MB",
    retention="7 days",
    level="DEBUG",
)


# ---------------------------------------------------------------------------
# 核心流程
# ---------------------------------------------------------------------------
def run_pipeline():
    """
    单次执行完整分析流程：
    1. 抓取推文
    2. 提取热点
    3. 搜索 Meme 代币
    4. 推送到 Telegram
    """
    logger.info("=" * 50)
    logger.info(f"开始分析 | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    try:
        # 1. 抓取推文
        logger.info("Step 1/4: 抓取推文...")
        all_tweets = fetch_all_targets()
        total = sum(len(ts) for ts in all_tweets.values())
        if total == 0:
            logger.warning("未获取到新推文，跳过本轮分析")
            return

        # 2. 热点分析
        logger.info("Step 2/4: 分析热点话题...")
        combined_tweets = []
        for tweets in all_tweets.values():
            combined_tweets.extend(tweets)
        topics = extract_topics(combined_tweets, top_n=8)

        if not topics:
            logger.info("未识别到有价值的热点话题")
            return

        # 3. 搜索 Meme 代币
        logger.info("Step 3/4: 搜索 BSC Meme 代币...")
        meme_tokens = find_meme_tokens(topics, max_per_topic=5)

        # 4. 推送
        logger.info("Step 4/4: 推送到 Telegram...")
        success = push_report(topics, meme_tokens, all_tweets)
        if success:
            logger.success("本轮分析推送完成")
        else:
            logger.error("Telegram 推送部分失败")

    except Exception as e:
        logger.exception(f"分析流程异常: {e}")
        try:
            push_error_alert(str(e))
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="二圣 Meme 分析系统")
    parser.add_argument(
        "--once", action="store_true",
        help="单次执行后退出（不启动定时调度）",
    )
    parser.add_argument(
        "--interval", type=int, default=config.FETCH_INTERVAL_MINUTES,
        help=f"调度间隔（分钟），默认 {config.FETCH_INTERVAL_MINUTES}",
    )
    args = parser.parse_args()

    logger.info("🚀 二圣 Meme 分析系统启动")
    logger.info(f"   监控账号: {', '.join('@' + a for a in config.TARGET_ACCOUNTS)}")
    logger.info(f"   目标链: {config.TARGET_CHAIN.upper()}")
    logger.info(f"   调度间隔: {args.interval} 分钟")

    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        logger.warning("Telegram 未配置，消息将不会推送（仅日志输出）")

    if args.once:
        run_pipeline()
        return

    # 定时调度
    scheduler = BlockingScheduler()
    scheduler.add_job(
        run_pipeline,
        "interval",
        minutes=args.interval,
        id="meme_analysis",
        next_run_time=datetime.now(),  # 立即执行一次
    )

    def graceful_shutdown(signum, frame):
        logger.info("收到停止信号，正在关闭...")
        scheduler.shutdown(wait=False)

    signal.signal(signal.SIGINT, graceful_shutdown)
    signal.signal(signal.SIGTERM, graceful_shutdown)

    logger.info("定时调度已启动，按 Ctrl+C 停止")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("系统已停止")


if __name__ == "__main__":
    main()
