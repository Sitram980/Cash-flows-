import os
import io
import time
import json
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

def canon_ind(val):
    s = str(val or "").strip()
    if not s or s.lower() == "nan":
        return "Others"
    clean = s.replace(",", "")
    for k, v in CANON_MAP.items():
        if k.replace(",", "").lower() == clean.lower():
            return v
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
    ind_map = {}
    cap_map = {}

    if os.path.exists("flow.csv"):
        try:
            old = pd.read_csv("flow.csv")
            for _, row in old.iterrows():
                sym = str(row.get("Symbol", "")).strip().upper()
                ind = str(row.get("Industry", "")).strip()
                cp = str(row.get("Cap", "")).strip()
                if sym and ind and ind.lower() != "nan" and ind != "Others":
                    ind_map[sym] = canon_ind(ind)
                if sym and cp and cp.lower() != "nan":
                    cap_map[sym] = cp
        except Exception:
            pass

    idx_sources = [
        ("https://www.niftyindices.com/IndexConstituent/ind_nifty100list.csv", "Large"),
        ("https://www.niftyindices.com/IndexConstituent/ind_niftymidcap150list.csv", "Mid"),
        ("https://www.niftyindices.com/IndexConstituent/ind_niftysmallcap250list.csv", "Small"),
        ("https://www.niftyindices.com/IndexConstituent/ind_niftymicrocap250_list.csv", "Micro"),
        ("https://www.niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv", None),
        ("https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv", None),
    ]
    for url, cap_label in idx_sources:
        try:
            txt = fetch_text(url, timeout=15)
            df = pd.read_csv(io.StringIO(txt))
            df.columns = [c.strip() for c in df.columns]
            if "Symbol" in df.columns:
                for _, row in df.iterrows():
                    sym = str(row["Symbol"]).strip().upper()
                    if not sym or sym == "NAN":
                        continue
                    if "Industry" in df.columns:
                        ind = canon_ind(row["Industry"])
                        if ind != "Others":
                            ind_map[sym] = ind
                    if cap_label and sym not in cap_map:
                        cap_map[sym] = cap_label
        except Exception:
            continue

    return ind_map, cap_map

def fetch_nse_bhavcopy():
    """Fetch latest NSE full bhavcopy for real Delivery % and active EQ/BE symbol list."""
    deliv_map = {}
    bhav_syms = []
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
                    print(f"Loaded NSE Bhavcopy ({ds}): {len(bhav_syms)} stocks, {len(deliv_map)} delivery records")
                    break
        except Exception:
            continue
    return bhav_syms, deliv_map

def fetch_bse_exclusive_tickers(nse_syms, ind_map):
    """Fetch BSE-exclusive active equities (not already listed on NSE) + extra_symbols.txt."""
    bse_tickers = set()
    bse_headers = {
        "User-Agent": HEADERS["User-Agent"],
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.bseindia.com/",
        "Origin": "https://www.bseindia.com",
    }
    try:
        url = "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?Group=&Scripcode=&industry=&segment=Equity&status=Active"
        r = requests.get(url, headers=bse_headers, timeout=20)
        if r.status_code == 200:
            items = r.json()
            for it in items:
                scrip_cd = str(it.get("SCRIP_CD", "")).strip()
                scrip_id = str(it.get("scrip_id", "")).strip().upper()
                grp = str(it.get("GROUP", "")).strip().upper()
                if scrip_cd.isdigit() and grp in ("A", "B", "T", "X", "XT"):
                    if scrip_id and scrip_id in nse_syms:
                        continue
                    tk = f"{scrip_cd}.BO"
                    bse_tickers.add(tk)
                    ind_raw = it.get("INDUSTRY", "")
                    if ind_raw and tk not in ind_map:
                        ind_map[tk] = canon_ind(ind_raw)
            print(f"BSE-exclusive active equities collected: {len(bse_tickers)}")
    except Exception as e:
        print(f"BSE API fallback used: {e}")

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

    return sorted(bse_tickers)

