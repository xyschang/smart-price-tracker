from dotenv import load_dotenv
load_dotenv()

from notifier import send_email
from flask import Flask, render_template, request, jsonify, abort
from scraper import get_price
from db import (
    init_db, save, get_all,
    get_history_by_name, get_previous_price,
    save_stock, get_stock_history,
    save_with_time, has_history
)
from demo_data import (
    demo_product_rows, seed_demo_history,
    demo_stock_list, demo_stock_series
)
import json, os, anthropic

app = Flask(__name__)
init_db()

PRODUCT_FILE = "products.json"
STOCK_FILE   = "stocks.json"

# ── 使用者自備金鑰（BYOK）──
# 公開部署（Render）不放站長金鑰：使用者在設定面板輸入自己的
# Gmail / Anthropic 金鑰，只存自己的瀏覽器 localStorage，
# 每次請求用 header 傳給後端當次使用。後端絕不寫入 DB/檔案/log，
# 回應也不回傳金鑰值。環境變數金鑰仍支援（本機開發用），header 優先。
def request_keys():
    """讀本次請求 header 的使用者金鑰（沒有就回空字串）。"""
    return {
        "gmail_user": request.headers.get("X-Gmail-User", "").strip(),
        "gmail_pass": request.headers.get("X-Gmail-App-Password", "").replace(" ", ""),
        "anthropic": request.headers.get("X-Anthropic-Api-Key", "").strip(),
    }

def effective_keys(keys=None):
    """header 金鑰優先，缺的才退回環境變數。回傳 (gmail_user, gmail_pass, anthropic)。"""
    keys = keys or {}
    return (
        keys.get("gmail_user") or os.environ.get("EMAIL_USER", ""),
        keys.get("gmail_pass") or os.environ.get("EMAIL_PASS", ""),
        keys.get("anthropic") or os.environ.get("ANTHROPIC_API_KEY", ""),
    )

def has_any_key(keys=None):
    return any(effective_keys(keys))

def sanitize_error(text, keys=None):
    """錯誤訊息回前端前，把任何金鑰字串抹掉，避免外洩。"""
    text = str(text)
    for secret in effective_keys(keys):
        if secret:
            text = text.replace(secret, "***")
    return text

# ── Demo 模式 ──
# DEMO_MODE=1 強制範例資料；=0 強制真實資料；未設定（auto）時，
# 本次請求沒有任何金鑰（header 或環境變數）就用範例資料展示完整動線，
# 使用者在設定面板填了自己的金鑰後自動切真實抓價。
def is_demo(keys=None):
    mode = os.environ.get("DEMO_MODE", "auto").strip().lower()
    if mode in ("1", "true", "yes"):
        return True
    if mode in ("0", "false", "no"):
        return False
    return not has_any_key(keys)

if is_demo():
    seed_demo_history(save_with_time, has_history)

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

def product_rows(keys=None):
    """商品列資料：Demo 回範例、真實模式即時抓價（達標用使用者金鑰寄信）。"""
    if is_demo(keys):
        return demo_product_rows()
    gmail_user, gmail_pass, _ = effective_keys(keys)
    products = load_products()
    results  = []
    for p in products:
        price  = get_price(p["url"])
        target = int(p.get("target") or 0)
        if price and target > 0 and price <= target and not p.get("notified", False):
            sent = send_email(f"{p['name']} 已達標",
                              f"商品：{p['name']}\n目前：{price}\n目標：{target}",
                              user=gmail_user, password=gmail_pass)
            if sent:  # 真的寄出才標記，避免寄信失敗卻被防重複擋掉
                p["notified"] = True
                save_products(products)
        prev   = get_previous_price(p["name"])
        change = (price - prev) if (prev and price) else None
        results.append({"name": p["name"], "price": price,
                        "target": p.get("target",""), "change": change})
    return results

def visible_history(keys=None):
    """真實模式不混範例歷史；Demo 模式照常顯示。"""
    rows = get_all()
    if is_demo(keys):
        return rows
    return [h for h in rows if not str(h[0]).startswith("範例・")]

# ── 首頁 ──
# 首頁先以伺服器端狀態渲染；瀏覽器若存有使用者金鑰，
# 前端載入後會帶 header 打 /api/products 與股票 API 切到真實模式。
@app.route("/")
def index():
    return render_template("index.html", products=product_rows(),
                           history=visible_history(), demo=is_demo())

