#!/usr/bin/env python3
"""
Weekly Stock Growth Screener -> Telegram

Screens a defined universe of US, European, and Asian large/mid-cap stocks,
combines historical revenue/earnings growth trends with forward-looking
signals (analyst growth estimates, price target upside) into a single
"growth potential" score, and sends the top 50 ranked candidates (pooled
across all regions) to a Telegram chat.

This is a QUANTITATIVE SCREENING TOOL based on historical financial data
and analyst estimates. It is NOT financial advice. Past growth and analyst
estimates do not guarantee future returns. Always do your own research
before buying anything.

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

TOP_N_OVERALL = 50            # how many stocks to report, combined across all regions
MIN_YEARS_OF_DATA = 3         # minimum annual periods required to score a stock
REQUEST_DELAY_SECONDS = 1.0   # be polite to Yahoo Finance, avoid throttling
TELEGRAM_CHUNK_SIZE = 3500    # Telegram's limit is 4096 chars; stay safely under it

# Universe of tickers to screen, grouped by region.
# Yahoo Finance ticker suffixes: .DE=Germany, .PA=Paris, .AS=Amsterdam,
# .SW=Switzerland, .MI=Milan, .L=London, .T=Tokyo, .HK=Hong Kong, .KS=Korea,
# .TW=Taiwan. Edit these lists freely to add/remove companies you care about.

UNIVERSE = {
    # Full current S&P 500 constituent list (large-cap US), pulled from the
    # official Wikipedia index page. Covers ~80% of US market cap.
    "US": [
        "MMM", "AOS", "ABT", "ABBV", "ACN", "ADBE", "AMD", "AES", "AFL", "A",
        "APD", "ABNB", "AKAM", "ALB", "ARE", "ALGN", "ALLE", "LNT", "ALL",
        "GOOGL", "GOOG", "MO", "AMZN", "AMCR", "AEE", "AEP", "AXP", "AIG",
        "AMT", "AWK", "AMP", "AME", "AMGN", "APH", "ADI", "AON", "APA",
        "APO", "AAPL", "AMAT", "APP", "APTV", "ACGL", "ADM", "ARES", "ANET",
        "AJG", "AIZ", "T", "ATO", "ADSK", "ADP", "AZO", "AVB", "AVY",
        "AXON", "BKR", "BALL", "BAC", "BAX", "BDX", "BRK-B", "BBY", "TECH",
        "BIIB", "BLK", "BX", "XYZ", "BNY", "BA", "BKNG", "BSX", "BMY",
        "AVGO", "BR", "BRO", "BF-B", "BLDR", "BG", "BXP", "CHRW", "CDNS",
        "CPT", "CPB", "COF", "CAH", "CCL", "CARR", "CVNA", "CASY", "CAT",
        "CBOE", "CBRE", "CDW", "COR", "CNC", "CNP", "CF", "CRL", "SCHW",
        "CHTR", "CVX", "CMG", "CB", "CHD", "CIEN", "CI", "CINF", "CTAS",
        "CSCO", "C", "CFG", "CLX", "CME", "CMS", "KO", "CTSH", "COHR",
        "COIN", "CL", "CMCSA", "FIX", "CAG", "COP", "ED", "STZ", "CEG",
        "COO", "CPRT", "GLW", "CPAY", "CTVA", "CSGP", "COST", "CRH",
        "CRWD", "CCI", "CSX", "CMI", "CVS", "DHR", "DRI", "DDOG", "DVA",
        "DECK", "DE", "DELL", "DAL", "DVN", "DXCM", "FANG", "DLR", "DG",
        "DLTR", "D", "DPZ", "DASH", "DOV", "DOW", "DHI", "DTE", "DUK",
        "DD", "ETN", "EBAY", "SATS", "ECL", "EIX", "EW", "EA", "ELV",
        "EME", "EMR", "ETR", "EOG", "EPAM", "EQT", "EFX", "EQIX", "EQR",
        "ERIE", "ESS", "EL", "EG", "EVRG", "ES", "EXC", "EXE", "EXPE",
        "EXPD", "EXR", "XOM", "FFIV", "FDS", "FICO", "FAST", "FRT", "FDX",
        "FIS", "FITB", "FSLR", "FE", "FISV", "F", "FTNT", "FTV", "FOXA",
        "FOX", "BEN", "FCX", "GRMN", "IT", "GE", "GEHC", "GEV", "GEN",
        "GNRC", "GD", "GIS", "GM", "GPC", "GILD", "GPN", "GL", "GDDY",
        "GS", "HAL", "HIG", "HAS", "HCA", "DOC", "HSIC", "HSY", "HPE",
        "HLT", "HD", "HON", "HRL", "HST", "HWM", "HPQ", "HUBB", "HUM",
        "HBAN", "HII", "IBM", "IEX", "IDXX", "ITW", "INCY", "IR", "PODD",
        "INTC", "IBKR", "ICE", "IFF", "IP", "INTU", "ISRG", "IVZ", "INVH",
        "IQV", "IRM", "JBHT", "JBL", "JKHY", "J", "JNJ", "JCI", "JPM",
        "KVUE", "KDP", "KEY", "KEYS", "KMB", "KIM", "KMI", "KKR", "KLAC",
        "KHC", "KR", "LHX", "LH", "LRCX", "LVS", "LDOS", "LEN", "LII",
        "LLY", "LIN", "LYV", "LMT", "L", "LOW", "LULU", "LITE", "LYB",
        "MTB", "MPC", "MAR", "MMC", "MLM", "MAS", "MA", "MKC", "MCD",
        "MCK", "MDT", "MRK", "META", "MET", "MTD", "MGM", "MCHP", "MU",
        "MSFT", "MAA", "MRNA", "TAP", "MDLZ", "MPWR", "MNST", "MCO", "MS",
        "MOS", "MSI", "MSCI", "NDAQ", "NTAP", "NFLX", "NEM", "NWSA", "NWS",
        "NEE", "NKE", "NI", "NDSN", "NSC", "NTRS", "NOC", "NCLH", "NRG",
        "NUE", "NVDA", "NVR", "NXPI", "ORLY", "OXY", "ODFL", "OMC", "ON",
        "OKE", "ORCL", "OTIS", "PCAR", "PKG", "PLTR", "PANW", "PSKY", "PH",
        "PAYX", "PYPL", "PNR", "PEP", "PFE", "PCG", "PM", "PSX", "PNW",
        "PNC", "POOL", "PPG", "PPL", "PFG", "PG", "PGR", "PLD", "PRU",
        "PEG", "PTC", "PSA", "PHM", "PWR", "QCOM", "DGX", "RL", "RJF",
        "RTX", "O", "REG", "REGN", "RF", "RSG", "RMD", "RVTY", "HOOD",
        "ROK", "ROL", "ROP", "ROST", "RCL", "SPGI", "CRM", "SNDK", "SBAC",
        "SLB", "STX", "SRE", "NOW", "SHW", "SPG", "SWKS", "SJM", "SW",
        "SNA", "SOLV", "SO", "LUV", "SWK", "SBUX", "STT", "STLD", "STE",
        "SYK", "SMCI", "SYF", "SNPS", "SYY", "TMUS", "TROW", "TTWO", "TPR",
        "TRGP", "TGT", "TEL", "TDY", "TER", "TSLA", "TXN", "TPL", "TXT",
        "TMO", "TJX", "TKO", "TTD", "TSCO", "TT", "TDG", "TRV", "TRMB",
        "TFC", "TYL", "TSN", "USB", "UBER", "UDR", "ULTA", "UNP", "UAL",
        "UPS", "URI", "UNH", "UHS", "VLO", "VEEV", "VTR", "VLTO", "VRSN",
        "VRSK", "VZ", "VRTX", "VRT", "VTRS", "VICI", "V", "VST", "VMC",
        "WRB", "GWW", "WAB", "WMT", "DIS", "WBD", "WM", "WAT", "WEC",
        "WFC", "WELL", "WST", "WDC", "WY", "WSM", "WMB", "WTW", "WDAY",
        "WYNN", "XEL", "XYL", "YUM", "ZBRA", "ZBH", "ZTS",
    ],
    # Real, well-known companies across major European exchanges. Not an
    # exhaustive index feed (no free source provides full STOXX 600 small/mid
    # cap constituents), but genuine tradable large/mid-cap names.
    "Europe": [
        # Germany
        "SAP.DE", "SIE.DE", "ALV.DE", "BAS.DE", "BAYN.DE", "BMW.DE",
        "MBG.DE", "VOW3.DE", "DTE.DE", "DBK.DE", "MUV2.DE", "IFX.DE",
        "ADS.DE", "HEN3.DE", "FRE.DE", "RWE.DE", "EOAN.DE", "CON.DE",
        "HEI.DE", "MTX.DE", "CBK.DE", "1COV.DE", "SRT3.DE", "SY1.DE",
        "BEI.DE", "DHL.DE", "VNA.DE", "ZAL.DE", "HNR1.DE", "QIA.DE",
        "BNR.DE", "FME.DE", "LHA.DE",
        # France
        "MC.PA", "TTE.PA", "OR.PA", "SAN.PA", "AI.PA", "AIR.PA", "SU.PA",
        "BNP.PA", "CS.PA", "BN.PA", "KER.PA", "RI.PA", "DG.PA", "SGO.PA",
        "CAP.PA", "EL.PA", "RMS.PA", "GLE.PA", "ACA.PA", "ORA.PA",
        "RNO.PA", "STLAM.PA", "HO.PA", "DSY.PA", "ML.PA", "PUB.PA",
        "LR.PA", "EN.PA", "TEP.PA", "VIE.PA", "ENGI.PA",
        # Netherlands
        "ASML.AS", "UNA.AS", "INGA.AS", "AD.AS", "WKL.AS", "PHIA.AS",
        "HEIA.AS", "PRX.AS", "AKZA.AS", "RAND.AS", "KPN.AS", "NN.AS",
        "ASM.AS",
        # Switzerland
        "NESN.SW", "ROG.SW", "NOVN.SW", "UBSG.SW", "ZURN.SW", "CFR.SW",
        "ABBN.SW", "SIKA.SW", "LONN.SW", "PGHN.SW", "GEBN.SW", "SREN.SW",
        "HOLN.SW", "KNIN.SW", "UHR.SW", "STMN.SW",
        # Italy
        "ENI.MI", "ENEL.MI", "ISP.MI", "UCG.MI", "RACE.MI", "G.MI",
        "MONC.MI", "PRY.MI", "TRN.MI", "SRG.MI", "LDO.MI", "CPR.MI",
        # Spain
        "ITX.MC", "IBE.MC", "BBVA.MC", "REP.MC", "TEF.MC", "FER.MC",
        "AMS.MC", "CLNX.MC", "NTGY.MC",
        # UK
        "AZN.L", "SHEL.L", "HSBA.L", "ULVR.L", "BP.L", "GSK.L", "DGE.L",
        "RIO.L", "BHP.L", "REL.L", "BATS.L", "LLOY.L", "BARC.L", "NWG.L",
        "STAN.L", "AV.L", "LGEN.L", "NG.L", "SSE.L", "CPG.L", "EXPN.L",
        "LSEG.L", "SGE.L", "RKT.L", "CRDA.L", "SN.L", "TSCO.L", "SBRY.L",
        "MKS.L", "NXT.L", "RR.L", "BA.L", "ANTO.L", "GLEN.L", "AAL.L",
        "IMB.L", "III.L", "ITRK.L", "PSON.L", "FLTR.L", "HLMA.L", "SPX.L",
        "WEIR.L", "SMIN.L",
        # Nordics
        "NOVO-B.CO", "MAERSK-B.CO", "ORSTED.CO", "DSV.CO", "CARL-B.CO",
        "VOLV-B.ST", "ERIC-B.ST", "ATCO-A.ST", "SEB-A.ST", "HM-B.ST",
        "SAND.ST", "INVE-B.ST", "EQNR.OL", "TEL.OL", "NOKIA.HE",
        "KNEBV.HE", "UPM.HE", "NDA-FI.HE",
        # Belgium
        "ABI.BR", "KBC.BR", "UCB.BR", "SOLB.BR",
    ],
    # Real companies across major Asian exchanges (Japan, Hong Kong,
    # South Korea, Taiwan, plus a few mainland China A-shares).
    "Asia": [
        # Japan
        "7203.T", "6758.T", "9984.T", "9432.T", "8306.T", "8058.T",
        "8031.T", "8316.T", "8411.T", "7267.T", "7201.T", "7751.T",
        "7974.T", "6861.T", "6501.T", "6752.T", "4901.T", "6367.T",
        "6954.T", "6981.T", "8035.T", "6857.T", "4063.T", "4502.T",
        "4503.T", "4568.T", "9433.T", "3382.T", "9983.T", "8001.T",
        "8002.T", "2914.T", "4452.T", "2802.T", "2502.T", "2503.T",
        "9020.T", "9022.T", "5401.T", "5411.T", "6301.T", "7011.T",
        "7013.T", "6902.T", "5108.T", "7270.T", "7261.T", "7269.T",
        "7272.T", "4755.T", "2413.T", "6098.T", "4684.T", "8604.T",
        "8601.T", "8766.T", "8725.T", "8630.T", "8591.T", "9735.T",
        "6594.T", "6645.T", "4543.T", "7733.T", "7741.T", "4911.T",
        "9843.T",
        # Hong Kong
        "0700.HK", "9988.HK", "1299.HK", "0941.HK", "3690.HK", "9618.HK",
        "0388.HK", "2318.HK", "0883.HK", "3988.HK", "1398.HK", "0939.HK",
        "1810.HK", "1211.HK", "9999.HK", "9888.HK", "9961.HK", "2313.HK",
        "0027.HK", "1928.HK", "0823.HK", "0016.HK", "0001.HK", "0002.HK",
        "0006.HK", "0019.HK", "2628.HK", "0386.HK", "0857.HK",
        # South Korea
        "005930.KS", "000660.KS", "373220.KS", "207940.KS", "035420.KS",
        "005380.KS", "000270.KS", "051910.KS", "068270.KS", "005490.KS",
        "035720.KS", "096770.KS", "086790.KS", "105560.KS", "055550.KS",
        "066570.KS", "006400.KS", "028260.KS",
        # Taiwan
        "2330.TW", "2317.TW", "2454.TW", "2308.TW", "2412.TW", "1301.TW",
        "2882.TW", "2881.TW", "2303.TW", "2382.TW", "2408.TW", "3711.TW",
        # China A-shares (limited free-data coverage; kept small)
        "600519.SS", "601318.SS", "300750.SZ", "601398.SS",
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

        # Forward-looking signals, used to gauge FUTURE potential rather than
        # just past performance. Not all tickers have all fields (especially
        # analyst estimates for smaller/non-US names), so treat as optional.
        forward_revenue_growth = info.get("revenueGrowth")      # trailing-quarter YoY, analyst-adjusted
        forward_earnings_growth = info.get("earningsGrowth")    # forward-looking analyst estimate
        current_price = info.get("currentPrice")
        target_price = info.get("targetMeanPrice")
        analyst_upside = None
        if current_price and target_price and current_price > 0:
            analyst_upside = (target_price / current_price) - 1

        return {
            "ticker": ticker_symbol,
            "name": name,
            "revenue_cagr": revenue_cagr,
            "latest_yoy_revenue_growth": latest_yoy,
            "consistent_growth": consistent_growth,
            "net_income_cagr": net_income_cagr,
            "forward_revenue_growth": forward_revenue_growth,
            "forward_earnings_growth": forward_earnings_growth,
            "analyst_upside": analyst_upside,
        }

    except Exception as e:
        log.warning(f"Skipping {ticker_symbol}: {e}")
        return None


def growth_potential_score(r):
    """
    Combines historical growth trend with forward-looking signals into a
    single "potential to grow" score. Weighted so that consistent past
    growth matters, but analyst-forward estimates and price target upside
    (which reflect expectations of FUTURE growth) also pull weight, rather
    than ranking purely on trailing performance.
    """
    score = 0.4 * r["revenue_cagr"]
    if r["forward_revenue_growth"] is not None:
        score += 0.3 * r["forward_revenue_growth"]
    if r["forward_earnings_growth"] is not None:
        score += 0.2 * r["forward_earnings_growth"]
    if r["analyst_upside"] is not None:
        score += 0.1 * r["analyst_upside"]
    return score


def screen_region(tickers, region_name):
    results = []
    for t in tickers:
        profile = get_growth_profile(t)
        if profile:
            profile["region"] = region_name
            results.append(profile)
        time.sleep(REQUEST_DELAY_SECONDS)
    return results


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


def send_telegram_report(full_text):
    """
    A top-50 list is too long for a single Telegram message (4096 char
    limit), so split on line boundaries into safe-sized chunks and send
    them in order.
    """
    lines = full_text.split("\n")
    chunks = []
    current = ""
    for line in lines:
        if len(current) + len(line) + 1 > TELEGRAM_CHUNK_SIZE:
            chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)

    all_ok = True
    for chunk in chunks:
        if not send_telegram_message(chunk):
            all_ok = False
        time.sleep(0.5)  # avoid Telegram's own rate limiting between messages
    return all_ok


def format_report(ranked_stocks):
    date_str = datetime.now().strftime("%Y-%m-%d")
    lines = [
        f"<b>📈 Weekly Growth Potential Watchlist — {date_str}</b>",
        f"Top {len(ranked_stocks)} candidates, ranked by combined historical "
        f"+ forward-looking growth signals.",
        "",
    ]

    if not ranked_stocks:
        lines.append("No candidates met the screening criteria this week.")

    for i, s in enumerate(ranked_stocks, 1):
        cagr = f"{s['revenue_cagr']*100:.1f}%"
        fwd_rev = f"{s['forward_revenue_growth']*100:.1f}%" if s["forward_revenue_growth"] is not None else "n/a"
        fwd_earn = f"{s['forward_earnings_growth']*100:.1f}%" if s["forward_earnings_growth"] is not None else "n/a"
        upside = f"{s['analyst_upside']*100:+.1f}%" if s["analyst_upside"] is not None else "n/a"
        lines.append(
            f"{i}. <b>{s['ticker']}</b> ({s['name']}, {s['region']}) — "
            f"Revenue CAGR: {cagr} | Fwd rev. growth: {fwd_rev} | "
            f"Fwd earnings growth: {fwd_earn} | Analyst target upside: {upside}"
        )

    lines.append("")
    lines.append(
        "⚠️ Automated quantitative screen combining historical growth trends "
        "with analyst forward estimates and price targets. This reflects "
        "growth POTENTIAL, not a guarantee — analyst estimates can be wrong "
        "or biased. Not financial advice. Do your own research before making "
        "any decisions."
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    log.info("Starting weekly growth potential screen...")
    all_results = []
    for region, tickers in UNIVERSE.items():
        log.info(f"Screening {region} ({len(tickers)} tickers)...")
        all_results.extend(screen_region(tickers, region))

    # Quality gate: revenue must have actually grown overall (positive CAGR).
    # We don't require zero-decline consistency here (that's too strict once
    # we're ranking for potential rather than just steady past performers).
    candidates = [r for r in all_results if r["revenue_cagr"] > 0]

    for r in candidates:
        r["score"] = growth_potential_score(r)

    candidates.sort(key=lambda r: r["score"], reverse=True)
    top = candidates[:TOP_N_OVERALL]

    report = format_report(top)
    print(report.replace("<b>", "").replace("</b>", ""))  # console preview, plain text

    if send_telegram_report(report):
        log.info("Report sent to Telegram successfully.")
    else:
        log.error("Report was NOT fully sent to Telegram. Check your credentials.")
        sys.exit(1)


if __name__ == "__main__":
    main()
