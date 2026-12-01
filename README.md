# 熬鹰资本 策略拆解 · Aoying Strategy Deep Dive

Live: https://0xverybigorange.github.io/aoying-strategy/ (`?lang=en` for English)

Static bilingual (中文 / English) dashboard that reverse-engineers the Binance copy-trading lead trader 「熬鹰资本」 (lead id 5075281354358777856, X @thankUcrypto) from 107 closed positions, orders, fills, public klines and his X posts.

- `index.html`, `assets/` — the site (vanilla JS + TradingView Lightweight Charts, vendored)
- `data/` — chart-ready JSON (summary, equity, histograms, indicator stats, trades table, per-trade klines, X posts, `posts_trades.json` post×trade analysis, `px/<symbol>.json` 1h price + positions + posts for the timeline)
- `downloads/` — CSV exports

**Disclaimer:** the strategy content is statistical inference, not the trader's published method, and not investment advice. Data as of 2026-11-29 from Binance public/unofficial endpoints. Not affiliated with the trader or Binance.

By zgysgx · [@zgysgx](https://x.com/zgysgx)

## Data pipeline & nightly refresh

Everything is rebuilt by one command on the box:

```bash
/workspace/aoying/scripts/nightly.sh
```

It:
1. opens an SSH SOCKS tunnel (127.0.0.1:1088) to the Singapore VPS, because Binance endpoints are geo-blocked from the box. If a tunnel is already up it reuses it.
2. `collect.py` appends a daily copier snapshot (copy count, copy AUM, favourites, mock copiers, margin, copier PnL) to `site-data/raw/master/detail_history.json` (Binance's AUM chart endpoint actually returns PnL, so this is the only AUM history), then fetches the lead's detail, performance charts, position history, orders, transfers and fills, then **merges** them into `site-data/raw/master/*.json`. It never drops old records: positions are keyed by positionId, orders and transfers by their fields, and fills by multiset so identical same-second fills are kept. Daily ROI/PnL/AUM/MDD series are merged by date, so history older than Binance's 180-day window survives.
3. `klines.py` incrementally extends Binance USDⓈ-M klines (1d/4h/1h/15m/5m to now, plus 1m windows from 16h before to 8h after every new entry, exit or order).
4. `analyze.py`, `xanalyze.py` (posts × trades: post vs position state, 5m post event study with plain and momentum-matched baselines, 1m order event study, exit context, macro events, copier snapshot) and `report.py` recompute every statistic and the zh/en markdown reports.
5. `build_site.py` writes minified JSON, per-trade kline files (`data/k/<position_id>.json`) and CSVs into this repo.
6. It commits and pushes to `main` only if something changed (GitHub Pages redeploys), closes the tunnel and prints a summary of the new closed positions. The log is at `scripts/nightly.log`.

The X posts are **static**: they are not refreshed by the script, because they need the X API tool, which can't be called from the shell. To update them:
1. Pull new posts with the X tool (`search_posts_all`, query `from:thankUcrypto -is:retweet -is:reply` plus the trade-keyword reply query) into `/workspace/aoying/xraw/`, run `xraw/parse.py`, and copy `all_posts.json` to `site-data/x_posts_raw.json`.
2. Hand-label new strategy-relevant posts in `site-data/x_manual_labels.json` (`{post_id: {cls, dir, symbols}}`, cls = P position disclosure / C directional call / M macro / F follower impact). Unlabelled posts count as "other"; `scripts/xclassify.py` is only a weak regex fallback.
3. Run `nightly.sh` (or `xanalyze.py && report.py && build_site.py`).

The macro calendar (FOMC / CPI / NFP / PPI / NVDA & MU earnings) is hard-coded in `xanalyze.py` and needs new dates added by hand.
