"""URL to Markdown through SpecStream, by its own Extract API or by the Firecrawl and Jina Reader routes it answers.

    python url2md.py https://example.com/pricing                       one page to stdout
    python url2md.py https://example.com/pricing --via firecrawl       the same page through the Firecrawl v2 scrape route
    python url2md.py https://example.com/pricing --via jina            the same page through the Jina Reader route
    python url2md.py --from urls.txt --out pages/                      many pages, 20 per call, one .md file each

$0.80 per 1,000 pages on every route. Reads SPECSTREAM_API_KEY. Standard library only, Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("SPECSTREAM_API_BASE", "https://api.specstream.ai")
USER_AGENT = "firecrawl-jina-reader-dropin-specstream/1.0"


class ReadError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


def _message(body) -> str:
    if isinstance(body, dict):
        for value in (body.get("error"), body.get("message"), (body.get("detail") or {}).get("error") if isinstance(body.get("detail"), dict) else body.get("detail")):
            if isinstance(value, dict):
                value = value.get("message")
            if isinstance(value, str) and value:
                return value
    return "request failed"


def _call(method: str, path: str, key: str, body: dict | None = None, accept: str = "application/json"):
    if not key:
        raise SystemExit("Set SPECSTREAM_API_KEY. Create a key under Agents & API at https://specstream.ai/workspace")
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {key}", "Accept": accept, "User-Agent": USER_AGENT}
    if data:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=90) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            body = json.loads(raw)
        except ValueError:
            body = raw.decode(errors="replace")[:300]
        raise ReadError(error.code, _message(body) if isinstance(body, dict) else body) from None
    return json.loads(raw) if accept == "application/json" else raw.decode()


def extract(urls: list[str], key: str) -> list[dict]:
    """POST /v1/extract: 1 to 20 pages a call. Each item: url, status, title, markdown, published."""
    reply = _call("POST", "/v1/extract", key, {"urls": urls[:20], "format": "markdown"})
    return [{"url": p.get("url") or "", "status": p.get("status") or "", "title": p.get("title") or "",
             "markdown": p.get("text") or "", "published": p.get("published") or ""} for p in (reply.get("data") or {}).get("results") or []]


def firecrawl_scrape(url: str, key: str) -> dict:
    """POST /firecrawl/v2/scrape, Firecrawl's own request and reply: data.markdown and data.metadata."""
    reply = _call("POST", "/firecrawl/v2/scrape", key, {"url": url, "formats": ["markdown"]})
    data = reply.get("data") or {}
    meta = data.get("metadata") or {}
    return {"url": meta.get("sourceURL") or url, "status": "ok" if data.get("markdown") else "empty",
            "title": meta.get("title") or "", "markdown": data.get("markdown") or "", "published": ""}


def jina_read(url: str, key: str) -> dict:
    """GET /jina/<url>, Jina Reader's own address form, with its JSON reply: data.title, data.url, data.content."""
    reply = _call("GET", "/jina/" + url, key)
    data = reply.get("data") or {}
    return {"url": data.get("url") or url, "status": "ok" if data.get("content") else "empty",
            "title": data.get("title") or "", "markdown": data.get("content") or "", "published": ""}


def filename(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    stem = re.sub(r"[^A-Za-z0-9]+", "-", f"{parts.hostname or ''}{parts.path}").strip("-").lower() or "page"
    return stem[:120] + ".md"


def as_file(page: dict) -> str:
    head = "\n".join(f"{k}: {json.dumps(page[k])}" for k in ("url", "title", "status", "published") if page.get(k))
    return f"---\n{head}\n---\n\n{page['markdown']}\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="URL to Markdown through SpecStream")
    parser.add_argument("url", nargs="?")
    parser.add_argument("--via", choices=["extract", "firecrawl", "jina"], default="extract")
    parser.add_argument("--from", dest="source", help="a file with one URL per line")
    parser.add_argument("--out", help="a folder for one .md file per page")
    args = parser.parse_args(argv)
    urls = [args.url] if args.url else []
    if args.source:
        with open(args.source, encoding="utf-8") as handle:
            urls += [line.strip() for line in handle if line.strip() and not line.startswith("#")]
    if not urls:
        parser.error("give a URL or --from a file")
    key = os.environ.get("SPECSTREAM_API_KEY", "")
    pages = []
    try:
        if args.via == "extract":
            for start in range(0, len(urls), 20):
                pages += extract(urls[start:start + 20], key)
        else:
            read = firecrawl_scrape if args.via == "firecrawl" else jina_read
            pages = [read(url, key) for url in urls]
    except ReadError as error:
        print(error, file=sys.stderr)
        return 1
    if args.out:
        os.makedirs(args.out, exist_ok=True)
        for page in pages:
            path = os.path.join(args.out, filename(page["url"]))
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(as_file(page))
            print(f"{page['status']:<10} {path}", file=sys.stderr)
    else:
        for page in pages:
            if page["status"] != "ok":
                print(f"{page['url']}: {page['status']}", file=sys.stderr)
            else:
                print(page["markdown"])
    ok = sum(p["status"] == "ok" for p in pages)
    print(f"{ok} of {len(pages)} pages read", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
