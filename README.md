# Weibo Fetcher

Automated post collector for Sina Weibo via the mobile API (`m.weibo.cn`). Supports OR keyword search, date-range filtering, and count-based collection. Outputs structured CSV files.

## Installation

```bash
git clone <repo-url>
cd outputs/get_weibo_info

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
playwright install chromium
```

## Usage

### Count mode (ignores dates)

```bash
python -m main -k '["跨性别","LGBTQ"]' -n 50000
```

### Date range mode

```bash
python -m main -k '["跨性别"]' -s "20200101" -e "20260101"
```

### Arguments

| Argument | Alias | Type | Required | Description |
|----------|-------|------|----------|-------------|
| `-k` | `--keywords` | JSON string array | Yes | Keyword list, e.g. `["跨性别","LGBTQ"]` |
| `-s` | `--start-date` | YYYYMMDD | No | Start date (mutually exclusive with `-n`) |
| `-e` | `--end-date` | YYYYMMDD | No | End date (mutually exclusive with `-n`) |
| `-n` | `--count` | int | No | Number of posts to collect (mutually exclusive with dates) |

## Output

```
data/raw/<YYMMDD-hhmmss-+0800-Keywords>/
└── weibo_YYMMDD-hhmmss-+0800.csv
```

CSV schema:

| Field | Type | Description |
|-------|------|-------------|
| `published_at` | `str` | Post timestamp (YYYY-MM-DD HH:mm:ss), may be empty |
| `author` | `str` | Author's display name |
| `author_uid` | `str` | Author's numeric UID |
| `contents` | `str` | Post body text (HTML stripped) |

## Notes

- **First run**: launches Playwright Chromium to bootstrap visitor cookies (~10s)
- **Subsequent runs**: reuse cached cookies from `visitor_cookies.json`, no browser needed
- Expired cookies are refreshed automatically
- Requests are spaced 1.5s apart to minimise risk of rate limiting
- Each keyword collects up to ~150 pages (~1500 posts); stop early when target is reached

## Dependencies

- Python 3.10+
- curl_cffi — TLS fingerprint impersonation
- Playwright — visitor cookie bootstrap
