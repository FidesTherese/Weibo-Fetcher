def merge(posts_list: list[list[dict]]) -> list[dict]:
    seen = set()
    result = []
    for batch in posts_list:
        for post in batch:
            mid = post.get("mid", "")
            if mid and mid not in seen:
                seen.add(mid)
                result.append(post)
    return result
