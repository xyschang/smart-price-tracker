# 📊 Smart Price Tracker 商品價格監控系統

> 使用 Flask 開發的商品價格監控平台，支援價格追蹤、歷史紀錄、圖表分析、Email 通知與每日自動檢查。

![Python](https://img.shields.io/badge/Python-3.x-blue)
![Flask](https://img.shields.io/badge/Flask-Web_App-black)
![SQLite](https://img.shields.io/badge/SQLite-Database-blue)
![Chart.js](https://img.shields.io/badge/Chart.js-Visualization-orange)
![Render](https://img.shields.io/badge/Deploy-Render-purple)

---

## 🔗 Demo

🌐 **線上展示：**  
https://smart-price-tracker-cbke.onrender.com

📁 **GitHub：**  
https://github.com/xyschang/smart-price-tracker

---

## ✨ 專案特色

| 功能 | 說明 |
|---|---|
| 商品管理 | 新增、刪除、多商品追蹤 |
| 價格監控 | 自動擷取商品價格並判斷是否達標 |
| 歷史紀錄 | 使用 SQLite 儲存價格變化 |
| 圖表分析 | 使用 Chart.js 顯示價格走勢 |
| 商品搜尋 | 可快速搜尋指定商品 |
| 表格排序 | 商品名稱、價格、目標價格可排序 |
| Email 通知 | 價格達標時自動寄送 Gmail 通知 |
| 使用者自備金鑰 | 公開部署不放站長金鑰，使用者填自己的金鑰啟用真實抓價 |
| 防重複通知 | 已通知商品不會重複寄信 |
| 自動排程 | 使用 Windows Task Scheduler 每日自動檢查 |
| 雲端部署 | 使用 Render 部署 Flask Web App |

---

## 🛠 使用技術

| 類別 | 技術 |
|---|---|
| 後端 | Python、Flask |
| 資料庫 | SQLite |
| 前端 | HTML、CSS、Bootstrap、JavaScript |
| 視覺化 | Chart.js |
| 爬蟲 | Requests、BeautifulSoup |
| 通知 | Gmail SMTP、python-dotenv |
| 版本控制 | Git、GitHub |
| 部署 | Render |
| 自動化 | Windows Task Scheduler |

---

## 📌 已完成功能

- ✅ 商品新增與刪除
- ✅ 多商品價格追蹤
- ✅ 目標價格設定
- ✅ 已達標 / 未達標判斷
- ✅ Gmail Email 通知
- ✅ 防重複通知機制
- ✅ SQLite 歷史價格紀錄
- ✅ Chart.js 價格走勢圖
- ✅ 多商品圖表切換
- ✅ 商品搜尋與排序
- ✅ 價格漲跌顯示
- ✅ Render 雲端部署
- ✅ 每日自動排程檢查

---

## 📂 專案架構

```text
smart-price-tracker/
│
├── app.py                 # Flask 主程式
├── scraper.py             # 商品價格擷取
├── db.py                  # SQLite 資料庫操作
├── notifier.py            # Gmail Email 通知
├── scheduler.py           # 每日排程檢查
├── products.json          # 商品設定資料
├── requirements.txt       # Python 套件
├── Procfile               # Render 啟動指令（gunicorn）
├── .env.example           # 本機環境變數範本
├── DEBUG_LOG.md           # Debug 紀錄
│
├── templates/
│   └── index.html         # 前端頁面
│
├── demo_data.py           # Demo 範例資料（無金鑰自動降級展示）
├── stocks.json            # 追蹤股票清單
│
├── docs/screenshots/      # 展示截圖（桌面 / 手機）
│
└── data/
    └── prices.db          # SQLite 資料庫
```

---

## 🧭 系統架構

```text
瀏覽器（Bootstrap + Chart.js）
   │  HTTP / JSON API
   ▼
Flask app.py ──┬─ scraper.py ──► 商品網站（PChome / books.toscrape）
               ├─ yfinance ────► Yahoo Finance 股價
               ├─ anthropic ───► Claude AI 股票分析（使用者自備金鑰）
               ├─ notifier.py ─► Gmail SMTP 達標通知（使用者自備金鑰）
               └─ db.py ───────► SQLite（data/prices.db）價格歷史

金鑰流向：使用者瀏覽器 localStorage ──(header，當次請求)──► Flask 當次使用
          伺服器不儲存、不寫入 DB/檔案/log，回應不回傳金鑰值

scheduler.py：每日排程檢查商品價格，達標寄信（防重複通知）
demo_data.py：無金鑰時自動提供範例商品/股票走勢，完整展示圖表動線
```

---

## 🔌 API 清單

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/` | 首頁（商品 + 股票雙模式） |
| POST | `/add` | 新增商品 `{name, url, target}` |
| POST | `/delete` | 刪除商品 `{name}` |
| GET | `/api/history/<name>` | 商品價格歷史（圖表資料） |
| POST | `/api/stock/add` | 新增追蹤股票 `{symbol}` |
| POST | `/api/stock/delete` | 刪除追蹤股票 `{symbol}` |
| GET | `/api/stock/list` | 追蹤股票即時股價清單 |
| GET | `/api/stock/history/<symbol>?period=3mo` | 股票歷史走勢（1mo/3mo/6mo/1y/2y） |
| GET | `/api/stock/ai/<symbol>` | 均線數據摘要 + Claude AI 分析（無金鑰回規則式範例分析） |
| GET | `/api/status` | 目前 Demo/真實模式與金鑰有無（只回布林，不回金鑰值） |
| GET | `/api/products` | 商品列 + 歷史（依本次請求金鑰決定 Demo/真實） |
| POST | `/api/settings/verify` | 測試使用者金鑰（Gmail 登入 / Anthropic 驗證，只回成功與否） |

金鑰 header（使用者自備、當次使用）：`X-Gmail-User`、`X-Gmail-App-Password`、`X-Anthropic-Api-Key`

---

## ▶️ 本機執行

Windows PowerShell（已下載並在專案資料夾內時，跳過前兩行 clone / cd）：
```powershell
git clone https://github.com/xyschang/smart-price-tracker.git
cd smart-price-tracker
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
# 開瀏覽器 http://127.0.0.1:5000
```

macOS / Linux：
```bash
git clone https://github.com/xyschang/smart-price-tracker.git
cd smart-price-tracker
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python app.py
# 開瀏覽器 http://127.0.0.1:5000
```

**不用設定任何金鑰就能看完整展示**：未設定金鑰時自動進入 Demo 模式，
顯示範例商品與範例股票走勢（含圖表、達標判斷、AI 分析降級版）。

## 🔐 使用者自備金鑰（真實抓價）

公開部署不在伺服器放站長金鑰。使用者在網頁上方「設定你自己的金鑰」面板填入：

- **Gmail 信箱 + 應用程式密碼**（Google 帳戶 → 安全性 → 兩步驟驗證 → 應用程式密碼，不是登入密碼）：價格達標寄信
- **Anthropic API Key**（console.anthropic.com）：Claude AI 股票分析

安全設計（面板與橫幅都有明確標註給使用者）：

- 金鑰**只存在使用者自己的瀏覽器**（localStorage），**伺服器不儲存**、不寫入資料庫/檔案/log
- 每次請求用 header 傳給後端**當次使用**，用完即丟；API 回應絕不回傳金鑰值，錯誤訊息會抹除金鑰字串
- **清除瀏覽器資料，金鑰就消失**；**共用電腦請勿儲存**，用完按「清除金鑰」回到 Demo 模式
- 有金鑰自動切真實模式（綠色橫幅）、無金鑰維持 Demo 範例資料（黃色橫幅）；抓價/驗證失敗顯示友善錯誤，不假造數據
- 面板有「測試連線」可先驗證金鑰是否可用

### 環境變數（本機開發選填，放在 `.env`；範本見 `.env.example`）

公開部署不需要設定金鑰環境變數；本機想固定用自己的金鑰可放 `.env`（header 金鑰優先）。

| 變數 | 用途 |
|---|---|
| `EMAIL_USER` / `EMAIL_PASS` / `EMAIL_TO` | Gmail 達標通知 |
| `ANTHROPIC_API_KEY` | Claude AI 股票分析 |
| `DEMO_MODE` | `1` 強制範例資料、`0` 強制真實資料、未設定自動判斷 |
| `FLASK_DEBUG` | `1` 開啟除錯模式（預設關閉，正式環境勿開） |
| `PORT` | 監聽埠（預設 5000） |

---

## 📸 截圖

![熱門追蹤股票列表](screenshots/popular-stocks.svg)

熱門追蹤股票列表：台股熱門、ETF 與美股熱門即時價格與漲跌，可勾選比較、看 K 線或加入追蹤（截圖當下價格以實際抓取結果為準）。

![2330 台積電 K 線圖](screenshots/2330-kline.svg)

2330 台積電 K 線圖：單一查看顯示 K 線與量能、MA5/10/20 均線，可切換時間區間並即時更新，數據來源 yfinance 實際數據；勾選多支時改用折線比較。

| 桌面 | 手機（390px） |
|---|---|
| ![桌面版](docs/screenshots/after-desktop.png) | ![手機版](docs/screenshots/after-mobile390.png) |

## 🚀 Render 部署

1. Render 建立 Web Service，連接此 GitHub repo
2. Build Command：`pip install -r requirements.txt`
3. Start Command：`gunicorn app:app --bind 0.0.0.0:$PORT`（或直接用 repo 內 `Procfile`）
4. 環境變數：**不需要放任何金鑰**（使用者自備）；`PORT` 由 Render 自動注入，`DEMO_MODE` 留空自動判斷
5. 部署後開啟網址：無金鑰先看 Demo，使用者在設定面板填自己的金鑰即切真實抓價

注意：Render 免費方案檔案系統為暫時性，SQLite 歷史與商品清單重啟後可能重置；
正式長期使用建議改接外部資料庫。
