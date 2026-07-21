import argparse, re

DATE_PATTERN = re.compile(r"^\d{8}$")

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="weibo-fetcher", description="Weibo post collector")
    p.add_argument("-k", "--keywords", required=True, type=str,
                   help='Keyword list, e.g. ["跨性別者","同性戀"]')
    p.add_argument("-s", "--start-date", type=str, default=None,
                   help="Start date YYYYMMDD")
    p.add_argument("-e", "--end-date", type=str, default=None,
                   help="End date YYYYMMDD")
    p.add_argument("-n", "--count", type=int, default=None,
                   help="Number of posts to collect (ignores dates)")
    args = p.parse_args(argv)

    # Parse keywords from JSON-like string
    import ast
    try:
        kw_list = ast.literal_eval(args.keywords)
    except Exception:
        kw_list = [args.keywords]
    if not isinstance(kw_list, list):
        kw_list = [str(kw_list)]
    args.keywords = [str(k) for k in kw_list]

    # Validate: either date range OR -n, not both
    has_dates = args.start_date is not None or args.end_date is not None
    has_count = args.count is not None

    if has_dates and has_count:
        p.error("Cannot use both date range (-s/-e) and count (-n). Pick one.")

    if has_dates:
        if args.start_date and not DATE_PATTERN.match(args.start_date):
            p.error(f"start-date must be YYYYMMDD, got {args.start_date}")
        if args.end_date and not DATE_PATTERN.match(args.end_date):
            p.error(f"end-date must be YYYYMMDD, got {args.end_date}")

    if has_count and args.count < 1:
        p.error("count must be >= 1")

    return args