def get_all_universe(ind_map, bhav_syms):
    """Combine all NSE EQ/BE stocks (2200+) + BSE-exclusive stocks."""
    nse_syms = set(ind_map.keys()) | set(bhav_syms)

    try:
        txt = fetch_text("https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv", timeout=20)
        df = pd.read_csv(io.StringIO(txt))
        df.columns = [c.strip() for c in df.columns]
        if "SYMBOL" in df.columns:
            if "SERIES" in df.columns:
                df = df[df["SERIES"].astype(str).str.strip().isin(["EQ", "BE"])]
            for s in df["SYMBOL"].dropna().astype(str):
                sym = s.strip().upper()
                if sym and sym.isalnum():
                    nse_syms.add(sym)
        print(f"Total NSE equity symbols collected: {len(nse_syms)}")
    except Exception as e:
        print(f"EQUITY_L fallback used ({len(nse_syms)} symbols): {e}")

    bse_tickers = fetch_bse_exclusive_tickers(nse_syms, ind_map)
    clean_nse = sorted([s for s in nse_syms if s and not s.startswith("NIFTY") and not s.endswith(".BO") and len(s) <= 20])
    tickers = [f"{s}.NS" for s in clean_nse] + bse_tickers
    print(f"Combined NSE ({len(clean_nse)}) + BSE ({len(bse_tickers)}) = {len(tickers)} tickers")
    return tickers

# --- EXACT PRESERVED MKR SETTING: Causal Gaussian (h=14.0, Non-repainting) ---
def kernel_reg(prices, h=14.0, r=8.0):
    y = np.asarray(prices, dtype=float)[-120:]
    n = len(y)
    lags = np.arange(n, dtype=float) / 14.0
    weights = np.exp(-0.5 * (lags ** 2))
    out = np.empty(n, dtype=float)
    for i in range(n):
        w = weights[:i + 1]
        out[i] = np.dot(w, y[i::-1]) / np.sum(w)
    return out

def analyze_mkr(closes):
    if len(closes) < 30:
        return "SELL", "", "", "", "", np.nan, np.nan, np.nan
    line = kernel_reg(closes, h=14.0)
    slope_now = line[-1] - line[-2]
    sig = "BUY" if slope_now >= 0 else "SELL"

    turn_ago = 0
    for k in range(len(line) - 2, 0, -1):
        s_prev = line[k] - line[k - 1]
        if (sig == "BUY" and s_prev < 0) or (sig == "SELL" and s_prev >= 0):
            break
        turn_ago += 1

    cross_dir = ""
    cross_ago = ""
    for k in range(len(closes) - 1, max(0, len(closes) - 15), -1):
        if closes[k] > line[k] and closes[k - 1] <= line[k - 1]:
            cross_dir = "UP"
            cross_ago = len(closes) - 1 - k
            break
        if closes[k] < line[k] and closes[k - 1] >= line[k - 1]:
            cross_dir = "DN"
            cross_ago = len(closes) - 1 - k
            break

    fresh = "Y" if (turn_ago <= 2 or (cross_ago != "" and cross_ago <= 2)) else ""
    resid = closes[-30:] - line[-30:]
    std = float(np.std(resid)) if len(resid) >= 5 else 0.0
    mid = round(float(line[-1]), 2)
    upper = round(mid + 2.0 * std, 2)
    lower = round(max(0.0, mid - 2.0 * std), 2)
    return sig, fresh, turn_ago, cross_dir, cross_ago, mid, upper, lower

def calc_rsi(series, period=14):
    if len(series) < period + 2:
        return np.nan
    delta = pd.Series(series).diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
                    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return round(float(val), 1) if pd.notna(val) else np.nan

def calc_sahil(closes, highs, lows):
    """55-bar high breakout / 20-bar low trailing exit."""
    if len(closes) < 60:
        return "", "", "", ""
    state = ""
    last_change = 999
    bo_lvl = ""
    tsl_lvl = ""
    for i in range(55, len(closes)):
        hh55 = float(np.max(highs[i - 55 : i]))
        ll20 = float(np.min(lows[i - 20 : i]))
        c = float(closes[i])
        if c > hh55:
            if state != "BUY":
                state = "BUY"
                last_change = len(closes) - 1 - i
            bo_lvl = round(hh55, 2)
            tsl_lvl = round(ll20, 2)
        elif c < ll20:
            if state != "SELL":
                state = "SELL"
                last_change = len(closes) - 1 - i
            tsl_lvl = round(ll20, 2)
        else:
            if state == "BUY":
                tsl_lvl = round(ll20, 2)
    return state, (last_change if last_change < 999 else ""), bo_lvl, tsl_lvl

def calc_vcp(closes, highs, lows, vols):
    """Minervini-style VCP: Stage-2 uptrend + progressive range contraction + volume dry-up."""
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

    v5 = float(np.mean(vols[-5:]))
    v20 = float(np.mean(vols[-20:]))
    if v20 <= 0:
        return "N", ""

    if r3 <= 0.08 and r3 < r2 and r2 <= r1 * 1.05 and v5 <= v20 * 1.05:
        return "Y", f"{r3 * 100:.1f}%"
    return "N", ""

