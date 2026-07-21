# Weibo 自動化採集腳本 — 設計規格書

## 1. 專案概要

開發一套基於 Sina Weibo 行動端 API (`m.weibo.cn`) 的全自動帖文採集腳本。透過逆向工程分析 API 行為，以最小權限（免登入優先）實現批量關鍵詞檢索，最終輸出結構化 CSV 數據。

## 2. 機能要件對應

| # | 要件 | 實作方式 |
|---|------|---------|
| FR1 | Python 3 主控 + JS 逆向除錯 | Python 3.10+，`curl_cffi` 作為 HTTP 核心；JS 調試檔置於 `references/` |
| FR2 | Chromium 瀏覽器 + 指紋偽裝 | 指紋偽裝使用 `curl_cffi` 的 `BrowserType` 列舉（Chrome/Firefox/Safari）；實際 TLS 握手機制維持 Chromium 原生 `chrome` 指紋 |
| FR3 | Windows 11 + Linux | 純 Python 無平台綁定；路徑分隔用 `pathlib` |
| FR4 | 逆向工程：免登入優先 | Phase 1 測試 `m.weibo.cn` 無 cookie 請求；若被 302/403 阻擋，降級至 cookie-based |
| FR5 | CLI 參數：關鍵詞 + 日期範圍 + 數量 | `argparse`；關鍵詞為 `list[str]`，日期為 `YYYYMMDD` 格式；`-n` 指定採集條數（與日期範圍二選一） |
| FR6 | OR 檢索 | 逐一關鍵詞分別請求 API，合併結果後去重；不回傳亦不二次過濾 |
| FR7 | CSV 輸出至 `./data/raw/<timestamp>/` | 路徑含時區與關鍵詞；欄位：`published_at`（可空）, `author`, `author_uid`, `contents` |

## 3. 技術棧

### 核心依賴

| 套件 | 用途 | 選用理由 |
|------|------|---------|
| `curl_cffi` | HTTP 請求（TLS 指紋偽裝） | 唯一能在 Python 層面模擬 Chrome/Firefox/Safari TLS 握手的函式庫，Weibo CDN 無法區分其與真實瀏覽器 |
| `httpx` | 輔助 HTTP（備援） | 無指紋需求時的輕量替代 |
| `playwright` | 瀏覽器 Cookie 獲取 + 進階逆向（降級方案） | 平台要求使用 Chromium；用於獲取 `SUB`/`SUBP` cookie 及動態頁面分析 |
| `beautifulsoup4` | API 回傳清理解析 | 應對 Weibo 偶發回傳 HTML 而非 JSON 的邊界情況 |
| `pydantic` | 數據模型驗證 | 確保每條記錄欄位完整 |

### 逆向工程工具

| 工具 | 用途 |
|------|------|
| Chrome DevTools (Network / Elements) | API 端點探查、payload / response 分析 |
| Node.js | JS 調試腳本執行環境 |
| `curl_cffi` REPL | 快速測試指紋偽裝效果 |

## 4. 專案結構

```
outputs/get_weibo_info/
├── main.py                    # CLI 入口
├── pyproject.toml             # 專案元數據 + 依賴
├── requirements.txt           # pip 依賴鎖定
├── .venv/                     # 虛擬環境
├── core/
│   ├── __init__.py
│   ├── cli.py                 # argparse 參數解析
│   ├── fetcher.py             # curl_cffi HTTP 客戶端（含指紋管理）
│   ├── parser.py              # API 響應 → 內部模型
│   ├── dedup.py               # OR 結果合併去重
│   └── store.py               # CSV 寫入 + 目錄管理
├── auth/
│   ├── __init__.py
│   └── cookie_manager.py      # Cookie 讀取/寫入/刷新
├── references/
│   ├── api_notes.md           # 逆向工程紀錄（端點、payload、風控行為）
│   └── weibo_search.js        # JS 調試腳本（用於逐步逆向）
└── data/                      # 輸出目錄（執行時自動建立）
    └── raw/
```

## 5. 數據流

