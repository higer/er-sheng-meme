# 二圣 Meme 分析系统

实时监控 @cz_binance（CZ）和 @heyibinance（何一）的推文，自动提取热点话题，搜索 BSC 链上相关 Meme 代币，并推送到 Telegram。

## 系统架构

```
推文抓取 (Nitter/RSSHub)
       │
       ▼
  热点分析 (jieba NLP)
       │
       ▼
Meme 代币追踪 (DexScreener API)
       │
       ▼
  Telegram 推送 (Bot API)
       │
       ▼
  APScheduler 定时循环
```

## 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <repo_url>
cd er-sheng-meme

# 创建配置文件
cp .env.example .env
```

### 2. 配置 .env

编辑 `.env` 文件，填入你的 Telegram 信息：

```env
TELEGRAM_BOT_TOKEN=123456:ABC-DEF...     # 从 @BotFather 获取
TELEGRAM_CHAT_ID=-1001234567890           # 频道/群组 ID
FETCH_INTERVAL_MINUTES=30                  # 抓取间隔（分钟）
```

#### 如何获取 Telegram Bot Token

1. 在 Telegram 中搜索 `@BotFather`
2. 发送 `/newbot`，按提示创建 Bot
3. 复制返回的 Token

#### 如何获取 Chat ID

- **频道**：将 Bot 添加为频道管理员，Chat ID 格式为 `-100xxxxxxxxxx`
- **群组**：将 Bot 加入群组，发一条消息后访问 `https://api.telegram.org/bot<TOKEN>/getUpdates` 查看 `chat.id`

### 3. 运行

#### 方式 A：Docker（推荐）

```bash
docker-compose up -d
```

查看日志：
```bash
docker-compose logs -f
```

#### 方式 B：直接运行

```bash
pip install -r requirements.txt
python main.py
```

单次执行（不启动定时任务）：
```bash
python main.py --once
```

自定义间隔（分钟）：
```bash
python main.py --interval 15
```

## 项目结构

```
├── main.py            # 主入口 + 调度器
├── config.py          # 全局配置
├── scraper.py         # 推文抓取（Nitter / RSSHub）
├── analyzer.py        # 热点话题提取（jieba TF-IDF）
├── meme_tracker.py    # BSC Meme 代币搜索（DexScreener）
├── telegram_bot.py    # Telegram 格式化推送
├── requirements.txt   # Python 依赖
├── Dockerfile         # Docker 镜像
├── docker-compose.yml # Docker Compose 编排
├── .env.example       # 环境变量模板
└── data/              # 运行时数据（自动创建）
    ├── seen_tweets.json   # 已处理推文 ID
    └── system.log         # 系统日志
```

## 推送示例

```
🔥 二圣 Meme 热点速报
━━━━━━━━━━━━━━━━━━
📢 CZ (赵长鹏) (@cz_binance): 3 条新推文
📢 何一 (@heyibinance): 2 条新推文

📊 识别到 5 个热点话题
🏷️ education | bnb | defi | web3 | meme

──────────────────
#1 EDUCATION  (热度: 12.5)
👤 提及者: CZ (赵长鹏)

🪙 BSC 相关 Meme 代币:
  EDUCZ (Education CZ)
  💵 价格: $0.00001234
  📈 24h: +150.2%
  📊 24h量: $45.2K
  💧 流动性: $12.5K
```

## 注意事项

- Nitter 实例可能不稳定，系统会自动尝试多个实例并降级到 RSSHub
- DexScreener API 免费使用，无需 API Key
- 系统自动过滤流动性低于 $100 的代币，减少 rug pull 干扰
- 推文去重机制确保同一推文不会重复推送
- 日志文件自动轮转，保留 7 天

## 自定义扩展

### 添加更多监控账号

编辑 `config.py`：

```python
TARGET_ACCOUNTS = ["cz_binance", "heyibinance", "your_account"]
ACCOUNT_LABELS = {
    "cz_binance": "CZ (赵长鹏)",
    "heyibinance": "何一",
    "your_account": "自定义标签",
}
```

### 切换到其他链

修改 `config.py` 中的 `TARGET_CHAIN`：

```python
TARGET_CHAIN = "solana"  # 或 "ethereum"
```

### 调整关键词权重

在 `config.py` 的 `CRYPTO_BOOST_WORDS` 中添加你关注的高权重词。