def calc_ema100_cross(closes, vols, rsi_d):
    """Price cross above 100 EMA with High Volume (>=1.5x 20d avg) and RSI > 50."""
    if len(closes) < 105:
        return "", "", ""
    s_close = pd.Series(closes)
    ema100 = s_close.ewm(span=100, adjust=False).mean().to_numpy()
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
    """Pocket Pivot (today vol > max down-day vol of prior 10 days) breaking out on 20/50 EMA."""
    if len(closes) < 55:
        return "N", ""
    c_now = float(closes[-1])
    c_prev = float(closes[-2])
    o_now = float(opens[-1])
    v_now = float(vols[-1])

    if not (c_now > c_prev and c_now >= o_now):
        return "N", ""

    down_vols = [float(vols[i]) for i in range(len(closes) - 11, len(closes) - 1) if closes[i] < closes[i - 1]]
    if not down_vols:
        return "N", ""
    max_down_vol = max(down_vols)
    avg_vol20 = float(np.mean(vols[-21:-1]))

    if not (v_now > max_down_vol and v_now > avg_vol20):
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

def pct_ret(closes, bars):
    if len(closes) <= bars or closes[-1 - bars] <= 0:
        return np.nan
    return round((float(closes[-1]) / float(closes[-1 - bars]) - 1.0) * 100.0, 2)