@app.route("/api/status")
def api_status():
    """目前模式與金鑰有無（只回布林，絕不回傳金鑰值）。"""
    keys = request_keys()
    gmail_user, gmail_pass, anthropic_key = effective_keys(keys)
    return jsonify({
        "demo": is_demo(keys),
        "has_gmail": bool(gmail_user and gmail_pass),
        "has_anthropic": bool(anthropic_key),
        "key_source": "browser" if any(keys.values()) else ("env" if has_any_key() else "none"),
    })

@app.route("/api/products")
def api_products():
    keys = request_keys()
    return jsonify({
        "demo": is_demo(keys),
        "products": product_rows(keys),
        "history": [{"name": h[0], "price": h[1], "time": h[2]}
                    for h in visible_history(keys)],
    })

@app.route("/api/settings/verify", methods=["POST"])
def api_settings_verify():
    """測試使用者金鑰能不能用。只回成功/友善錯誤，絕不回傳或記錄金鑰。"""
    keys = request_keys()
    gmail_user, gmail_pass, anthropic_key = effective_keys(keys)
    if not (gmail_user and gmail_pass) and not anthropic_key:
        return jsonify({"status": "error",
                        "message": "請先填寫 Gmail 或 Anthropic 金鑰再測試"}), 400
    result = {"gmail": None, "anthropic": None}
    if gmail_user and gmail_pass:
        try:
            import smtplib
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=10) as server:
                server.starttls()
                server.login(gmail_user, gmail_pass)
            result["gmail"] = {"ok": True, "message": "Gmail 登入成功，達標通知可寄出"}
        except Exception as e:
            msg = ("Gmail 登入失敗：請確認信箱與「應用程式密碼」（不是登入密碼），"
                   "且帳號已開啟兩步驟驗證")
            result["gmail"] = {"ok": False, "message": msg}
    if anthropic_key:
        try:
            client = anthropic.Anthropic(api_key=anthropic_key, timeout=15)
            client.models.list(limit=1)
            result["anthropic"] = {"ok": True, "message": "Anthropic 金鑰有效，AI 分析可用"}
        except Exception as e:
            result["anthropic"] = {
                "ok": False,
                "message": "Anthropic 金鑰驗證失敗：請確認金鑰是否正確、帳戶是否有額度",
            }
    return jsonify(result)

# ── 商品 CRUD ──
@app.route("/add", methods=["POST"])
def add():
    d = request.get_json(silent=True) or {}
    name = (d.get("name") or "").strip()
    url  = (d.get("url") or "").strip()
    if not name or not url:
        return jsonify({"status": "error",
                        "message": "請填寫商品名稱與商品網址"}), 400
    products = load_products()
    products.append({"name": name, "url": url,
                     "target": d.get("target") or "0", "notified": False})
    save_products(products)
    return jsonify({"status": "ok"})

@app.route("/delete", methods=["POST"])
def delete():
    d = request.get_json(silent=True) or {}
    name = d.get("name")
    if not name:
        return jsonify({"status": "error", "message": "缺少商品名稱"}), 400
    save_products([p for p in load_products() if p["name"] != name])
    return jsonify({"status": "deleted"})

@app.route("/api/history/<path:name>")
def api_history(name):
    return jsonify([{"name":h[0],"price":h[1],"time":h[2]}
                    for h in get_history_by_name(name)])

# ── 股票 CRUD ──
@app.route("/api/stock/add", methods=["POST"])
def stock_add():
    symbol = (request.get_json(silent=True) or {}).get("symbol","").upper().strip()
    if not symbol:
        return jsonify({"status":"error","message":"請輸入股票代號"}), 400
    stocks = load_stocks()
    if any(s["symbol"] == symbol for s in stocks):
        return jsonify({"status":"exists","message":"已在追蹤清單中"})
    stocks.append({"symbol": symbol})
    save_stocks(stocks)
    return jsonify({"status":"ok","symbol":symbol})

@app.route("/api/stock/delete", methods=["POST"])
def stock_delete():
    symbol = (request.get_json(silent=True) or {}).get("symbol","").upper()
    save_stocks([s for s in load_stocks() if s["symbol"] != symbol])
    return jsonify({"status":"deleted"})

