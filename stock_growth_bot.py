#!/usr/bin/env python3
"""
Weekly Stock Growth Screener -> Telegram

Screens a defined universe of US, European, and Asian large/mid-cap stocks
for consistent revenue & earnings growth trends, ranks them, and sends the
top candidates per region to a Telegram chat.

This is a QUANTITATIVE SCREENING TOOL based on historical financial data.
It is NOT financial advice. Past growth does not guarantee future returns.
Always do your own research before buying anything.

Setup: see README.md in this folder.
"""

import os
import sys
import time
import logging
from datetime import datetime

import requests
import yfinance as yf

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("growth_bot")

# ---------------------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------------------

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

TOP_N_PER_REGION = 5          # how many stocks to report per region
MIN_YEARS_OF_DATA = 3         # minimum annual periods required to score a stock
REQUEST_DELAY_SECONDS = 1.0   # be polite to Yahoo Finance, avoid throttling

# Universe of tickers to screen, grouped by region.
# Yahoo Finance ticker suffixes: .DE=Germany, .PA=Paris, .AS=Amsterdam,
# .SW=Switzerland, .MI=Milan, .L=London, .T=Tokyo, .HK=Hong Kong, .KS=Korea,
# .TW=Taiwan. Edit these lists freely to add/remove companies you care about.

UNIVERSE = {
    "US": [
        "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AVGO",
        "JPM", "V", "MA", "UNH", "XOM", "JNJ", "PG", "HD", "COST", "ABBV",
        "MRK", "PEP", "KO", "WMT", "CRM", "ADBE", "NFLX", "AMD", "LIN",
        "TMO", "ACN", "CSCO", "ABT", "ORCL", "TXN", "NKE", "IBM", "CAT",
        "HON", "LOW", "INTU", "AMGN", "SBUX", "GS", "BLK", "ISRG", "NOW",
        "UBER", "BKNG",
    ],
    "Europe": [
        "ASML.AS", "SAP.DE", "NESN.SW", "ROG.SW", "NOVN.SW", "MC.PA",
        "TTE.PA", "SIE.DE", "AIR.PA", "OR.PA", "ALV.DE", "BAS.DE",
        "BAYN.DE", "BMW.DE", "DTE.DE", "ENEL.MI", "ENI.MI", "INGA.AS",
        "ISP.MI", "RMS.PA", "SAN.PA", "SU.PA", "UNA.AS", "VOW3.DE",
        "AZN.L", "HSBA.L", "ULVR.L", "RIO.L", "SHEL.L", "GSK.L", "REL.L",
    ],
    "Asia": [
        "7203.T", "6758.T", "9984.T", "9432.T", "8306.T", "6501.T",
        "9433.T", "4063.T", "6367.T", "0700.HK", "9988.HK", "0941.HK",
        "1299.HK", "0388.HK", "005930.KS", "000660.KS", "2330.TW",
    ],
}

# ---------------------------------------------------------------------------
# SCREENING LOGIC
# ---------------------------------------------------------------------------

def get_growth_profile(ticker_symbol):
    """
    Pull annual revenue & net income history for a ticker and compute a
    growth trend score. Returns None if there isn't enough data.
    """
    try:
        tk = yf.Ticker(ticker_symbol)
        fin = tk.financials  # annual income statement, columns = years, most recent first

        if fin is None or fin.empty or "Total Revenue" not in fin.index:
            return None

        revenue = fin.loc["Total Revenue"].dropna()
        if len(revenue) < MIN_YEARS_OF_DATA:
            return None

        # Most recent first -> reverse to chronological order
        revenue = revenue.iloc[::-1]
        years = len(revenue) - 1
        if years < 1 or revenue.iloc[0] <= 0:
            return None

        revenue_cagr = (revenue.iloc[-1] / revenue.iloc[0]) ** (1 / years) - 1

        # Year-over-year growth for each period, to check consistency
        yoy_growth = revenue.pct_change().dropna()
        consistent_growth = bool((yoy_growth > 0).all())
        latest_yoy = float(yoy_growth.iloc[-1]) if len(yoy_growth) else None

        # Net income trend (best-effort; some companies lack clean data)
        net_income_cagr = None
        if "Net Income" in fin.index:
            ni = fin.loc["Net Income"].dropna().iloc[::-1]
            if len(ni) >= MIN_YEARS_OF_DATA and ni.iloc[0] > 0:
                ni_years = len(ni) - 1
                net_income_cagr = (ni.iloc[-1] / ni.iloc[0]) ** (1 / ni_years) - 1

        info = tk.info or {}
        name = info.get("shortName") or ticker_symbol

        return {
            "ticker": ticker_symbol,
            "name": name,
            "revenue_cagr": revenue_cagr,
            "latest_yoy_revenue_growth": latest_yoy,
            "consistent_growth": consistent_growth,
            "net_income_cagr": net_income_cagr,
        }

    except Exception as e:
        log.warning(f"Skipping {ticker_symbol}: {e}")
        return None


def screen_region(tickers):
    results = []
    for t in tickers:
        profile = get_growth_profile(t)
        if profile:
            results.append(profile)
        time.sleep(REQUEST_DELAY_SECONDS)

    # Require consistent (no-decline) revenue growth, then rank by CAGR
    filtered = [r for r in results if r["consistent_growth"] and r["revenue_cagr"] > 0]
    filtered.sort(key=lambda r: r["revenue_cagr"], reverse=True)
    return filtered[:TOP_N_PER_REGION]


# ---------------------------------------------------------------------------
# TELEGRAM DELIVERY
# ---------------------------------------------------------------------------

def send_telegram_message(text):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        log.error("TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set. See README.md.")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    resp = requests.post(url, data=payload, timeout=15)
    if resp.status_code != 200:
        log.error(f"Telegram send failed: {resp.status_code} {resp.text}")
        return False
    return True


def format_report(region_results):
    date_str = datetime.now().strftime("%Y-%m-%d")
    lines = [f"<b>📈 Weekly Growth Screen — {date_str}</b>", ""]

    for region, stocks in region_results.items():
        lines.append(f"<b>{region}</b>")
        if not stocks:
            lines.append("  No candidates met the growth criteria this week.")
        for i, s in enumerate(stocks, 1):
            yoy = f"{s['latest_yoy_revenue_growth']*100:.1f}%" if s["latest_yoy_revenue_growth"] is not None else "n/a"
            cagr = f"{s['revenue_cagr']*100:.1f}%"
            ni = f"{s['net_income_cagr']*100:.1f}%" if s["net_income_cagr"] is not None else "n/a"
            lines.append(
                f"  {i}. <b>{s['ticker']}</b> ({s['name']}) — "
                f"Revenue CAGR: {cagr}, Latest YoY: {yoy}, Net Income CAGR: {ni}"
            )
        lines.append("")

    lines.append(
        "⚠️ Automated quantitative screen based on historical revenue/earnings "
        "trends. Not financial advice. Past growth ≠ future returns — do your "
        "own research before making any decisions."
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    log.info("Starting weekly growth screen...")
    region_results = {}
    for region, tickers in UNIVERSE.items():
        log.info(f"Screening {region} ({len(tickers)} tickers)...")
        region_results[region] = screen_region(tickers)

    report = format_report(region_results)
    print(report.replace("<b>", "").replace("</b>", ""))  # console preview, plain text

    if send_telegram_message(report):
        log.info("Report sent to Telegram successfully.")
    else:
        log.error("Report was NOT sent to Telegram. Check your credentials.")
        sys.exit(1)


if __name__ == "__main__":
    main()
