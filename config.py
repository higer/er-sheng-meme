"""
二圣 Meme 分析系统 - 配置模块
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# --- 基础路径 ---
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# --- 监控目标 ---
TARGET_ACCOUNTS = ["cz_binance", "heyibinance"]
ACCOUNT_LABELS = {
    "cz_binance": "CZ (赵长鹏)",
    "heyibinance": "何一",
}

# --- Nitter / 抓取配置 ---
NITTER_INSTANCES = [
    os.getenv("NITTER_INSTANCE", "https://nitter.privacydev.net"),
    "https://nitter.poast.org",
    "https://nitter.woodland.cafe",
]
# RSS 备用源
RSSHUB_INSTANCES = [
    "https://rsshub.app",
    "https://rsshub.rssforever.com",
]

# --- DexScreener ---
DEXSCREENER_BASE_URL = os.getenv(
    "DEXSCREENER_BASE_URL", "https://api.dexscreener.com"
)
TARGET_CHAIN = "bsc"

# --- Telegram ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"

# --- 调度 ---
FETCH_INTERVAL_MINUTES = int(os.getenv("FETCH_INTERVAL_MINUTES", "30"))

# --- 日志 ---
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# --- 热点分析 ---
# 排除的通用词（中英文）
STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "need", "dare", "to", "of",
    "in", "for", "on", "with", "at", "by", "from", "as", "into", "about",
    "like", "through", "after", "over", "between", "out", "against", "during",
    "without", "before", "under", "around", "among", "it", "its", "this",
    "that", "these", "those", "i", "me", "my", "we", "our", "you", "your",
    "he", "him", "his", "she", "her", "they", "them", "their", "what",
    "which", "who", "whom", "where", "when", "why", "how", "not", "no",
    "nor", "but", "and", "or", "so", "if", "then", "than", "too", "very",
    "just", "don", "now", "all", "each", "every", "both", "few", "more",
    "most", "other", "some", "such", "only", "own", "same", "also", "new",
    "one", "two", "up", "get", "got", "much", "many",
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一",
    "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
    "没有", "看", "好", "自己", "这", "他", "她", "吗", "个", "们", "中",
    "来", "大", "为", "以", "么", "那", "能", "下", "子", "些", "过",
    "多", "吧", "嗯", "啊",
}

# 加密货币领域专用高权重词
CRYPTO_BOOST_WORDS = {
    "bitcoin", "btc", "ethereum", "eth", "bnb", "binance", "solana", "sol",
    "defi", "nft", "memecoin", "meme", "token", "airdrop", "staking",
    "listing", "bull", "bear", "pump", "moon", "hodl", "web3", "dao",
    "doge", "shib", "pepe", "floki", "bonk", "launch", "burn", "whale",
    "比特币", "以太坊", "币安", "空投", "上线", "牛市", "熊市", "暴涨",
    "拉盘", "土狗", "铭文", "质押", "链上",
}