```
使用者 CLI 輸入
    │ (關鍵詞、日期範圍 / -n 數量)
    ▼
core/cli.py — 參數驗證（日期範圍與 -n 互斥）
    │
    ▼
core/fetcher.py — 對每個關鍵詞逐一發送請求至 m.weibo.cn API
    │ 使用 curl_cffi + BrowserType.chrome 指紋
    │ (若需登入 → auth/cookie_manager.py 注入 SUB cookie)
    ▼
m.weibo.cn API → JSON Response (每個關鍵詞獨立)
    │
    ▼
core/parser.py — 解析 cards[] → WeiboPost 模型
    │
    ▼
core/dedup.py — 跨關鍵詞結果合併去重
    │
    ▼
core/store.py — 日期過濾 & 數量截斷 → 寫入 CSV
    │
    ▼
./data/raw/<YYMMDD-hhmmss-Timezone>/weibo_YYMMDD-hhmmss-Timezone.csv
```

## 6. API 端點分析（逆向階段確認事項）

### 主要目標端點

```
GET https://m.weibo.cn/api/container/getIndex
    ?containerid=100103type%3D1%26q%3D{keyword}
    &page={n}
```

### CLI 命令範例

```bash
# 日期範圍模式（OR 檢索）
python -m main -k ["跨性別者","同性戀","性少數","LGBTQ"] -s "20200101" -e "20260101"

# 數量模式（無視日期，抓滿 N 條）
python -m main -k ["跨性別者","同性戀"] -n 50000
```

### 備援端點（若主要端點無法日期過濾）

```
GET https://m.weibo.cn/api/container/getIndex
    ?containerid=100103type%3D61%26q%3D{keyword}
    &page={n}
```

## 7. 函數關係圖

```
main()
  ├─ parse_args()              → Namespace
  │    └─ validate_args()       # 日期範圍與 -n 互斥驗證
  ├─ init_fetcher()            → WeiboFetcher
  │    └─ maybe_load_cookies()
  ├─ for keyword in keywords:  # OR 檢索：逐一查詢
  │    ├─ fetcher.search(keyword) → raw JSON
  │    │    └─ _request_with_retry()
  │    └─ parser.parse()       → list[WeiboPost]
  ├─ dedup.merge()             → list[WeiboPost]  # 跨關鍵詞去重
  ├─ store.filter_and_truncate()  # 日期篩選 / -n 截斷
  └─ store.write_csv()         → CSV
```

## 8. 風險與緩解

| 風險 | 影響 | 緩解措施 |
|------|------|---------|
| Weibo 封禁 IP | 採集中斷 | 指數退避 + 可配置 proxy 池 |
| Weibo API 變更 | 解析失敗 | Parser 層與 API 結構解耦，改動僅限 parser.py |
| Cookie 過期 | 需重新登入 | `cookie_manager.py` 檢測 302 → passport，提示重新導出 cookie |
| 日期過濾 API 不支援 | 需 client 過濾 | 拉取較大頁數後自行比對 `published_at`；或使用 `-n` 模式繞過日期 |
| OR 檢索重複率高 | 跨關鍵詞結果重疊 | `dedup.py` 以 `author_uid + contents` 複合鍵去重 |

## 9. 實作階段劃分

### Phase 1 — 逆向偵察（實作前執行）
1. 逐一測試 `m.weibo.cn` API 端點，記錄每個請求的結果至 `try.md`
2. 確認免登入可行性、分頁行為、日期過濾支援度、速率限制
3. 確認 OR 檢索策略（逐詞查詢 vs 一次查多詞）
4. 記錄風控觸發條件與特徵

### Phase 2 — 核心實作
1. `core/cli.py` — CLI 參數（含 `-n`）
2. `core/fetcher.py` — HTTP 客戶端
3. `core/parser.py` — 響應解析
4. `core/dedup.py` — OR 結果去重
5. `core/store.py` — CSV 輸出（日期過濾 / 數量截斷）
6. `auth/cookie_manager.py` — Cookie 管理
7. `main.py` — 主控邏輯

### Phase 3 — 測試
1. 測試免登入採集
2. 測試 cookie-based 採集
3. 測試 OR 檢索正確性與去重
4. 測試日期範圍過濾 / `-n` 數量截斷

---

*本規格書對應 `references/get_weibo_info/abstract.md` 所有機能性要件。若有需刪改之處請告知，確認後開始 Phase 1 逆向偵察與 Phase 2 實作。*
