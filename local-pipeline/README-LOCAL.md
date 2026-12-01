# aoying-strategy 本地管线（local-pipeline）

把上游开源项目 [aoying-strategy](https://github.com/0xverybigorange/aoying-strategy) 的采集管线
**本地化**到本机（`/mnt/apex20260930/apps/aoying-strategy/local-pipeline/`），并在真实网络与真实端点上冒烟验证。

* 上游原文件 `pipeline/` **只读参考，未被修改**（路径重写只发生在本地副本）。
* 生产发布目录 `/var/www/aoying`、8766 服务、systemd/cron **一律未触碰**。
* 本管线**不 commit、不 push**（上游 `nightly.sh` 的 git 段已摘除）。

---

## 1. 目录结构

```
local-pipeline/
├── run_local.sh              # 主 runner：collect → klines → xanalyze → analyze → extras → report → build_site
├── README-LOCAL.md           # 本文件
├── scripts/                  # 管线脚本（上游 pipeline/*.py 的本地化副本）
│   ├── bapi.py               # 币安带单 API 客户端（代理已可配置）
│   ├── collect.py            # 采集 + 增量合并（主键契约见 §5）
│   ├── klines.py             # 增量 K 线（代理可配置 + 并发闸 3）
│   ├── analyze.py            # 统计/指标分析 → site-data/*.json
│   ├── extras.py             # 风险/费率/宏观等扩展分析 → extras.json
│   ├── report.py             # 中英文分析稿 → analysis_zh.md / analysis_en.md
│   ├── build_site.py         # 组装静态站 → site-build/
│   ├── xanalyze.py           # X 帖 × 交易链路（**缺人工标注时跳过**）
│   ├── xclassify.py xmerge.py og.py stamp.py monitor.py shoot.py sync_pipeline.py
│   ├── nightly.sh            # 上游 nightly 的本地版（无 git push、无线上巡检）
│   └── macro_calendar.json
├── tools/
│   ├── relocate_paths.py    # 路径重写器（正则替换，非 sed），幂等
│   ├── seed_from_repo.py     # 从仓库既有产物反推 collect 的 bootstrap 种子
│   └── verify_seeds.py       # 种子自检（行数 / positionId 集合 / 合并主键契约）
├── site-data/                # 数据层（= 上游 /workspace/aoying/site-data）
│   ├── raw/                  # 端点原始快照 + raw/master/（合并后的权威副本）
│   ├── klines/{iv}/{SYM}.csv # K 线
│   └── *.json *.csv          # analyze/extras/report 的产物
├── site-build/               # 静态站产物（= 上游 /workspace/aoying/site-repo）
│   ├── index.html assets/    # 前端（index.html/assets 来自仓库原件，其余为构建产物）
│   ├── data/                 # data/*.json + data/k/*.json（逐笔 K 线）+ data/px/*.json
│   └── downloads/            # positions/orders/fills/transfers.csv + 分析稿
├── evidence/                 # 冒烟证据（日志、退出码、截图、种子报告）
├── xraw/ screens/            # X 帖原始档 / 截图（上游对应目录）
└── _orders_trades_raw.json   # 上游可选的逐笔补充档（本机没有，故该分支为空）
```

## 2. 依赖

* Python：`<repo>/.venv/bin/python`（3.14.4，requests 2.34.2 / numpy 2.5.5 / pandas 3.1.2）
  —— **必须用这个 venv**，系统 `python3` 没有 pandas。
* Chrome（仅浏览器渲染验证用）：`/opt/google/chrome/chrome`
* 出网：必须走代理 `http://192.168.0.19:2268`（本机直连 binance **超时不通**，已实测 rc=28）。

## 3. 怎么跑

### 3.1 完整链路

```bash
cd /mnt/apex20260930/apps/aoying-strategy/local-pipeline
./run_local.sh
```

任何一步失败 ⇒ 脚本**非 0 退出**并打印失败阶段名（没有 `|| true` 吞错）。
每一步都会打印 `── [阶段名] start/exit/elapsed`。

### 3.2 快速冒烟（推荐先跑这个）

```bash
# 只拉 2 个标的的 K 线，验证全链路
AOYING_KLINE_MAX=2 AOYING_KLINE_SYMBOLS=BTCUSDT,ETHUSDT ./run_local.sh

# 跳过 X 帖链路
SKIP_XAN=1 ./run_local.sh

# 先用仓库产物反推种子再采集（首次初始化用）
RUN_SEED=1 ./run_local.sh
```

### 3.3 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `AOYING_PROXY` | `http://192.168.0.19:2268` | 全部出网代理。设空字符串则改用系统环境变量代理 |
| `AOYING_KLINE_SYMBOLS` | 空（全部） | 逗号分隔的标的白名单 |
| `AOYING_KLINE_MAX` | `0`（不限制） | 标的数量上限 |
| `AOYING_KLINE_WORKERS` | `3` | K 线并发，**硬上限 3**（共享出口 IP 会被源站瞬时限流） |
| `SKIP_XAN` | `0` | `1` = 跳过 X 帖链路 |
| `RUN_SEED` | `0` | `1` = 采集前先跑 `tools/seed_from_repo.py` |
| `PY` | `<repo>/.venv/bin/python` | 解释器 |

### 3.4 代理怎么改

`scripts/bapi.py` 与 `scripts/klines.py` 都读同一个环境变量，**不用改代码**：

```bash
AOYING_PROXY=http://192.168.0.19:2269 ./run_local.sh   # 换固定出口
AOYING_PROXY= ./run_local.sh                            # 置空 = 走系统 http_proxy/https_proxy
```

上游用的是 `socks5h://127.0.0.1:1088`（一条 SSH SOCKS 隧道），本机没有这条隧道，
已整体替换为内网 resin 的 HTTP 入口；`scripts/nightly.sh` 里建隧道的 `ssh -D` 段也已摘除。

### 3.5 浏览器渲染验证

```bash
cd /mnt/apex20260930/apps/aoying-strategy/local-pipeline/site-build
python3 -m http.server 8899 --bind 127.0.0.1 &
/opt/google/chrome/chrome --headless=new --no-sandbox --disable-gpu --no-first-run \
  --virtual-time-budget=10000 --screenshot=../evidence/site.png --window-size=1440,3200 \
  http://127.0.0.1:8899/
```

注意：**端口必须先确认空闲**（本机 8899 已被别的服务占用，会静默返回别人的页面）。
用下面这条挑一个真空闲端口，并在开跑后核对 `Server: SimpleHTTP` 响应头与文件大小：

```bash
PORT=$(python3 -c "import socket;s=socket.socket();s.bind(('127.0.0.1',0));print(s.getsockname()[1]);s.close()")
python3 -m http.server $PORT --bind 127.0.0.1 --directory site-build &
curl -s -D- -o /dev/null http://127.0.0.1:$PORT/ | head -3   # 期望 Server: SimpleHTTP/0.6
```

（`--no-first-run` 必加，否则 Chrome 首启模态窗会挡住 DevTools server。）
校验渲染结果用 `tools/check_render.py`（读 `--dump-dom` 的 DOM，检查无 JSON 加载报错 + KPI 有值）。

## 4. 种子反推（为什么需要）

`collect.py:52-64` 的 `bootstrap()` 首次运行时从 `site-data/raw/*.json` 装种子。
**没有种子，历史逐笔成交永久缺失**：线上端点每次只返回最新 6000 笔，
仓库里的 `downloads/fills.csv` 只有 6994 行，而端点报告的总量是 **61596** 笔。

`tools/seed_from_repo.py` 用仓库既有产物反推种子（只读上游，不改上游）：

| 目标 | 来源 | 行数 | 说明 |
|---|---|---|---|
| `raw/position-history.json` | `downloads/positions.csv` | 108 | 与 `data/summary.json` 的 `stats.overall.n=108` 一致；positionId 集合与 `data/trades_table.json` 完全相同 |
| `raw/order-history.json` | `downloads/orders.csv` | 278 | 丢弃 analyze 阶段派生的 `position_id`（非端点字段） |
| `raw/trade-history.json` | `downloads/fills.csv` | 6994 | 仅覆盖 2026-11-21 → 11-30 |
| `raw/transfer-history.json` | `downloads/transfers.csv` | 16 | |
| `raw/performance_charts.json` | `data/equity_curve.json` + `data/summary.json` | 182 点 × 4 序列 | `chart_ALL_*`/`chart_180D_*` ← `binance_daily`，`chart_90D_*` ← `binance_daily`；`perf_*`/`coin_*` ← summary |
| `site-data/x_posts.json` / `x_posts_all.json` | `data/x_posts.json` | 1007 | 补 `created_utc`/`ts`/`is_reply`/`labeled` |
| `site-data/posts_trades.json` | `data/posts_trades.json` | — | xanalyze 的既有产物，**原样复制，不重算** |

CSV 是 `analyze.py` 的**输出扁平表**，不是端点原载荷，所以每个字段都做了改名映射（见
`tools/seed_from_repo.py` 的映射表 + `evidence/seed_backfill_report.json` 的 `gaps`）。

## 5. 合并主键契约（改代码前必读）

`collect.py:21-24` 的主键必须保持一致，否则增量合并会重复或丢数据：

| 端点 | 主键 |
|---|---|
| position-history | `str(r['positionId'])` |
| order-history | `symbol\|orderTime\|side\|positionSide\|executedQty\|type`（**multiset**，同毫秒拆单合法） |
| transfer-history | `time\|amount\|transType` |
| trade-history (fills) | `time\|symbol\|side\|price\|qty\|positionSide\|fee\|realizedProfit`（**multiset**，同秒同值成交合法） |

## 6. 已知缺口（不可再生 / 未重建）

1. **X 帖人工标注缺失（不可再生）**：`site-data/x_manual_labels.json`（作者 ~348 条手工标注）不在仓库里。
   `xanalyze.py` 已加保护：缺该文件时打印 `SKIP xanalyze: ...` 并以 **exit 3** 退出，**不写任何产物**
   （避免用 `cls='O'` 把 `x_posts_all.json` 覆盖成无标注版）。**绝不伪造人工标注。**
2. **历史逐笔成交不完整**：种子只有 6994 笔（2026-11-21 起），端点报告总量 61596 笔；
   2026-11-21 之前的逐笔成交在仓库里不存在，**无法重建**。
3. **`chart_7D_*` / `chart_30D_*` / `chart_365D_*` 种子缺逐日序列**：仓库只归档了 90D/180D 两组；
   真实采集一次即由端点补齐（`chart_ALL_ROI` 182 点）。
4. **端点专有字段未反推**：position/order/trade/transfer 的端点载荷里存在 CSV 中没有的字段
   （如 `positionStatus`、`id`、`commissionAsset`），本地管线不重建它们；
   `analyze.py` 只读取已映射的字段，不影响统计口径。
5. **`x_posts` 的派生字段**：`created_utc`/`ts` 由 `created_sgt` 推导（**分钟精度**，秒置 00）；
   `labeled` 由 `cls in (P,C,M,F)` **推断**（原字段不在仓库里）。
6. **`posts_trades.json` 未重算**：沿用仓库既有产物（xanalyze 不可运行的必然结果）。
7. **`og.py` 需要 playwright**：本机未安装，`og.png` 不会刷新（`nightly.sh` 里是 WARN，不影响其它步骤）。
8. **`monitor.py` 指向线上 GitHub Pages**：本地副本已改为跳过（生产巡检不在本地管线范围）。
9. **上游 `xanalyze` 的 `px/*.json` 时间线**：因缺人工标注不会重算，沿用仓库 `data/px/` 的既有版本
   （`build_site.py` 会按当前 `posts_trades.json` 重新写 `site-build/data/px/`）。
10. **`nightly.sh` 未端到端执行**：仅做了 `bash -n` 语法检查与逐段审阅（它与 `run_local.sh` 共用同一批
    管线脚本，各步已单独验证）；其 git push / 线上巡检段已摘除。

## 7. 裸 `NaN` 缺陷（已修）

* **症状**：浏览器控制台报 `Failed to execute 'json' on 'Response': Unexpected token 'N'`，
  页面只剩标题与空壳（DOM 4 KB，可见文本 220 字）。
* **根因**：Python `json.dump` 默认 `allow_nan=True`，会写出裸 `NaN` —— **这不是合法 JSON**，
  `JSON.parse` 直接抛错。`analyze.py` 的 `summary['mae_losers_vs_exit']` 取 `mae_pct`，
  K 线未覆盖的标的该值为 `NaN`（上游 nightly 永远有全量 K 线，故从未触发；小范围冒烟会触发）。
* **定位**：`grep -oE '\b(NaN|Infinity)\b' site-data/*.json` ⇒ 只有 `summary.json` 命中 24 处；
  仓库原产物 0 处（上游无此问题）。
* **修法**：新增 `scripts/localjson.py`（`sanitize()` 把 `NaN/±Infinity → None`，
  `dump()` 强制 `allow_nan=False`），并把 `analyze.py` / `extras.py` / `report.py` / `build_site.py`
  的 JSON 写出全部改用它。
* **修后验证**：152 个产物 JSON 用严格 `parse_constant` 钩子解析 → 非法 0；`tools/check_render.py` 全 PASS；
  渲染 DOM 4 KB → 361 KB，可见文本 220 → 85,046 字。

## 7. 与上游的差异清单（只改本地副本）

| 文件 | 改动 |
|---|---|
| `scripts/*.py`（15 个） | `/workspace/aoying/*` → 本机绝对路径（`tools/relocate_paths.py` 正则重写，幂等，残留归零） |
| `scripts/bapi.py` | 代理改环境变量优先（默认 resin HTTP）；`call_retry` 对 429/403 加大退避 |
| `scripts/klines.py` | 代理改环境变量优先；并发 4→3；新增标的白名单/数量上限 |
| `scripts/xanalyze.py` | 缺 `x_manual_labels.json` 时明确跳过（exit 3，不产出） |
| `scripts/localjson.py` | **新增**：NaN 安全 JSON 写出（`sanitize`/`dump`，见 §7） |
| `scripts/analyze.py` `extras.py` `report.py` `build_site.py` | JSON 写出改用 `localjson.dump`（消除裸 NaN） |
| `scripts/nightly.sh` | SSH SOCKS 隧道 → 本地 HTTP 代理；**摘除 git commit/push**；**摘除线上巡检**；解释器改 venv |
| `run_local.sh` | 新增：分阶段计时、失败即非 0 退出、`SKIP_XAN` / `RUN_SEED` 开关 |
| `tools/*` | 新增：路径重写器、种子反推器、种子自检、渲染检查、与仓库的交叉校验 |
