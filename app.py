from notifier import send_email
from flask import Flask, render_template, request, jsonify
from scraper import get_price
from db import (
    init_db,
    save,
    get_all,
    get_history_by_name,
    get_previous_price,
    save_stock,
    get_stock_history
)
import json
import os

print("正在執行的 app.py：", __file__)

app = Flask(__name__)
init_db()

PRODUCT_FILE = "products.json"
STOCK_FILE = "stocks.json"


# =====================
# 工具
# =====================
def load_products():
    if not os.path.exists(PRODUCT_FILE):
        return []
    with open(PRODUCT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_products(data):
    with open(PRODUCT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_stocks():
    if not os.path.exists(STOCK_FILE):
        return []
    with open(STOCK_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_stocks(data):
    with open(STOCK_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# =====================
# 首頁
# =====================
@app.route("/")
def index():
    products = load_products()
    results = []

    for p in products:
        price = get_price(p["url"])
        target = int(p.get("target") or 0)

        if price and target > 0:
            if price <= target and not p.get("notified", False):
                send_email(
                    f"{p['name']} 已達標",
                    f"""
                    商品：{p['name']}
                    目前價格：{price}
                    目標價格：{target}
                    """
                )
                p["notified"] = True
                save_products(products)

        previous_price = get_previous_price(p["name"])
        change = None
        if previous_price and price:
            change = price - previous_price

        results.append({
            "name": p["name"],
            "price": price,
            "target": p.get("target", ""),
            "change": change
        })

    history = get_all()
    return render_template("index.html", products=results, history=history)


# =====================
# 新增商品
# =====================
@app.route("/add", methods=["POST"])
def add():
    data = request.json
    products = load_products()
    products.append({
        "name": data["name"],
        "url": data["url"],
        "target": data.get("target") or "0",
        "notified": False
    })
    save_products(products)
    return jsonify({"status": "ok"})


# =====================
# 刪除商品
# =====================
@app.route("/delete", methods=["POST"])
def delete():
    name = request.json["name"]
    products = load_products()
    products = [p for p in products if p["name"] != name]
    save_products(products)
    return jsonify({"status": "deleted"})


# =====================
# 價格歷史 API
# =====================
@app.route("/test")
def test():
    return "test route OK"


@app.route("/api/history/<path:name>")
def api_history(name):
    history = get_history_by_name(name)
    result = [{"name": h[0], "price": h[1], "time": h[2]} for h in history]
    return jsonify(result)


# =====================
# 股票 API
# =====================
@app.route("/api/stock/add", methods=["POST"])
def stock_add():
    data = request.json
    symbol = data.get("symbol", "").upper().strip()
    if not symbol:
        return jsonify({"status": "error", "message": "symbol required"}), 400

    stocks = load_stocks()
    if any(s["symbol"] == symbol for s in stocks):
        return jsonify({"status": "exists"})

    stocks.append({"symbol": symbol})
    save_stocks(stocks)
    return jsonify({"status": "ok", "symbol": symbol})


@app.route("/api/stock/delete", methods=["POST"])
def stock_delete():
    symbol = request.json.get("symbol", "").upper()
    stocks = load_stocks()
    stocks = [s for s in stocks if s["symbol"] != symbol]
    save_stocks(stocks)
    return jsonify({"status": "deleted"})


@app.route("/api/stock/list")
def stock_list():
    try:
        import yfinance as yf
    except ImportError:
        return jsonify({"error": "yfinance not installed"}), 500

    stocks = load_stocks()
    result = []
    for s in stocks:
        symbol = s["symbol"]
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.fast_info
            price = round(info.last_price, 2) if info.last_price else None
            prev = round(info.previous_close, 2) if info.previous_close else None
            change = round(price - prev, 2) if price and prev else None
            change_pct = round((change / prev) * 100, 2) if change and prev else None

            if price:
                save_stock(symbol, price)

            result.append({
                "symbol": symbol,
                "price": price,
                "prev_close": prev,
                "change": change,
                "change_pct": change_pct
            })
        except Exception as e:
            result.append({"symbol": symbol, "price": None, "error": str(e)})

    return jsonify(result)


@app.route("/api/stock/history/<symbol>")
def stock_history(symbol):
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol.upper())
        hist = ticker.history(period="1mo")
        result = []
        for date, row in hist.iterrows():
            result.append({
                "time": str(date.date()),
                "price": round(row["Close"], 2)
            })
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)