POPULAR_STOCKS = [
    {"symbol":"2330.TW","name":"台積電","group":"台股熱門"},
    {"symbol":"2317.TW","name":"鴻海","group":"台股熱門"},
    {"symbol":"2454.TW","name":"聯發科","group":"台股熱門"},
    {"symbol":"2308.TW","name":"台達電","group":"台股熱門"},
    {"symbol":"2382.TW","name":"廣達","group":"台股熱門"},
    {"symbol":"3711.TW","name":"日月光投控","group":"台股熱門"},
    {"symbol":"2303.TW","name":"聯電","group":"台股熱門"},
    {"symbol":"2412.TW","name":"中華電","group":"台股熱門"},
    {"symbol":"2881.TW","name":"富邦金","group":"台股熱門"},
    {"symbol":"2882.TW","name":"國泰金","group":"台股熱門"},
    {"symbol":"2891.TW","name":"中信金","group":"台股熱門"},
    {"symbol":"2002.TW","name":"中鋼","group":"台股熱門"},
    {"symbol":"2603.TW","name":"長榮","group":"台股熱門"},
    {"symbol":"0050.TW","name":"元大台灣50","group":"ETF"},
    {"symbol":"0056.TW","name":"元大高股息","group":"ETF"},
    {"symbol":"00878.TW","name":"國泰永續高股息","group":"ETF"},
    {"symbol":"00919.TW","name":"群益台灣精選高息","group":"ETF"},
    {"symbol":"NVDA","name":"NVIDIA","group":"美股熱門"},
    {"symbol":"AAPL","name":"Apple","group":"美股熱門"},
    {"symbol":"MSFT","name":"Microsoft","group":"美股熱門"},
    {"symbol":"TSLA","name":"Tesla","group":"美股熱門"},
    {"symbol":"AMD","name":"AMD","group":"美股熱門"},
    {"symbol":"AMZN","name":"Amazon","group":"美股熱門"},
    {"symbol":"GOOGL","name":"Alphabet","group":"美股熱門"},
    {"symbol":"META","name":"Meta","group":"美股熱門"},
]
POPULAR_NAMES = {s["symbol"]: s["name"] for s in POPULAR_STOCKS}

def stock_quote(yf, sym):
    info = yf.Ticker(sym).fast_info
    price = round(float(info.last_price), 2) if info.last_price else None
    prev = round(float(info.previous_close), 2) if info.previous_close else None
    chg = round(price - prev, 2) if price is not None and prev else None
    pct = round(chg / prev * 100, 2) if chg is not None and prev else None
    return {"symbol": sym, "name": POPULAR_NAMES.get(sym, sym),
            "price": price, "prev_close": prev, "change": chg,
            "change_pct": pct, "source": "yfinance"}

@app.route("/api/stock/popular")
def stock_popular():
    """熱門追蹤清單：名稱固定、價格即時抓 yfinance（逐支容錯）。"""
    try:
        import yfinance as yf
    except ImportError:
        return jsonify({"error": "yfinance not installed"}), 500
    tracked = {s["symbol"] for s in load_stocks()}
    def fetch(item):
        try:
            row = stock_quote(yf, item["symbol"])
        except Exception:
            row = {"symbol": item["symbol"], "name": item["name"],
                   "price": None, "prev_close": None, "change": None,
                   "change_pct": None, "source": "yfinance"}
        row["group"] = item["group"]
        row["tracked"] = item["symbol"] in tracked
        return row
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:
        result = list(pool.map(fetch, POPULAR_STOCKS))
    return jsonify(result)

@app.route("/api/stock/list")
def stock_list():
    # 股票永遠抓實際數據，不因商品 Demo 模式改用模擬走勢
    try:
        import yfinance as yf
    except ImportError:
        return jsonify({"error":"yfinance not installed"}), 500
    result = []
    for s in load_stocks():
        sym = s["symbol"]
        try:
            row = stock_quote(yf, sym)
            if row["price"]: save_stock(sym, row["price"])
            result.append(row)
        except Exception:
            result.append({"symbol": sym, "name": POPULAR_NAMES.get(sym, sym),
                           "price": None, "error": "無法取得即時股價"})
    return jsonify(result)

# InTouch Trend 式時間區間：短區間用盤中粒度，長區間用日K
PERIOD_INTERVAL = {
    "1d": "5m", "5d": "15m", "1mo": "1d", "3mo": "1d",
    "6mo": "1d", "1y": "1d", "2y": "1wk",
}
PERIOD_DAYS = {"1mo": 22, "3mo": 66, "6mo": 132, "1y": 260, "2y": 520}

