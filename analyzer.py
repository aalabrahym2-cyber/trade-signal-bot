import numpy as np
import pandas as pd
import yfinance as yf
from config import PAIRS, DEFAULT_PAYOUT


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def fetch_candles(symbol: str, interval: str = "5m", period: str = "5d") -> pd.DataFrame:
    df = yf.download(symbol, interval=interval, period=period, progress=False, auto_adjust=True)
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower).dropna(subset=["open", "high", "low", "close"])
    return df


def analyze_pair(pair_name: str, payout: float = DEFAULT_PAYOUT) -> dict:
    symbol = PAIRS.get(pair_name)
    if not symbol:
        return {"pair": pair_name, "signal": "WAIT", "reason": "زوج غير مدعوم"}

    df = fetch_candles(symbol)
    if len(df) < 50:
        return {"pair": pair_name, "signal": "WAIT", "reason": "بيانات غير كافية"}

    close = df["close"]
    ema_fast = close.ewm(span=9, adjust=False).mean()
    ema_slow = close.ewm(span=21, adjust=False).mean()
    rsi = compute_rsi(close, 14)

    last_close = float(close.iloc[-1])
    last_fast = float(ema_fast.iloc[-1])
    last_slow = float(ema_slow.iloc[-1])
    last_rsi = float(rsi.iloc[-1]) if not np.isnan(rsi.iloc[-1]) else 50.0

    # اختبار تاريخي سريع لآخر 30 شمعة على نفس الفكرة
    wins = 0
    total = 0
    for i in range(len(df) - 35, len(df) - 1):
        f_i = float(ema_fast.iloc[i])
        s_i = float(ema_slow.iloc[i])
        r_i = float(rsi.iloc[i]) if not np.isnan(rsi.iloc[i]) else 50.0
        next_close = float(close.iloc[i + 1])
        curr_close = float(close.iloc[i])

        if f_i > s_i and r_i < 68:
            total += 1
            if next_close > curr_close:
                wins += 1
        elif f_i < s_i and r_i > 32:
            total += 1
            if next_close < curr_close:
                wins += 1

    win_rate = (wins / total * 100) if total > 0 else 55.0

    if last_fast > last_slow and last_rsi < 70:
        signal = "CALL"
    elif last_fast < last_slow and last_rsi > 30:
        signal = "PUT"
    else:
        signal = "WAIT"

    return {
        "pair": pair_name,
        "signal": signal,
        "expiry": "5m",
        "rsi": round(last_rsi, 1),
        "win_rate": round(win_rate, 1),
        "payout": payout,
        "price": round(last_close, 5),
    }


def scan_all_pairs(payouts: dict) -> list:
    results = []
    for pair in PAIRS:
        payout = payouts.get(pair, DEFAULT_PAYOUT)
        results.append(analyze_pair(pair, payout))
    return results