def main():
    ind_map, cap_map = get_sector_and_cap_maps()
    bhav_syms, deliv_map = fetch_nse_bhavcopy()
    tickers = get_all_universe(ind_map, bhav_syms)

    bench_row = None
    try:
        bdf = yf.download("^CRSLDX", period="18mo", interval="1d", auto_adjust=True, progress=False)
        if bdf is None or bdf.empty:
            bdf = yf.download("^NSEI", period="18mo", interval="1d", auto_adjust=True, progress=False)
        if bdf is not None and not bdf.empty:
            bc = bdf["Close"].squeeze().dropna().to_numpy(dtype=float)
            bench_row = {
                "Symbol": "NIFTY 500", "Industry": "Benchmark", "Cap": "",
                "Price": round(float(bc[-1]), 2),
                "1W": pct_ret(bc, 5), "1M": pct_ret(bc, 21),
                "3M": pct_ret(bc, 63), "6M": pct_ret(bc, 126),
            }
    except Exception as e:
        print("Benchmark fetch warning:", e)

    CHUNK = 250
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

        is_multi = isinstance(data.columns, pd.MultiIndex)
        for tk in batch:
            try:
                sub = data[tk] if is_multi else data
                sub = sub.dropna(subset=["Close"])
                if len(sub) < 60:
                    continue
                closes = sub["Close"].to_numpy(dtype=float)
                opens = sub["Open"].to_numpy(dtype=float)
                highs = sub["High"].to_numpy(dtype=float)
                lows = sub["Low"].to_numpy(dtype=float)
                vols = sub["Volume"].fillna(0).to_numpy(dtype=float)

                if np.mean(vols[-20:]) < 100 or closes[-1] <= 0:
                    continue

                sym_clean = tk[:-3] if tk.endswith(".NS") else tk
                r1w = pct_ret(closes, 5)
                r1m = pct_ret(closes, 21)
                r3m = pct_ret(closes, 63)
                r6m = pct_ret(closes, 126)
                if np.isnan(r1m):
                    continue

                w_sub = sub.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
                w_closes = w_sub["Close"].to_numpy(dtype=float)
                w_highs = w_sub["High"].to_numpy(dtype=float)
                w_lows = w_sub["Low"].to_numpy(dtype=float)
                m_closes = sub["Close"].resample("ME").last().dropna().to_numpy(dtype=float)

                d_sig, d_fresh, d_tago, d_xdir, d_xago, d_mid, d_up, d_lo = analyze_mkr(closes)
                w_sig, w_fresh, w_tago, w_xdir, w_xago, _, _, _ = analyze_mkr(w_closes)

                s_c = pd.Series(closes)
                e20 = float(s_c.ewm(span=20, adjust=False).mean().iloc[-1])
                e50 = float(s_c.ewm(span=50, adjust=False).mean().iloc[-1])
                e100 = float(s_c.ewm(span=100, adjust=False).mean().iloc[-1])
                e200 = float(s_c.ewm(span=200, adjust=False).mean().iloc[-1])
                c_now = float(closes[-1])

                rsi_d = calc_rsi(closes, 14)
                rsi_w = calc_rsi(w_closes, 14)
                rsi_m = calc_rsi(m_closes, 14)

                sd, sd_ago, sd_bo, sd_tsl = calc_sahil(closes, highs, lows)
                sw, sw_ago, sw_bo, sw_tsl = calc_sahil(w_closes, w_highs, w_lows)

                vcp_flag, vcp_tight = calc_vcp(closes, highs, lows, vols)
                e100_x, e100_ago, vol_ratio = calc_ema100_cross(closes, vols, rsi_d)
                pp_flag, pp_ema = calc_pocket_pivot_20_50(opens, closes, highs, lows, vols)

                dp = deliv_map.get(sym_clean, "")
                d_high = "Y" if (dp != "" and dp >= 55.0) else ""
                avg_turnover = float(np.mean(closes[-20:] * vols[-20:]))

                raw_records.append({
                    "Symbol": sym_clean,
                    "Industry": ind_map.get(sym_clean, "Others"),
                    "Cap": cap_map.get(sym_clean, ""),
                    "_turnover": avg_turnover,
                    "_rs_raw": (0.4 * (r3m if not np.isnan(r3m) else r1m) + 0.3 * r1m + 0.3 * (r6m if not np.isnan(r6m) else r1m)),
                    "_r3m": r3m if not np.isnan(r3m) else r1m,
                    "_r1m": r1m,
                    "Price": round(c_now, 2),
                    "1W": r1w, "1M": r1m, "3M": r3m, "6M": r6m,
                    "Daily": d_sig, "Weekly": w_sig,
                    "DFresh": d_fresh, "WFresh": w_fresh,
                    "DTurnAgo": d_tago, "WTurnAgo": w_tago,
                    "DCross": d_xdir, "DCrossAgo": d_xago,
                    "WCross": w_xdir, "WCrossAgo": w_xago,
                    "EMA20": "Above" if c_now > e20 else "Below",
                    "EMA50": "Above" if c_now > e50 else "Below",
                    "EMA100": "Above" if c_now > e100 else "Below",
                    "EMA200": "Above" if c_now > e200 else "Below",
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
                })
            except Exception:
                continue

    if not raw_records:
        raise RuntimeError("No stock data fetched!")

    df_out = pd.DataFrame(raw_records)
    df_out = df_out.sort_values("_turnover", ascending=False).reset_index(drop=True)
    for idx, row in df_out.iterrows():
        if not row["Cap"]:
            if idx < 100:
                df_out.at[idx, "Cap"] = "Large"
            elif idx < 250:
                df_out.at[idx, "Cap"] = "Mid"
            elif idx < 500:
                df_out.at[idx, "Cap"] = "Small"
            else:
                df_out.at[idx, "Cap"] = "Micro"

    b_3m = bench_row["3M"] if (bench_row and pd.notna(bench_row["3M"])) else float(df_out["_r3m"].median())
    b_1m = bench_row["1M"] if (bench_row and pd.notna(bench_row["1M"])) else float(df_out["_r1m"].median())
    df_out["RS_Rank"] = (df_out["_rs_raw"].rank(pct=True) * 98 + 1).round().astype(int).clip(1, 99)
    df_out["RSPos"] = np.where(df_out["_r3m"] > b_3m, "Y", "N")
    df_out["RSState"] = np.where((df_out["_r1m"] > b_1m) & (df_out["_r1m"] > (df_out["_r3m"] / 3.0)), "Rising", "Flat")

    cols = [
        "Symbol", "Industry", "Cap", "Price", "1W", "1M", "3M", "6M",
        "Daily", "Weekly", "DFresh", "WFresh", "DTurnAgo", "WTurnAgo",
        "DCross", "DCrossAgo", "WCross", "WCrossAgo",
        "EMA20", "EMA50", "EMA100", "EMA200",
        "RSState", "RSPos", "RS_Rank", "DelivPct", "DelivHigh",
        "RSI_D", "RSI_W", "RSI_M", "DConfirmed", "WConfirmed",
        "DLine", "DUpper", "DLower",
        "SahilD", "SahilDAgo", "SahilD_BO", "SahilD_TSL",
        "SahilW", "SahilWAgo", "SahilW_BO", "SahilW_TSL",
        "VCP", "VCP_Tight", "EMA100Cross", "EMA100Ago", "VolRatio",
        "PocketPivot", "PP_EMA"
    ]

    final_df = df_out[cols]
    if bench_row:
        b_full = {c: bench_row.get(c, "") for c in cols}
        final_df = pd.concat([pd.DataFrame([b_full]), final_df], ignore_index=True)

    final_df.to_csv("flow.csv", index=False)
    print(f"Saved flow.csv successfully with {len(final_df)} rows!")

if __name__ == "__main__":
    main()
                
