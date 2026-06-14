from dotenv import load_dotenv
load_dotenv()

from notifier import send_email
from flask import Flask, render_template, request, jsonify
from scraper import get_price
from db import (
    init_db, save, get_all,
    get_history_by_name, get_previous_price,
    save_stock, get_stock_history
)
import json, os, anthropic

print("正在執行的 app.py：", __file__)

app = Flask(__name__)
init_db()

PRODUCT_FILE = "products.json"
STOCK_FILE   = "stocks.json"

# ── 工具 ──
def load_products():
    if not os.path.exists(PRODUCT_FILE): return []
    with open(PRODUCT_FILE, "r", encoding="utf-8") as f: return json.load(f)

def save_products(data):
    with open(PRODUCT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_stocks():
    if not os.path.exists(STOCK_FILE): return []
    with open(STOCK_FILE, "r", encoding="utf-8") as f: return json.load(f)

def save_stocks(data):
    with open(STOCK_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ── 首頁 ──
@app.route("/")
def index():
    products = load_products()
    results  = []
    for p in products:
        price  = get_price(p["url"])
        target = int(p.get("target") or 0)
        if price and target > 0 and price <= target and not p.get("notified", False):
            send_email(f"{p['name']} 已達標",
                       f"商品：{p['name']}\n目前：{price}\n目標：{target}")
            p["notified"] = True
            save_products(products)
        prev   = get_previous_price(p["name"])
        change = (price - prev) if (prev and price) else None
        results.append({"name": p["name"], "price": price,
                        "target": p.get("target",""), "change": change})
    return render_template("index.html", products=results, history=get_all())

# ── 商品 CRUD ──
@app.route("/add", methods=["POST"])
def add():
    d = request.json
    products = load_products()
    products.append({"name": d["name"], "url": d["url"],
                     "target": d.get("target") or "0", "notified": False})
    save_products(products)
    return jsonify({"status": "ok"})

@app.route("/delete", methods=["POST"])
def delete():
    name = request.json["name"]
    save_products([p for p in load_products() if p["name"] != name])
    return jsonify({"status": "deleted"})

@app.route("/api/history/<path:name>")
def api_history(name):
    return jsonify([{"name":h[0],"price":h[1],"time":h[2]}
                    for h in get_history_by_name(name)])

# ── 股票 CRUD ──
@app.route("/api/stock/add", methods=["POST"])
def stock_add():
    symbol = request.json.get("symbol","").upper().strip()
    if not symbol: return jsonify({"status":"error"}), 400
    stocks = load_stocks()
    if any(s["symbol"] == symbol for s in stocks):
        return jsonify({"status":"exists"})
    stocks.append({"symbol": symbol})
    save_stocks(stocks)
    return jsonify({"status":"ok","symbol":symbol})

@app.route("/api/stock/delete", methods=["POST"])
def stock_delete():
    symbol = request.json.get("symbol","").upper()
    save_stocks([s for s in load_stocks() if s["symbol"] != symbol])
    return jsonify({"status":"deleted"})

@app.route("/api/stock/list")
def stock_list():
    try:
        import yfinance as yf
    except ImportError:
        return jsonify({"error":"yfinance not installed"}), 500
    result = []
    for s in load_stocks():
        sym = s["symbol"]
        try:
            info  = yf.Ticker(sym).fast_info
            price = round(info.last_price, 2)     if info.last_price     else None
            prev  = round(info.previous_close, 2) if info.previous_close else None
            chg   = round(price - prev, 2)         if price and prev      else None
            pct   = round(chg / prev * 100, 2)     if chg and prev        else None
            if price: save_stock(sym, price)
            result.append({"symbol":sym,"price":price,"prev_close":prev,
                           "change":chg,"change_pct":pct})
        except Exception as e:
            result.append({"symbol":sym,"price":None,"error":str(e)})
    return jsonify(result)

@app.route("/api/stock/history/<symbol>")
def stock_history(symbol):
    try:
        import yfinance as yf
        period = request.args.get("period", "3mo")
        valid  = ["1mo","3mo","6mo","1y","2y"]
        if period not in valid: period = "3mo"
        hist = yf.Ticker(symbol.upper()).history(period=period)
        return jsonify([{"time": str(d.date()), "price": round(r["Close"],2)}
                        for d, r in hist.iterrows()])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── AI 分析 ──
@app.route("/api/stock/ai/<symbol>")
def stock_ai(symbol):
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol.upper())
        hist   = ticker.history(period="3mo")
        if hist.empty:
            return jsonify({"error": "無法取得歷史資料"}), 400

        closes  = hist["Close"].tolist()
        dates   = [str(d.date()) for d in hist.index]
        current = round(closes[-1], 2)
        high_3m = round(max(closes), 2)
        low_3m  = round(min(closes), 2)
        ma5     = round(sum(closes[-5:])  / min(5,  len(closes)), 2)
        ma20    = round(sum(closes[-20:]) / min(20, len(closes)), 2)
        ma60    = round(sum(closes[-60:]) / min(60, len(closes)), 2)
        pct_from_high = round((current - high_3m) / high_3m * 100, 2)
        pct_from_low  = round((current - low_3m)  / low_3m  * 100, 2)
        chg_1w  = round((current - closes[-5])  / closes[-5]  * 100, 2) if len(closes) >= 5  else None
        chg_1m  = round((current - closes[-20]) / closes[-20] * 100, 2) if len(closes) >= 20 else None

        stats = {
            "symbol": symbol.upper(),
            "current": current,
            "high_3m": high_3m,
            "low_3m":  low_3m,
            "ma5": ma5, "ma20": ma20, "ma60": ma60,
            "pct_from_high": pct_from_high,
            "pct_from_low":  pct_from_low,
            "chg_1w": chg_1w,
            "chg_1m": chg_1m
        }

        # Claude API
        client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
        prompt = f"""你是一位專業股票分析師，請根據以下數據給出繁體中文分析建議（200字以內）：

股票代號：{symbol.upper()}
目前價格：{current}
近3個月最高：{high_3m}（距高點 {pct_from_high}%）
近3個月最低：{low_3m}（距低點 +{pct_from_low}%）
5日均線：{ma5}
20日均線：{ma20}
60日均線：{ma60}
近1週漲跌：{chg_1w}%
近1個月漲跌：{chg_1m}%

請依序回答：
1. 目前處於近期高點還是低點？
2. 建議買進、持有、等待還是賣出？原因是什麼？
3. 需要特別注意的風險？

語氣專業簡潔，不要加免責聲明。"""

        msg = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=600,
            messages=[{"role":"user","content": prompt}]
        )
        ai_text = msg.content[0].text

        return jsonify({"stats": stats, "ai": ai_text})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/test")
def test(): return "test route OK"

if __name__ == "__main__":
    app.run(debug=True)
