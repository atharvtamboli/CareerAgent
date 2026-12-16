"""Conservative identity. Never use an unscoped numeric ID across boards."""

from urllib.parse import urlsplit, parse_qsl


def norm(s):
    return " ".join((s or "").casefold().split())


def identity(row):
    fields = tuple(norm(row.get(k)) for k in ("company", "title", "location"))
    if any(x in ("", "unknown") for x in fields):
        return None
    url = row.get("apply_url") or row.get("url") or ""
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.fragment:
        return None
    query = tuple(
        (k, v)
        for k, v in parse_qsl(u.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k != "gh_src"
    )
    path = u.path.rstrip("/")
    if path.count("/") < 2 and not any(
        k in ("jobId", "gh_jid") and v for k, v in query
    ):
        return None
    if path.split("/")[-1] in ("jobs", "careers", "apply", "openings") and not query:
        return None
    return fields, u.netloc.lower(), path, query


def cluster(rows):
    groups = {}
    for i, row in enumerate(rows):
        key = identity(row) or ("single", i)
        item = groups.setdefault(key, dict(row, links=[]))
        for link in (row.get("apply_url"), row.get("url")):
            if link and link.startswith("https://") and link not in item["links"]:
                item["links"].append(link)
        if row.get("apply_url"):
            item["apply_url"] = row["apply_url"]
    return list(groups.values())