@app.route("/api/stock/history/<symbol>")
def stock_history(symbol):
    """實際 OHLCV：單支前端畫 K 線，多支取 close 畫折線。"""
    period = request.args.get("period", "3mo")
    if period not in PERIOD_INTERVAL: period = "3mo"
    try:
        import yfinance as yf
        hist = yf.Ticker(symbol.upper()).history(
            period=period, interval=PERIOD_INTERVAL[period], auto_adjust=False)
        if hist.empty:
            return jsonify({"error": "查無此股票資料，請確認代號（台股需加 .TW）"}), 404
        rows = []
        for d, r in hist.iterrows():
            if r["Close"] != r["Close"]:  # NaN
                continue
            stamp = d.strftime("%Y-%m-%d %H:%M") if period in ("1d", "5d") \
                else str(d.date())
            rows.append({
                "time": stamp,
                "open": round(float(r["Open"]), 2),
                "high": round(float(r["High"]), 2),
                "low": round(float(r["Low"]), 2),
                "close": round(float(r["Close"]), 2),
                "price": round(float(r["Close"]), 2),
                "volume": int(r["Volume"]) if r["Volume"] == r["Volume"] else 0,
            })
        return jsonify(rows)
    except Exception:
        return jsonify({"error": "無法取得股票歷史資料，請確認代號或稍後再試"}), 502

# ── AI 分析 ──
def compute_stats(symbol, closes):
    current = round(closes[-1], 2)
    high_3m = round(max(closes), 2)
    low_3m  = round(min(closes), 2)
    return {
        "symbol": symbol.upper(),
        "current": current,
        "high_3m": high_3m,
        "low_3m":  low_3m,
        "ma5":  round(sum(closes[-5:])  / min(5,  len(closes)), 2),
        "ma20": round(sum(closes[-20:]) / min(20, len(closes)), 2),
        "ma60": round(sum(closes[-60:]) / min(60, len(closes)), 2),
        "pct_from_high": round((current - high_3m) / high_3m * 100, 2),
        "pct_from_low":  round((current - low_3m)  / low_3m  * 100, 2),
        "chg_1w": round((current - closes[-5])  / closes[-5]  * 100, 2) if len(closes) >= 5  else None,
        "chg_1m": round((current - closes[-20]) / closes[-20] * 100, 2) if len(closes) >= 20 else None,
    }

def demo_ai_text(stats):
    """無金鑰時的降級分析：用均線位置做規則式摘要，並明確標示為範例。"""
    trend = "短線站上 20 日均線，趨勢偏多" if stats["current"] >= stats["ma20"] \
        else "短線跌破 20 日均線，趨勢偏弱"
    return (f"（範例分析：未設定 ANTHROPIC_API_KEY，以下為規則式摘要，"
            f"設定金鑰後會改由 Claude 產生完整分析。）\n"
            f"{stats['symbol']} 目前 {stats['current']}，距近 3 個月高點 "
            f"{stats['pct_from_high']}%，距低點 +{stats['pct_from_low']}%；{trend}。"
            f"5 日均線 {stats['ma5']}、20 日均線 {stats['ma20']}、"
            f"60 日均線 {stats['ma60']}，近 1 個月漲跌 {stats['chg_1m']}%。"
            f"建議先觀察均線方向與量能變化，再決定進出場時機。")

@app.route("/api/stock/ai/<symbol>")
def stock_ai(symbol):
    keys = request_keys()
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol.upper())
        hist   = ticker.history(period="3mo")
        if hist.empty:
            return jsonify({"error": "無法取得歷史資料"}), 400

        closes = hist["Close"].tolist()
        stats  = compute_stats(symbol, closes)

        anthropic_key = effective_keys(keys)[2]
        if not anthropic_key:
            # 有真實股價但沒 Anthropic 金鑰：回傳數據摘要 + 規則式降級分析
            return jsonify({"stats": stats, "ai": demo_ai_text(stats), "demo": True})

        current, high_3m, low_3m = stats["current"], stats["high_3m"], stats["low_3m"]
        ma5, ma20, ma60 = stats["ma5"], stats["ma20"], stats["ma60"]
        pct_from_high, pct_from_low = stats["pct_from_high"], stats["pct_from_low"]
        chg_1w, chg_1m = stats["chg_1w"], stats["chg_1m"]

        # Claude API
        client = anthropic.Anthropic(api_key=anthropic_key)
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
        detail = sanitize_error(e, keys)
        if "authentication" in detail.lower() or "401" in detail or "api key" in detail.lower():
            return jsonify({"error": "Anthropic 金鑰驗證失敗，請到設定面板確認金鑰是否正確"}), 502
        return jsonify({"error": f"AI 分析失敗（{type(e).__name__}），請稍後再試；股價圖表不受影響"}), 502

@app.route("/test")
def test():
    # 僅在 FLASK_DEBUG=1 時開放，避免正式環境暴露測試路由
    if os.environ.get("FLASK_DEBUG", "").strip().lower() not in ("1", "true", "yes"):
        abort(404)
    return "test route OK"

if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes")
    port  = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=debug)
