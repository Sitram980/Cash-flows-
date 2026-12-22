import os
import io
import time
import datetime as dt
import requests
import numpy as np
import pandas as pd
import yfinance as yf

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/csv,application/json,text/plain,*/*",
    "Referer": "https://www.nseindia.com/",
}

CANON_MAP = {
    "Financial Services": "Financial Services",
    "Information Technology": "Information Technology",
    "Healthcare": "Healthcare",
    "Automobile and Auto Components": "Automobile and Auto Components",
    "Fast Moving Consumer Goods": "Fast Moving Consumer Goods",
    "Oil Gas & Consumable Fuels": "Oil, Gas & Consumable Fuels",
    "Oil, Gas & Consumable Fuels": "Oil, Gas & Consumable Fuels",
    "Capital Goods": "Capital Goods",
    "Metals & Mining": "Metals & Mining",
    "Consumer Durables": "Consumer Durables",
    "Consumer Services": "Consumer Services",
    "Power": "Power",
    "Construction": "Construction",
    "Construction Materials": "Construction Materials",
    "Chemicals": "Chemicals",
    "Telecommunication": "Telecommunication",
    "Realty": "Realty",
    "Services": "Services",
    "Textiles": "Textiles",
    "Media Entertainment & Publication": "Media, Entertainment & Publication",
    "Media, Entertainment & Publication": "Media, Entertainment & Publication",
    "Diversified": "Diversified",
    "Utilities": "Utilities",
    "Forest Materials": "Forest Materials",
}

BSE_SECTOR_MAP = {
    "bank": "Financial Services", "finance": "Financial Services", "financial": "Financial Services",
    "nbfc": "Financial Services", "insurance": "Financial Services", "broking": "Financial Services",
    "investment": "Financial Services", "software": "Information Technology", "it ": "Information Technology",
    "computer": "Information Technology", "pharma": "Healthcare", "hospital": "Healthcare",
    "healthcare": "Healthcare", "medical": "Healthcare", "auto": "Automobile and Auto Components",
    "tyre": "Automobile and Auto Components", "fmcg": "Fast Moving Consumer Goods",
    "food": "Fast Moving Consumer Goods", "beverage": "Fast Moving Consumer Goods",
    "sugar": "Fast Moving Consumer Goods", "tea": "Fast Moving Consumer Goods",
    "tobacco": "Fast Moving Consumer Goods", "personal care": "Fast Moving Consumer Goods",
    "oil": "Oil, Gas & Consumable Fuels", "gas": "Oil, Gas & Consumable Fuels",
    "petro": "Oil, Gas & Consumable Fuels", "refiner": "Oil, Gas & Consumable Fuels",
    "coal": "Oil, Gas & Consumable Fuels", "capital goods": "Capital Goods",
    "engineering": "Capital Goods", "electrical": "Capital Goods", "electronic": "Capital Goods",
    "industrial": "Capital Goods", "defence": "Capital Goods", "aerospace": "Capital Goods",
    "cable": "Capital Goods", "pump": "Capital Goods", "metal": "Metals & Mining",
    "steel": "Metals & Mining", "iron": "Metals & Mining", "aluminium": "Metals & Mining",
    "copper": "Metals & Mining", "zinc": "Metals & Mining", "mining": "Metals & Mining",
    "consumer durable": "Consumer Durables", "appliance": "Consumer Durables",
    "jewel": "Consumer Durables", "footwear": "Consumer Durables", "hotel": "Consumer Services",
    "retail": "Consumer Services", "restaurant": "Consumer Services", "tourism": "Consumer Services",
    "education": "Consumer Services", "power": "Power", "electric": "Power", "solar": "Power",
    "energy": "Power", "construction": "Construction", "infra": "Construction",
    "cement": "Construction Materials", "ceramic": "Construction Materials",
    "glass": "Construction Materials", "building": "Construction Materials", "chemical": "Chemicals",
    "fertilizer": "Chemicals", "agro": "Chemicals", "pesticide": "Chemicals", "dye": "Chemicals",
    "plastic": "Chemicals", "polymer": "Chemicals", "telecom": "Telecommunication",
    "realty": "Realty", "real estate": "Realty", "housing": "Realty", "logistic": "Services",
    "transport": "Services", "shipping": "Services", "aviation": "Services", "port": "Services",
    "textile": "Textiles", "garment": "Textiles", "apparel": "Textiles", "yarn": "Textiles",
    "fabric": "Textiles", "media": "Media, Entertainment & Publication",
    "entertainment": "Media, Entertainment & Publication", "broadcast": "Media, Entertainment & Publication",
    "print": "Media, Entertainment & Publication", "paper": "Forest Materials",
    "wood": "Forest Materials", "plywood": "Forest Materials", "diversified": "Diversified",
}

KNOWN_ETFS = {
    "NV20", "NIFTYBEES", "BANKBEES", "GOLDBEES", "SILVERBEES", "LIQUIDBEES", "LIQUID1",
    "MON100", "JUNIORBEES", "ITBEES", "PHARMABEES", "MID150BEES", "SETFNIF50",
    "UTINIFTETF", "HDFCNIFETF", "ICICIB22", "CPSEETF", "MAFANG", "HNGSNGBEES",
    "CONSUMBEES", "AUTOBEES", "INFRABEES", "PSUBNKBEES", "SHARIABEES", "DIVOPPBEES",
    "FMCGIETF", "LIQUIDCASE",
}

CAR_LIST = {
    "WAAREERTL", "MUKKA", "ECORECO", "WEIZMANIND", "FMCGIETF",
    "RAYMONDREL", "JYOTIRES", "GNFC", "BEARDSELL", "RPPINFRA",
    "AWL", "EIEL", "IRFC", "JIOFIN", "GSFC",
    "KPIGREEN", "LIQUIDCASE", "KNRCON", "POWERGRID", "GRSE",
    "RELAXO", "KSOLVES", "SIKA", "SDBL", "TATAPOWER",
    "BAJFINANCE", "GMRAIRPORT", "NLCINDIA", "AUROPHARMA", "KOTHARIPET",
    "APARINDS", "RAYMOND", "HAPPSTMNDS", "HBSL", "SHAREINDIA",
}


def canon_ind(val):
    s = str(val or "").strip()
    if not s or s.lower() == "nan":
        return "Others"
    if s.upper() == "ETF":
        return "ETF"
    clean = s.replace(",", "")
    for k, v in CANON_MAP.items():
        if k.replace(",", "").lower() == clean.lower():
            return v
    low = s.lower()
    for kw, sec in BSE_SECTOR_MAP.items():
        if kw in low:
            return sec
    return s

def fetch_text(url, timeout=20):
    sess = requests.Session()
    try:
        sess.get("https://www.nseindia.com", headers=HEADERS, timeout=10)
    except Exception:
        pass
    r = sess.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.text

def get_sector_and_cap_maps():
    ind_map, cap_map, n500_set = {}, {}, set()
    if os.path.exists("flow.csv"):
        try:
            old = pd.read_csv("flow.csv")
            for _, row in old.iterrows():
                sym = str(row.get("Symbol", "")).strip().upper()
                ind = str(row.get("Industry", "")).strip()
                cp = str(row.get("Cap", "")).strip()
                n5 = str(row.get("N500", "")).strip().upper()
                if sym and ind and ind.lower() != "nan" and ind != "Others":
                    ind_map[sym] = canon_ind(ind)
                if sym and cp and cp.lower() != "nan":
                    cap_map[sym] = cp
                if sym and n5 == "Y":
                    n500_set.add(sym)
        except Exception:
            pass

    idx_sources = [
        ("https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv", None, None, True),
        ("https://nsearchives.nseindia.com/content/indices/ind_nifty100list.csv", "Large", None, True),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftymidcap150list.csv", "Mid", None, True),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftysmallcap250list.csv", "Small", None, True),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv", "Micro", None, False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv", None, None, False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftybanklist.csv", None, "Financial Services", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyfinancelist.csv", None, "Financial Services", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftypsubanklist.csv", None, "Financial Services", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyitlist.csv", None, "Information Technology", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftypharmalist.csv", None, "Healthcare", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyhealthcarelist.csv", None, "Healthcare", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyautolist.csv", None, "Automobile and Auto Components", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyfmcglist.csv", None, "Fast Moving Consumer Goods", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftymetallist.csv", None, "Metals & Mining", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyenergy_list.csv", None, "Oil, Gas & Consumable Fuels", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyoilgaslist.csv", None, "Oil, Gas & Consumable Fuels", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyrealtylist.csv", None, "Realty", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftymedialist.csv", None, "Media, Entertainment & Publication", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyconsumerdurableslist.csv", None, "Consumer Durables", False),
        ("https://nsearchives.nseindia.com/content/indices/ind_niftyinfralist.csv", None, "Construction", False),
        ("https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv", None, None, True),
        ("https://www.niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv", None, None, False),
    ]
    for url, cap_label, forced_sec, is_n500 in idx_sources:
        try:
            df = pd.read_csv(io.StringIO(fetch_text(url, timeout=15)))
            df.columns = [c.strip() for c in df.columns]
            if "Symbol" in df.columns:
                for _, row in df.iterrows():
                    sym = str(row["Symbol"]).strip().upper()
                    if not sym or sym == "NAN":
                        continue
                    if is_n500:
                        n500_set.add(sym)
                    if "Industry" in df.columns:
                        ind = canon_ind(row["Industry"])
                        if ind != "Others":
                            ind_map[sym] = ind
                    if forced_sec and sym not in ind_map:
                        ind_map[sym] = forced_sec
                    if cap_label and sym not in cap_map:
                        cap_map[sym] = cap_label
        except Exception:
            continue

    for etf_sym in KNOWN_ETFS:
        ind_map[etf_sym] = "ETF"
        n500_set.discard(etf_sym)

    print(f"Mapped sectors: {len(ind_map)} | Nifty 500 symbols: {len(n500_set)}")
    return ind_map, cap_map, n500_set

def fetch_nse_bhavcopy():
    deliv_map, bhav_syms = {}, []
    sess = requests.Session()
    try:
        sess.get("https://www.nseindia.com", headers=HEADERS, timeout=10)
    except Exception:
        pass
    today = dt.date.today()
    for back in range(0, 8):
        d = today - dt.timedelta(days=back)
        if d.weekday() >= 5:
            continue
        ds = d.strftime("%d%m%Y")
        url = f"https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{ds}.csv"
        try:
            r = sess.get(url, headers=HEADERS, timeout=15)
            if r.status_code == 200 and "SYMBOL" in r.text[:200]:
                df = pd.read_csv(io.StringIO(r.text))
                df.columns = [c.strip() for c in df.columns]
                if "SERIES" in df.columns:
                    df = df[df["SERIES"].astype(str).str.strip().isin(["EQ", "BE"])]
                for _, row in df.iterrows():
                    sym = str(row.get("SYMBOL", "")).strip().upper()
                    if not sym or sym == "NAN":
                        continue
                    bhav_syms.append(sym)
                    dp = pd.to_numeric(str(row.get("DELIV_PER", "")).strip(), errors="coerce")
                    if pd.notna(dp) and dp > 0:
                        deliv_map[sym] = round(float(dp), 1)
                if len(bhav_syms) > 500:
                    print(f"Loaded NSE Bhavcopy ({ds}): {len(bhav_syms)} stocks")
                    break
        except Exception:
            continue
    return bhav_syms, deliv_map

def get_all_universe(ind_map, bhav_syms, n500_set):
    nse_syms = set(ind_map.keys()) | set(bhav_syms)
    try:
        df = pd.read_csv(io.StringIO(fetch_text("https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv", timeout=20)))
        df.columns = [c.strip() for c in df.columns]
        if "SYMBOL" in df.columns:
            if "SERIES" in df.columns:
                df = df[df["SERIES"].astype(str).str.strip().isin(["EQ", "BE"])]
            for _, row in df.iterrows():
                sym = str(row["SYMBOL"]).strip().upper()
                if sym and sym.isalnum():
                    nse_syms.add(sym)
                    nm = str(row.get("NAME OF COMPANY", "")).upper()
                    if any(k in nm for k in ("ETF", "EXCHANGE TRADED", "MUTUAL FUND", "INDEX FUND", "BEES")) or sym in KNOWN_ETFS:
                        ind_map[sym] = "ETF"
                        n500_set.discard(sym)
        print(f"Total NSE equity + ETF symbols: {len(nse_syms)}")
    except Exception as e:
        print(f"EQUITY_L fallback ({len(nse_syms)}): {e}")

    bse_tickers = set()
    try:
        bse_headers = {"User-Agent": HEADERS["User-Agent"], "Accept": "application/json", "Referer": "https://www.bseindia.com/"}
        r = requests.get("https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry=&segment=Equity&status=Active", headers=bse_headers, timeout=15)
        if r.status_code == 200:
            for it in r.json():
                scd = str(it.get("SCRIP_CD", "")).strip()
                sid = str(it.get("scrip_id", "")).strip().upper()
                grp = str(it.get("GROUP", "")).strip().upper()
                ind_raw = it.get("INDUSTRY", "")
                if ind_raw:
                    mapped_sec = canon_ind(ind_raw)
                    if mapped_sec != "Others":
                        if sid and sid not in ind_map:
                            ind_map[sid] = mapped_sec
                        if scd.isdigit() and f"{scd}.BO" not in ind_map:
                            ind_map[f"{scd}.BO"] = mapped_sec
                if scd.isdigit() and grp in ("A", "B") and sid not in nse_syms:
                    bse_tickers.add(f"{scd}.BO")
    except Exception:
        pass

    if os.path.exists("extra_symbols.txt"):
        try:
            with open("extra_symbols.txt", "r", encoding="utf-8") as f:
                for line in f:
                    raw = line.strip().upper()
                    if not raw or raw.startswith("#"):
                        continue
                    if raw.startswith("BSE:"):
                        raw = raw.split(":", 1)[1].strip() + ".BO"
                    if raw.endswith(".BO"):
                        bse_tickers.add(raw)
                    elif raw.isdigit():
                        bse_tickers.add(raw + ".BO")
                    else:
                        nse_syms.add(raw.replace(".NS", ""))
        except Exception:
            pass

    if os.path.exists("flow.csv"):
        try:
            old = pd.read_csv("flow.csv")
            for s in old["Symbol"].dropna().astype(str):
                su = s.strip().upper()
                if su.endswith(".BO"):
                    bse_tickers.add(su)
        except Exception:
            pass

    clean_nse = sorted([s for s in nse_syms if s and not s.startswith("NIFTY") and not s.endswith(".BO") and len(s) <= 20])
    tickers = [f"{s}.NS" for s in clean_nse] + sorted(bse_tickers)
    print(f"Combined NSE ({len(clean_nse)}) + BSE ({len(bse_tickers)}) = {len(tickers)} tickers")
    return tickers

# --- EXACT PRESERVED MKR SETTING: Causal Gaussian (h=14.0, Non-repainting) ---
def kernel_reg(prices, h=14.0, r=8.0):
    y = np.asarray(prices, dtype=float).ravel()[-120:]
    n = len(y)
    lags = np.arange(n, dtype=float) / 14.0
    weights = np.exp(-0.5 * (lags ** 2))
    out = np.empty(n, dtype=float)
    for i in range(n):
        w = weights[:i + 1]
        out[i] = np.dot(w, y[i::-1]) / np.sum(w)
    return out

def analyze_mkr(closes):
    closes = np.asarray(closes, dtype=float).ravel()
    if len(closes) < 30:
        return "SELL", "", "", "", "", np.nan, np.nan, np.nan
    line = kernel_reg(closes, h=14.0)
    c_tail = closes[-len(line):]
    sig = "BUY" if float(line[-1] - line[-2]) >= 0 else "SELL"
    turn_ago = 0
    for k in range(len(line) - 2, 0, -1):
        s_prev = float(line[k] - line[k - 1])
        if (sig == "BUY" and s_prev < 0) or (sig == "SELL" and s_prev >= 0):
            break
        turn_ago += 1
    cross_dir, cross_ago = "", ""
    for k in range(len(line) - 1, max(0, len(line) - 15), -1):
        if c_tail[k] > line[k] and c_tail[k - 1] <= line[k - 1]:
            cross_dir, cross_ago = "UP", len(line) - 1 - k
            break
        if c_tail[k] < line[k] and c_tail[k - 1] >= line[k - 1]:
            cross_dir, cross_ago = "DN", len(line) - 1 - k
            break
    fresh = "Y" if (turn_ago <= 2 or (cross_ago != "" and cross_ago <= 2)) else ""
    resid = c_tail[-30:] - line[-30:]
    std = float(np.std(resid)) if len(resid) >= 5 else 0.0
    mid = round(float(line[-1]), 2)
    return sig, fresh, turn_ago, cross_dir, cross_ago, mid, round(mid + 2.0 * std, 2), round(max(0.0, mid - 2.0 * std), 2)

def calc_rsi(series, period=14):
    arr = np.asarray(series, dtype=float).ravel()
    if len(arr) < period + 2:
        return np.nan
    delta = pd.Series(arr).diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    val = (100 - (100 / (1 + rs))).iloc[-1]
    return round(float(val), 1) if pd.notna(val) else np.nan

def calc_wma(arr, period):
    s = pd.Series(arr, dtype=float)
    weights = np.arange(1, period + 1, dtype=float)
    w_sum = weights.sum()
    return s.rolling(period).apply(lambda x: np.dot(x, weights) / w_sum, raw=True).to_numpy()

def calc_hilega_milega(closes, highs, lows, vols):
    """Exact Hilega-Milega Pro (RSI 9, Fast EMA 3, Slow WMA 21, Swing/Rev/Div + Score)."""
    closes = np.asarray(closes, dtype=float).ravel()
    highs = np.asarray(highs, dtype=float).ravel()
    lows = np.asarray(lows, dtype=float).ravel()
    vols = np.asarray(vols, dtype=float).ravel()
    n = len(closes)
    if n < 35:
        return "", "", "", "", 0

    delta = pd.Series(closes).diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1.0 / 9.0, min_periods=9, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / 9.0, min_periods=9, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = (100.0 - (100.0 / (1.0 + rs))).fillna(50.0).to_numpy()

    fast_ema = pd.Series(rsi).ewm(span=3, adjust=False).mean().to_numpy()
    slow_wma = calc_wma(rsi, 21)

    hm_dir = "BUY" if (not np.isnan(slow_wma[-1]) and fast_ema[-1] >= slow_wma[-1]) else "SELL"

    lbL, lbR = 5, 3
    pl_indices, ph_indices = [], []
    bull_div_bars, bear_div_bars = set(), set()

    for p in range(lbL, n - lbR):
        win_rsi = rsi[p - lbL : p + lbR + 1]
        if not np.isnan(rsi[p]):
            if rsi[p] == np.min(win_rsi) and np.sum(win_rsi == rsi[p]) == 1:
                if len(pl_indices) >= 1:
                    prev_p = pl_indices[-1]
                    if rsi[p] > rsi[prev_p] and lows[p] < lows[prev_p]:
                        bull_div_bars.add(p + lbR)
                pl_indices.append(p)
            if rsi[p] == np.max(win_rsi) and np.sum(win_rsi == rsi[p]) == 1:
                if len(ph_indices) >= 1:
                    prev_p = ph_indices[-1]
                    if rsi[p] < rsi[prev_p] and highs[p] > highs[prev_p]:
                        bear_div_bars.add(p + lbR)
                ph_indices.append(p)

    last_tag = ""
    last_ago = ""
    has_div = ""

    for i in range(max(22, n - 40), n):
        if np.isnan(slow_wma[i]) or np.isnan(slow_wma[i - 1]):
            continue
        cross_up = (fast_ema[i] > slow_wma[i]) and (fast_ema[i - 1] <= slow_wma[i - 1])
        cross_dn = (fast_ema[i] < slow_wma[i]) and (fast_ema[i - 1] >= slow_wma[i - 1])
        r_now = rsi[i]

        swing_buy = cross_up and (50.0 < r_now <= 68.0)
        swing_sell = cross_dn and (32.0 <= r_now < 50.0)
        rev_bull = cross_up and (r_now <= 32.0)
        rev_bear = cross_dn and (r_now >= 68.0)
        b_div = i in bull_div_bars
        s_div = i in bear_div_bars

        if swing_buy:
            last_tag, last_ago = "SWING", n - 1 - i
        elif rev_bull:
            last_tag, last_ago = "REV", n - 1 - i
        elif swing_sell:
            last_tag, last_ago = "SWING", n - 1 - i
        elif rev_bear:
            last_tag, last_ago = "REV", n - 1 - i
        elif b_div:
            last_tag, last_ago = "DIV", n - 1 - i
        elif s_div:
            last_tag, last_ago = "DIV", n - 1 - i

        if (n - 1 - i) <= 5 and (b_div or s_div):
            has_div = "BULL" if b_div else "BEAR"

    if not last_tag and not np.isnan(slow_wma[-1]):
        spread = fast_ema[-1] - slow_wma[-1]
        if abs(spread) >= 3.0:
            last_tag = "SWING"

    ret30 = ((closes[-1] - closes[-31]) / closes[-31]) * 100.0 if closes[-31] > 0 else 0.0
    vol_sma = float(np.mean(vols[-20:])) if len(vols) >= 20 else float(np.mean(vols))
    vol_mult = (float(vols[-1]) / vol_sma) if vol_sma > 0 else 1.0
    tot_score = (
        (25 if rsi[-1] > 50 else 0)
        + (25 if (not np.isnan(slow_wma[-1]) and fast_ema[-1] > slow_wma[-1]) else 0)
        + (25 if ret30 > 0 else 0)
        + (25 if vol_mult >= 1.0 else (15 if vol_mult >= 0.7 else 0))
    )
    return hm_dir, last_tag, last_ago, has_div, int(tot_score)

def calc_sahil(closes, highs, lows):
    closes = np.asarray(closes, dtype=float).ravel()
    highs = np.asarray(highs, dtype=float).ravel()
    lows = np.asarray(lows, dtype=float).ravel()
    if len(closes) < 60:
        return "", "", "", ""
    state, last_change, bo_lvl, tsl_lvl = "", 999, "", ""
    for i in range(55, len(closes)):
        hh55 = float(np.max(highs[i - 55 : i]))
        ll20 = float(np.min(lows[i - 20 : i]))
        c = float(closes[i])
        if c > hh55:
            if state != "BUY":
                state, last_change = "BUY", len(closes) - 1 - i
            bo_lvl, tsl_lvl = round(hh55, 2), round(ll20, 2)
        elif c < ll20:
            if state != "SELL":
                state, last_change = "SELL", len(closes) - 1 - i
            tsl_lvl = round(ll20, 2)
        elif state == "BUY":
            tsl_lvl = round(ll20, 2)
    return state, (last_change if last_change < 999 else ""), bo_lvl, tsl_lvl

def calc_vcp(closes, highs, lows, vols):
    closes = np.asarray(closes, dtype=float).ravel()
    highs = np.asarray(highs, dtype=float).ravel()
    lows = np.asarray(lows, dtype=float).ravel()
    vols = np.asarray(vols, dtype=float).ravel()
    if len(closes) < 160:
        return "N", ""
    c_now = float(closes[-1])
    ema50 = float(pd.Series(closes).ewm(span=50, adjust=False).mean().iloc[-1])
    ema150 = float(pd.Series(closes).ewm(span=150, adjust=False).mean().iloc[-1])
    hi_52w = float(np.max(highs[-252:])) if len(highs) >= 252 else float(np.max(highs))
    if not (c_now > ema50 and ema50 > ema150 and c_now >= 0.75 * hi_52w):
        return "N", ""
    r1 = (float(np.max(highs[-35:-15])) - float(np.min(lows[-35:-15]))) / c_now
    r2 = (float(np.max(highs[-15:-5])) - float(np.min(lows[-15:-5]))) / c_now
    r3 = (float(np.max(highs[-5:])) - float(np.min(lows[-5:]))) / c_now
    v5, v20 = float(np.mean(vols[-5:])), float(np.mean(vols[-20:]))
    if v20 > 0 and r3 <= 0.08 and r3 < r2 and r2 <= r1 * 1.05 and v5 <= v20 * 1.05:
        return "Y", f"{r3 * 100:.1f}%"
    return "N", ""

def calc_ema100_cross(closes, vols, rsi_d):
    closes = np.asarray(closes, dtype=float).ravel()
    vols = np.asarray(vols, dtype=float).ravel()
    if len(closes) < 105:
        return "", "", ""
    ema100 = pd.Series(closes).ewm(span=100, adjust=False).mean().to_numpy()
    vol20 = float(np.mean(vols[-21:-1])) if len(vols) >= 21 else float(np.mean(vols))
    if vol20 <= 0:
        return "", "", ""
    vol_ratio_today = round(float(vols[-1]) / vol20, 2)
    for ago_idx in range(0, 4):
        idx = len(closes) - 1 - ago_idx
        if idx < 1:
            break
        if closes[idx] > ema100[idx] and closes[idx - 1] <= ema100[idx - 1] and closes[-1] > ema100[-1]:
            bar_v20 = float(np.mean(vols[max(0, idx - 20):idx])) or vol20
            vr = round(float(vols[idx]) / bar_v20, 2)
            if vr >= 1.5 and (pd.notna(rsi_d) and rsi_d > 50):
                return "UP", ago_idx, vr
    return "", "", vol_ratio_today

def calc_pocket_pivot_20_50(opens, closes, highs, lows, vols):
    opens = np.asarray(opens, dtype=float).ravel()
    closes = np.asarray(closes, dtype=float).ravel()
    highs = np.asarray(highs, dtype=float).ravel()
    lows = np.asarray(lows, dtype=float).ravel()
    vols = np.asarray(vols, dtype=float).ravel()
    if len(closes) < 55:
        return "N", ""
    c_now, c_prev, o_now, v_now = float(closes[-1]), float(closes[-2]), float(opens[-1]), float(vols[-1])
    if not (c_now > c_prev and c_now >= o_now):
        return "N", ""
    down_vols = [float(vols[i]) for i in range(len(closes) - 11, len(closes) - 1) if closes[i] < closes[i - 1]]
    if not down_vols:
        return "N", ""
    if not (v_now > max(down_vols) and v_now > float(np.mean(vols[-21:-1]))):
        return "N", ""
    s_close = pd.Series(closes)
    ema20 = s_close.ewm(span=20, adjust=False).mean().to_numpy()
    ema50 = s_close.ewm(span=50, adjust=False).mean().to_numpy()
    bo_20 = (c_now > ema20[-1]) and (float(lows[-1]) <= ema20[-1] * 1.02 or c_prev <= ema20[-2])
    bo_50 = (c_now > ema50[-1]) and (float(lows[-1]) <= ema50[-1] * 1.02 or c_prev <= ema50[-2])
    if bo_20 and bo_50:
        return "Y", "20+50 EMA"
    if bo_20:
        return "Y", "20 EMA"
    if bo_50:
        return "Y", "50 EMA"
    return "N", ""

def calc_car(closes, highs, dates):
    """
    Genius Stock CAR (Cumulative Average from 52-Week High Date).
    - Finds most recent 52W intraday High Date (last 252 trading days).
    - Computes expanding Cumulative Average of Close from High Date to latest date.
    - Tracks consecutive rising days in Cumulative Average (equivalent to Close > prev CA).
    - Signal:
        BUY          -> >=10 days since high & CA rising across all latest 10 trading days (9 upward steps)
        WATCH        -> >=4 days since high, CA rising >=3 consecutive days, and Close > latest CA
        AVOID / HOLD -> otherwise
    """
    closes = np.asarray(closes, dtype=float).ravel()
    highs = np.asarray(highs, dtype=float).ravel()
    n = len(closes)
    if n < 10 or len(highs) != n:
        return "", np.nan, np.nan, 0, 0, "AVOID / HOLD"

    win = min(252, n)
    win_start = n - win
    win_highs = highs[win_start:]
    rel_idx = len(win_highs) - 1 - int(np.argmax(win_highs[::-1]))
    high_idx = win_start + rel_idx

    high_date = pd.Timestamp(dates[high_idx]).strftime("%Y-%m-%d")
    car_closes = closes[high_idx:]
    car_days = int(len(car_closes))
    cum_avg = np.cumsum(car_closes) / np.arange(1, car_days + 1, dtype=float)
    car_val = round(float(cum_avg[-1]), 2)
    car_pct = round((float(closes[-1]) / car_val - 1.0) * 100.0, 2) if car_val > 0 else np.nan

    up_days = 0
    for i in range(car_days - 1, 0, -1):
        if cum_avg[i] > cum_avg[i - 1]:
            up_days += 1
        else:
            break

    if car_days >= 10 and up_days >= 9:
        car_sig = "BUY"
    elif car_days >= 4 and up_days >= 3 and closes[-1] > cum_avg[-1]:
        car_sig = "WATCH"
    else:
        car_sig = "AVOID / HOLD"

    return high_date, car_val, car_pct, car_days, up_days, car_sig

def _pair_cross(fast_arr, slow_arr, lookback=30):
    n = len(fast_arr)
    state = "BULL" if fast_arr[-1] > slow_arr[-1] else "BEAR"
    cross_dir, cross_ago = "", ""
    start_k = max(1, n - lookback)
    if state == "BULL":
        for k in range(n - 1, start_k - 1, -1):
            if fast_arr[k] > slow_arr[k] and fast_arr[k - 1] <= slow_arr[k - 1]:
                cross_dir, cross_ago = "UP", n - 1 - k
                break
    else:
        for k in range(n - 1, start_k - 1, -1):
            if fast_arr[k] < slow_arr[k] and fast_arr[k - 1] >= slow_arr[k - 1]:
                cross_dir, cross_ago = "DN", n - 1 - k
                break
    return state, cross_dir, cross_ago

def calc_ema_crossovers(closes):
    """Computes 50x200 (Golden/Death), 100x200, and 50x100 EMA crossovers + full EMA stack."""
    closes = np.asarray(closes, dtype=float).ravel()
    n = len(closes)
    s_c = pd.Series(closes)
    e20 = s_c.ewm(span=20, adjust=False).mean().to_numpy()
    e50 = s_c.ewm(span=50, adjust=False).mean().to_numpy()
    e100 = s_c.ewm(span=100, adjust=False).mean().to_numpy()
    e200 = s_c.ewm(span=200, adjust=False).mean().to_numpy()

    res = {
        "EMA50_200": "", "EMA50_200X": "", "EMA50_200Ago": "",
        "EMA100_200": "", "EMA100_200X": "", "EMA100_200Ago": "",
        "EMA50_100": "", "EMA50_100X": "", "EMA50_100Ago": "",
        "EMA_Stack": "",
    }
    if n >= 105:
        st, xd, xa = _pair_cross(e50, e100, lookback=30)
        res["EMA50_100"], res["EMA50_100X"], res["EMA50_100Ago"] = st, xd, xa
    if n >= 205:
        st, xd, xa = _pair_cross(e50, e200, lookback=30)
        res["EMA50_200"], res["EMA50_200X"], res["EMA50_200Ago"] = st, xd, xa
        st2, xd2, xa2 = _pair_cross(e100, e200, lookback=30)
        res["EMA100_200"], res["EMA100_200X"], res["EMA100_200Ago"] = st2, xd2, xa2

        c_now = float(closes[-1])
        if c_now > e20[-1] > e50[-1] > e100[-1] > e200[-1]:
            res["EMA_Stack"] = "FULL BULL"
        elif c_now > e50[-1] > e200[-1]:
            res["EMA_Stack"] = "BULL"
        elif c_now < e20[-1] < e50[-1] < e100[-1] < e200[-1]:
            res["EMA_Stack"] = "FULL BEAR"
        else:
            res["EMA_Stack"] = "MIXED"
    return res

def pct_ret(closes, bars):
    closes = np.asarray(closes, dtype=float).ravel()
    if len(closes) <= bars or closes[-1 - bars] <= 0:
        return np.nan
    return round((float(closes[-1]) / float(closes[-1 - bars]) - 1.0) * 100.0, 2)

def extract_ticker_df(data, tk):
    if not isinstance(data.columns, pd.MultiIndex):
        return data
    lvl0 = data.columns.get_level_values(0)
    lvl1 = data.columns.get_level_values(1)
    if tk in lvl0:
        return data[tk]
    if tk in lvl1:
        return data.xs(tk, axis=1, level=1)
    return None

def main():
    ind_map, cap_map, n500_set = get_sector_and_cap_maps()
    bhav_syms, deliv_map = fetch_nse_bhavcopy()
    tickers = get_all_universe(ind_map, bhav_syms, n500_set)

    bench_row = None
    try:
        bdf = yf.download("^CRSLDX", period="18mo", interval="1d", auto_adjust=True, progress=False)
        if bdf is None or bdf.empty:
            bdf = yf.download("^NSEI", period="18mo", interval="1d", auto_adjust=True, progress=False)
        if bdf is not None and not bdf.empty:
            bc = np.asarray(bdf["Close"].dropna(), dtype=float).ravel()
            bench_row = {"Symbol": "NIFTY 500", "Industry": "Benchmark", "Cap": "", "N500": "", "Price": round(float(bc[-1]), 2), "1W": pct_ret(bc, 5), "1M": pct_ret(bc, 21), "3M": pct_ret(bc, 63), "6M": pct_ret(bc, 126)}
    except Exception as e:
        print("Benchmark warning:", e)

    CHUNK = 150
    raw_records = []
    for start in range(0, len(tickers), CHUNK):
        batch = tickers[start : start + CHUNK]
        print(f"Downloading batch {start + 1}..{min(start + CHUNK, len(tickers))} of {len(tickers)}")
        try:
            data = yf.download(batch, period="18mo", interval="1d", group_by="ticker", auto_adjust=True, threads=True, progress=False)
        except Exception as e:
            print("Batch error:", e)
            continue
        if data is None or data.empty:
            continue

        for tk in batch:
            try:
                sub = extract_ticker_df(data, tk)
                if sub is None or sub.empty or "Close" not in sub.columns:
                    continue
                sub = sub.dropna(subset=["Close"])
                if len(sub) < 60:
                    continue
                sub = sub.copy()
                sub.index = pd.to_datetime(sub.index)
                if sub.index.tz is not None:
                    sub.index = sub.index.tz_localize(None)

                c_raw = np.asarray(sub["Close"], dtype=float).ravel()
                jumps = np.where(np.abs(np.diff(c_raw) / np.maximum(c_raw[:-1], 1e-6)) > 0.45)[0]
                if len(jumps) > 0:
                    sub = sub.iloc[int(jumps[-1]) + 1 :]
                if len(sub) < 35:
                    continue

                closes = np.asarray(sub["Close"], dtype=float).ravel()
                opens = np.asarray(sub["Open"], dtype=float).ravel()
                highs = np.asarray(sub["High"], dtype=float).ravel()
                lows = np.asarray(sub["Low"], dtype=float).ravel()
                vols = np.asarray(sub["Volume"].fillna(0), dtype=float).ravel()
                if np.mean(vols[-20:]) < 100 or closes[-1] <= 0:
                    continue

                sym_clean = tk[:-3] if tk.endswith(".NS") else tk
                r1w, r1m, r3m, r6m = pct_ret(closes, 5), pct_ret(closes, 21), pct_ret(closes, 63), pct_ret(closes, 126)
                if np.isnan(r1m):
                    continue

                w_sub = sub.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
                w_closes = np.asarray(w_sub["Close"], dtype=float).ravel()
                w_highs = np.asarray(w_sub["High"], dtype=float).ravel()
                w_lows = np.asarray(w_sub["Low"], dtype=float).ravel()
                w_vols = np.asarray(w_sub["Volume"].fillna(0), dtype=float).ravel()
                m_closes = np.asarray(sub["Close"].groupby(sub.index.to_period("M")).last().dropna(), dtype=float).ravel()

                d_sig, d_fresh, d_tago, d_xdir, d_xago, d_mid, d_up, d_lo = analyze_mkr(closes)
                w_sig, w_fresh, w_tago, w_xdir, w_xago, _, _, _ = analyze_mkr(w_closes)

                hm_d, hm_dtag, hm_dago, hm_ddiv, hm_score = calc_hilega_milega(closes, highs, lows, vols)
                hm_w, hm_wtag, hm_wago, hm_wdiv, _ = calc_hilega_milega(w_closes, w_highs, w_lows, w_vols)

                s_c = pd.Series(closes)
                e20 = float(s_c.ewm(span=20, adjust=False).mean().iloc[-1])
                e50 = float(s_c.ewm(span=50, adjust=False).mean().iloc[-1])
                e100 = float(s_c.ewm(span=100, adjust=False).mean().iloc[-1])
                e200 = float(s_c.ewm(span=200, adjust=False).mean().iloc[-1])
                c_now = float(closes[-1])

                rsi_d, rsi_w, rsi_m = calc_rsi(closes, 14), calc_rsi(w_closes, 14), calc_rsi(m_closes, 14)
                sd, sd_ago, sd_bo, sd_tsl = calc_sahil(closes, highs, lows)
                sw, sw_ago, sw_bo, sw_tsl = calc_sahil(w_closes, w_highs, w_lows)
                vcp_flag, vcp_tight = calc_vcp(closes, highs, lows, vols)
                e100_x, e100_ago, vol_ratio = calc_ema100_cross(closes, vols, rsi_d)
                pp_flag, pp_ema = calc_pocket_pivot_20_50(opens, closes, highs, lows, vols)
                car_hdate, car_val, car_pct, car_days, car_up, car_sig = calc_car(closes, highs, sub.index)
                emax = calc_ema_crossovers(closes)

                dp = deliv_map.get(sym_clean, "")
                d_high = "Y" if (dp != "" and dp >= 55.0) else ""
                avg_turnover = float(np.mean(closes[-20:] * vols[-20:]))
                ind_val = ind_map.get(sym_clean, "Others")
                if sym_clean in KNOWN_ETFS:
                    ind_val = "ETF"

                raw_records.append({
                    "Symbol": sym_clean, "Industry": ind_val, "Cap": cap_map.get(sym_clean, ""),
                    "N500": "Y" if (sym_clean in n500_set and ind_val != "ETF") else "N",
                    "_turnover": avg_turnover,
                    "_rs_raw": (0.4 * (r3m if not np.isnan(r3m) else r1m) + 0.3 * r1m + 0.3 * (r6m if not np.isnan(r6m) else r1m)),
                    "_r3m": r3m if not np.isnan(r3m) else r1m, "_r1m": r1m,
                    "Price": round(c_now, 2), "1W": r1w, "1M": r1m, "3M": r3m, "6M": r6m,
                    "Daily": d_sig, "Weekly": w_sig, "DFresh": d_fresh, "WFresh": w_fresh,
                    "DTurnAgo": d_tago, "WTurnAgo": w_tago, "DCross": d_xdir, "DCrossAgo": d_xago,
                    "WCross": w_xdir, "WCrossAgo": w_xago,
                    "EMA20": "Above" if c_now > e20 else "Below", "EMA50": "Above" if c_now > e50 else "Below",
                    "EMA100": "Above" if c_now > e100 else "Below", "EMA200": "Above" if c_now > e200 else "Below",
                    "DelivPct": dp, "DelivHigh": d_high,
                    "RSI_D": rsi_d, "RSI_W": rsi_w, "RSI_M": rsi_m,
                    "DConfirmed": "Y" if (d_sig == "BUY" and c_now > d_mid) else "N",
                    "WConfirmed": "Y" if (w_sig == "BUY") else "N",
                    "DLine": d_mid, "DUpper": d_up, "DLower": d_lo,
                    "SahilD": sd, "SahilDAgo": sd_ago, "SahilD_BO": sd_bo, "SahilD_TSL": sd_tsl,
                    "SahilW": sw, "SahilWAgo": sw_ago, "SahilW_BO": sw_bo, "SahilW_TSL": sw_tsl,
                    "VCP": vcp_flag, "VCP_Tight": vcp_tight,
                    "EMA100Cross": e100_x, "EMA100Ago": e100_ago, "VolRatio": vol_ratio,
                    "PocketPivot": pp_flag, "PP_EMA": pp_ema,
                    "HM_D": hm_d, "HM_DTag": hm_dtag, "HM_DAgo": hm_dago, "HM_DDiv": hm_ddiv, "HM_Score": hm_score,
                    "HM_W": hm_w, "HM_WTag": hm_wtag, "HM_WAgo": hm_wago, "HM_WDiv": hm_wdiv,
                    "CAR_HighDate": car_hdate, "CAR_Val": car_val, "CAR_Pct": car_pct,
                    "CAR_Days": car_days, "CAR_UpDays": car_up, "CAR_Sig": car_sig,
                    "CAR_List": "Y" if sym_clean in CAR_LIST else "N",
                    "EMA50_200": emax["EMA50_200"], "EMA50_200X": emax["EMA50_200X"], "EMA50_200Ago": emax["EMA50_200Ago"],
                    "EMA100_200": emax["EMA100_200"], "EMA100_200X": emax["EMA100_200X"], "EMA100_200Ago": emax["EMA100_200Ago"],
                    "EMA50_100": emax["EMA50_100"], "EMA50_100X": emax["EMA50_100X"], "EMA50_100Ago": emax["EMA50_100Ago"],
                    "EMA_Stack": emax["EMA_Stack"],
                })
            except Exception:
                continue

    if not raw_records:
        raise RuntimeError("No stock data fetched!")

    df_out = pd.DataFrame(raw_records).sort_values("_turnover", ascending=False).reset_index(drop=True)
    need_n500_fallback = (len(df_out) > 600 and (df_out["N500"] == "Y").sum() < 200)
    eq_rank = 0
    for idx, row in df_out.iterrows():
        if not row["Cap"]:
            df_out.at[idx, "Cap"] = "Large" if idx < 100 else ("Mid" if idx < 250 else ("Small" if idx < 500 else "Micro"))
        if need_n500_fallback and row["Industry"] != "ETF":
            if eq_rank < 500:
                df_out.at[idx, "N500"] = "Y"
            eq_rank += 1

    b_3m = bench_row["3M"] if (bench_row and pd.notna(bench_row["3M"])) else float(df_out["_r3m"].median())
    b_1m = bench_row["1M"] if (bench_row and pd.notna(bench_row["1M"])) else float(df_out["_r1m"].median())
    df_out["RS_Rank"] = (df_out["_rs_raw"].rank(pct=True) * 98 + 1).round().astype(int).clip(1, 99)
    df_out["RSPos"] = np.where(df_out["_r3m"] > b_3m, "Y", "N")
    df_out["RSState"] = np.where((df_out["_r1m"] > b_1m) & (df_out["_r1m"] > (df_out["_r3m"] / 3.0)), "Rising", "Flat")

    cols = [
        "Symbol", "Industry", "Cap", "N500", "Price", "1W", "1M", "3M", "6M",
        "Daily", "Weekly", "DFresh", "WFresh", "DTurnAgo", "WTurnAgo",
        "DCross", "DCrossAgo", "WCross", "WCrossAgo",
        "EMA20", "EMA50", "EMA100", "EMA200",
        "RSState", "RSPos", "RS_Rank", "DelivPct", "DelivHigh",
        "RSI_D", "RSI_W", "RSI_M", "DConfirmed", "WConfirmed",
        "DLine", "DUpper", "DLower",
        "SahilD", "SahilDAgo", "SahilD_BO", "SahilD_TSL",
        "SahilW", "SahilWAgo", "SahilW_BO", "SahilW_TSL",
        "VCP", "VCP_Tight", "EMA100Cross", "EMA100Ago", "VolRatio",
        "PocketPivot", "PP_EMA",
        "HM_D", "HM_DTag", "HM_DAgo", "HM_DDiv", "HM_Score",
        "HM_W", "HM_WTag", "HM_WAgo", "HM_WDiv",
        "CAR_HighDate", "CAR_Val", "CAR_Pct", "CAR_Days", "CAR_UpDays", "CAR_Sig", "CAR_List",
        "EMA50_200", "EMA50_200X", "EMA50_200Ago",
        "EMA100_200", "EMA100_200X", "EMA100_200Ago",
        "EMA50_100", "EMA50_100X", "EMA50_100Ago", "EMA_Stack"
    ]

    final_df = df_out[cols]
    if bench_row:
        final_df = pd.concat([pd.DataFrame([{c: bench_row.get(c, "") for c in cols}]), final_df], ignore_index=True)

    final_df.to_csv("flow.csv", index=False)
    print(f"Saved flow.csv successfully with {len(final_df)} rows!")

if __name__ == "__main__":
    main()
