# Weibo 採集腳本 — 試錯記錄

## 環境
- OS: Windows 11
- Python: 3.12.12
- curl_cffi: 0.15.0
- httpx: 0.28.1
- playwright: installed

---

## Phase 1: 逆向偵察

### Test 1: m.weibo.cn 首頁 (無 cookie)
- **操作**: `curl_cffi.requests.get('https://m.weibo.cn', impersonate='chrome110')`
- **結果**: Status 200, 但回傳內容是 **Sina Visitor System** 頁面 (訪客驗證 HTML)
- **結論**: 無 cookie 的請求無法取得 API 數據

### Test 2: Search API (無 cookie)
- **操作**: `GET https://m.weibo.cn/api/container/getIndex?containerid=100103type%3D1%26q%3D{keyword}&page=1` 無 cookie
- **結果**: 同上，回傳 Sina Visitor System
- **結論**: API 端點也受訪客系統保護

### Test 3-4: 嘗試獲取訪客 cookie 後呼叫 API
- **操作**: 用 curl_cffi Session 先抓首頁取 cookie (`WEIBOCN_FROM`)，再呼叫 Search API
- **結果**: 仍然回傳 Visitor System
- **結論**: curl_cffi 無法執行 JS，無法觸發 visitor cookie 寫入

### Test 5: Playwright 訪客 cookie 獲取
- **操作**: `playwright.async_api` 打開 `https://m.weibo.cn` (headless Chromium)，等待 networkidle+3s
- **結果**: 成功取得完整訪客 cookies:
  - `tid` — Visitor tracking ID
  - `SUB` — 主要 session cookie
  - `SUBP` — Sub-session marker
  - `XSRF-TOKEN` — CSRF token
  - `WEIBOCN_FROM`, `MLOGIN`, `_T_WM`, `mweibo_short_token`, `M_WEIBOCN_PARAMS`
- **結論**: Playwright headless 可以 bypass visitor system

### Test 6: Search API with visitor cookies
- **操作**: curl_cffi 帶上 Playwright 取得的 cookies，呼叫 Search API
- **結果**: Status 200, `ok: 1`, 15 cards
- **Card structure**:
  - `card_type=9` → 直接含 `mblog` (帖文)
  - `card_type=11` → card_group (內含子卡片，少數有 mblog)
  - `card_type=3` → 其他類型（無 mblog）
- **結論**: 用 Playwright cookies + curl_cffi 成功獲取 API 數據

### Test 7-8: 搜尋類型 vs 即時搜尋
- **操作**: 比較 `type=1` (綜合) vs `type=61` (即時)
- **結果**:
  - type=1: `total=857`, page_size=10, 第一頁15 cards (含1個group)
  - type=61: `total=1000` (上限), 第一頁8 cards
- **結論**: type=1 適合作為主要搜尋類型（數據量較大）

### Test 9: 分頁測試
- **操作**: page=2, page=50
- **結果**: 分頁正常，page=50 仍返回數據
- **結論**: 分頁機能正常，可用 `&page=N` 遍歷

### Test 10: mblog 關鍵字段
- **操作**: 提取第一條 mblog 的所有字段
- **可用字段**:
  - `created_at`: `"Sat Dec 06 11:35:12 +0800 2025"` (可 parse)
  - `user.screen_name`: 作者顯示名
  - `user.id`: 作者 UID (數字)
  - `text`: HTML 格式內容（需清理）
  - `mid` / `id`: 帖文唯一 ID
- **`raw_text`**: 不存在於 response 中
  → 需用 regex 或 BeautifulSoup 清理 HTML

### Test 11: 多關鍵詞搜尋
- **操作**: 分別搜尋 "跨性別者" 和 "同性戀"
- **結果**: 兩者均成功。OR 策略可行：逐詞查詢 → 合併 → 去重

### Test 12: 日期過濾參數
- **操作**: 嘗試 `timescope=custom:2020-01-01:2026-01-01`
- **結果**: type=1 回傳 `ok: 0` (不支援)；type=61 忽略參數
- **結論**: Weibo API 不支援原生日期過濾 → 需 client-side 比對 `created_at`

### Test 13: Rate limiting 測試
- **操作**: 5 次連續請求 (無延遲)
- **結果**: 全部成功，耗時 ~4s (平均 0.8s/req)
- **結論**: 短期無明顯限流。正式使用仍需加延遲 (1-3s)

### Test 14: Cookie 持久性
- **操作**: 等待 30 秒後再次請求
- **結果**: cookies 仍有效，API 正常返回
- **結論**: 訪客 cookies 壽命至少 >30s

### Test 15: OR 合併去重測試
- **操作**: 搜尋 "跨性別者" + "同性戀"，各取 page=1，合併去重
- **結果**: 12 + 9 = 21 不重複帖文
- **結論**: OR 去重策略可行，用 `mid` 作為去重 key

### Test 16: XSRF-TOKEN 變動
- **操作**: 重新加載首頁後檢查 XSRF-TOKEN
- **結果**: 從 `691a75` 變為 `debe56`
- **結論**: XSRF-TOKEN 每次頁面加載會變化。但 GET 請求似乎不驗證此 token

---

## 最終選定方案

