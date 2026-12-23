"""Demo 範例資料：沒有設定任何金鑰時，讓展示者不用設定就能看到完整圖表動線。

所有範例商品名稱都以「範例・」開頭，範例股價為固定種子產生的模擬走勢，
不會與真實追蹤資料混淆，也不會觸發 Email 通知。
"""
import random
from datetime import date, timedelta

# 範例商品：(名稱, 目標價, 近 14 天價格走勢)
DEMO_PRODUCTS = [
    ("範例・無線耳機", 3500,
     [4290, 4250, 4190, 4190, 4090, 4050, 3990, 3890, 3850, 3790, 3690, 3590, 3490, 3390]),
    ("範例・機械鍵盤", 2800,
     [3290, 3290, 3250, 3190, 3190, 3150, 3090, 3090, 3050, 3090, 3050, 2990, 2990, 2990]),
    ("範例・智慧手錶", 8000,
     [8990, 8890, 8890, 8790, 8690, 8590, 8490, 8390, 8290, 8190, 8090, 7990, 7940, 7890]),
]

# 範例股票：代號 -> 起始價（走勢由固定種子產生，每次啟動結果一致）
DEMO_STOCKS = {"2330.TW": 980.0, "AAPL": 210.0, "0050.TW": 185.0}


def demo_product_rows():
    """回傳首頁要顯示的範例商品列（目前價取走勢最後一點）。"""
    rows = []
    for name, target, prices in DEMO_PRODUCTS:
        rows.append({
            "name": name,
            "price": prices[-1],
            "target": target,
            "change": prices[-1] - prices[-2],
            "demo": True,
        })
    return rows


def seed_demo_history(save_with_time, exists):
    """把範例商品 14 天走勢寫進 SQLite（已存在就跳過，可重複呼叫）。

    save_with_time(name, price, time_str)、exists(name) -> bool 由 db.py 提供，
    避免 demo_data 直接依賴資料庫實作。
    """
    today = date.today()
    for name, _target, prices in DEMO_PRODUCTS:
        if exists(name):
            continue
        for i, price in enumerate(prices):
            day = today - timedelta(days=len(prices) - 1 - i)
            save_with_time(name, price, f"{day.isoformat()} 09:00:00")


def demo_stock_series(symbol, days=260):
    """產生範例股票日收盤價走勢：[{time, price}, ...]，固定種子、結果可重現。

    永遠先產生完整 520 天再取最後 days 天，確保清單/走勢圖/AI 分析
    看到的「目前價」一致，不會因查詢區間不同而跳價。
    """
    symbol = symbol.upper()
    base = DEMO_STOCKS.get(symbol, 100.0)
    rng = random.Random(f"demo-{symbol}")
    price = base
    points = []
    day = date.today()
    # 由新到舊收集交易日（跳過週末），再反轉成時間順序
    while len(points) < 520:
        if day.weekday() < 5:
            points.append(day)
        day -= timedelta(days=1)
    points.reverse()
    series = []
    for d in points:
        # 隨機漲跌 + 均值回歸，避免 520 天走勢漂移離起始價太遠、不像真實量級
        price = max(1.0, price * (1 + rng.uniform(-0.018, 0.021)))
        price += (base - price) * 0.01
        series.append({"time": d.isoformat(), "price": round(price, 2)})
    return series[-days:]


def demo_stock_list():
    """範例股票清單（格式與 /api/stock/list 真實回傳一致）。"""
    result = []
    for symbol in DEMO_STOCKS:
        series = demo_stock_series(symbol, days=5)
        price, prev = series[-1]["price"], series[-2]["price"]
        change = round(price - prev, 2)
        result.append({
            "symbol": symbol,
            "price": price,
            "prev_close": prev,
            "change": change,
            "change_pct": round(change / prev * 100, 2) if prev else None,
            "demo": True,
        })
    return result
