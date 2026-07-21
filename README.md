# 微博帖文採集器 Weibo Fetcher

## 概述

基於 Sina Weibo 行動端 API (`m.weibo.cn`) 的全自動帖文採集腳本。支援關鍵詞 OR 檢索、日期範圍過濾、指定數量採集，輸出結構化 CSV 檔案。

## 安裝

```bash
git clone <repo-url>
cd outputs/get_weibo_info

# 建立虛擬環境
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
playwright install chromium
```

## 使用方法

### 模式一：指定數量（無視日期）

```bash
python -m main -k '["跨性別者","同性戀","LGBTQ"]' -n 50000
```

### 模式二：日期範圍

```bash
python -m main -k '["跨性別者"]' -s "20200101" -e "20260101"
```

### 參數說明

| 參數 | 別名 | 類型 | 必填 | 說明 |
|------|------|------|------|------|
| `-k` | `--keywords` | JSON 陣列字串 | 是 | 關鍵詞列表，例如 `["跨性別者","LGBTQ"]` |
| `-s` | `--start-date` | YYYYMMDD | 否 | 起始日期（與 `-n` 互斥） |
| `-e` | `--end-date` | YYYYMMDD | 否 | 終止日期（與 `-n` 互斥） |
| `-n` | `--count` | 整數 | 否 | 採集帖文數量（與日期範圍互斥） |

## 輸出格式

```
data/raw/<YYMMDD-hhmmss-+0800-Keywords>/
└── weibo_YYMMDD-hhmmss-+0800.csv
```

CSV 欄位：

| 欄位 | 類型 | 說明 |
|------|------|------|
| `published_at` | `str` | 發布日期（YYYY-MM-DD HH:mm:ss），可為空 |
| `author` | `str` | 作者顯示名稱 |
| `author_uid` | `str` | 作者 UID |
| `contents` | `str` | 帖文文字內容（已清理 HTML） |

## 注意事項

- **首次執行**會自動啟動 Playwright Chromium 獲取訪客 Cookie，約需 10 秒
- **後續執行**會重用快取的 Cookie（`visitor_cookies.json`），免啟動瀏覽器
- Cookie 失效時會自動重新獲取
- 每次 API 請求間隔 2.5 秒以降低風控風險
- 每個關鍵詞最多採集 20 頁（約 200 條）

## 依賴

- Python 3.10+
- curl_cffi (TLS 指紋偽裝)
- Playwright (Cookie 引導)