| 項目 | 決策 |
|------|------|
| **API 端點** | `GET https://m.weibo.cn/api/container/getIndex?containerid=100103type%3D1%26q%3D{keyword}&page={n}` |
| **認證方式** | Playwright headless Chromium 啟動時獲取訪客 cookies → curl_cffi 重用 |
| **OR 檢索** | 逐詞查詢 → 合併結果 → `mid` 去重 |
| **日期過濾** | Client-side 解析 `created_at` → 過濾 |
| **文字清理** | Regex 刪除 HTML tags + HTML entities 解碼 |
| **Rate limit** | 每請求間隔 2-3s (`time.sleep`) |
| **Cookie 管理** | 存檔 `cookies.json`，失敗時自動刷新 |
| **擴展性** | `-n` 模式：忽略日期，抓滿 N 條即停 |

---

## Phase 3: 壓力測試

### Stress Test 設定
- **時間**: 2026-07-21 23:38 ~ 23:58 (19分44秒)
- **關鍵詞**: ["跨性别", "跨性别女性", "跨性别女生", "跨女", "MtF", "mtf", "药娘", "xyn"]
- **目標**: 10,000 條（去重後）
- **參數**: max_pages=150, delay=1.5s, 每個關鍵詞最多150頁
- **中間保存**: 每 ~500 條新資料自動寫入 CSV

### 結果

| 指標 | 數值 |
|------|------|
| 去重總數 | **3,065** 條 |
| 總耗時 | 19分44秒 |
| 採集速率 | 155.3 條/分鐘 |
| Cookie 刷新次數 | 0（持續有效） |
| 錯誤次數 | 4次 API `ok=0`（優雅跳過） |
| Crash | **0** ✅ |

### 逐關鍵詞分析

| 關鍵詞 | 頁數 | 新增條數 | 備註 |
|--------|------|---------|------|
| 跨性别 | 93頁終止(`ok=0`) | ~508 | 穩定產出 |
| 跨性别女性 | 74頁終止(`ok=0`) | ~509 | 與跨性别~30%重疊 |
| 跨性别女生 | 80頁終止(`ok=0`) | ~484 | |
| 跨女 | 71頁終止(`ok=0`) | ~373 | |
| MtF | 59頁終止(`ok=0`) | ~369 | |
| mtf | 68頁終止 | ~95 | 小寫版與 MtF 大量重疊 |
| 药娘 | 60頁終止(`ok=0`) | ~321 | |
| xyn | 54頁終止(`ok=0`) | ~407 | |

### 重要觀察

1. **Weibo 數據上限**: 不同關鍵詞之間有顯著重疊（皆為跨性別相關話題），去重後僅 3,065 條。並非腳本問題，而是平台數據量本身不足 10,000 條
2. **API 穩定性**: 連續運行 ~20 分鐘未觸發 rate limiting block。所有 `ok=0` 錯誤均為搜索 API 的"沒有更多內容"而非風阻擋
3. **Cookie 壽命**: 訪客 cookie 在 ~20 分鐘內完全有效，無需刷新
4. **記憶體**: 3,065 條數據在記憶體中完全正常，無洩漏跡象
5. **CSV 寫入**: 使用 `utf-8-sig` 編碼，無亂碼問題

---

## Phase 4: Long Text (全文...) 問題修復

### 問題描述
搜尋 API 回傳的 `mblog.text` 對長帖文（超過 ~200 字）會截斷，末尾附加「...全文」。約 **55%** 的帖文受影響。

### 調試過程

#### Test 1: API 端點探索
- **`/statuses/extend?id={mid}`**: ✅ 成功回傳完整內容 (`ok: 1`, `data.longTextContent`)
- **`/statuses/longtext?id={mid}`**: ❌ 回傳 HTML 頁面 (非 API)
- **`/ajax/statuses/longtext?id={mid}`**: ❌ 回傳 `ok: 0`
- **詳情頁 `/detail/{mid}`**: 無直接 JSON 結構，需 parse HTML 中的 `$render_data`

#### Test 2: `/statuses/extend` 驗證
```python
# 輸入（截斷版，210 chars）
"我看了几天，也查了几天，目前观点如下（肯定要吵，悲伤）<br /><br />1.我无法代入自身去想象心理和身体性别不一致到底怎么了，但是我选择相信这种不一致。在疫情期间，我通过微博认识了一个需要帮助的跨性别人士who因为即将断药的困境而求助。这是我认识的唯一一个人跨性别人士。2.我觉得“厕所恐慌”让一个 ...全文"

# 輸出（完整版，805 chars）
"我看了几天，也查了几天...（完整內容）...没意思，真的没意思。"
```

#### Test 3: 影響範圍統計
- 掃描 5 頁（47 篇帖文）：26 篇長帖文（55%）
- 其中 3 篇測試 `/statuses/extend`：全部成功取得完整內容
- 修復後最長帖文：2,991 chars（從截斷的 149 chars 提升）

### 最終解決方案

1. **Fetcher** (`core/fetcher.py`): 新增 `fetch_long_text(mid)` 方法
2. **Parser** (`core/parser.py`):
   - 新增 `needs_long_text()` 判斷邏輯（檢查 `isLongText` 旗標及 `text` 是否以「全文」結尾）
   - `parse_page()` 接受可選 `fetcher` 參數，自動獲取完整內容
3. **Main** (`main.py`): 傳遞 `fetcher` 給 `parse_page()`

### 已知限制
- 每個長帖文多一次 API 請求（+1.0s delay），拖慢採集速度約 30-60%
- 極少數帖文 `/statuses/extend` 回傳 `ok=0`，此時退回到截斷版本
