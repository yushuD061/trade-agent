"""Whitelist-first crawler for public foreign-trade company/product pages.

The crawler follows same-domain links, extracts a small stable item contract,
deduplicates by canonical URL/content hash, and writes CSV/JSON artifacts.
It intentionally avoids JavaScript execution and authenticated pages.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import re
import sys
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

# Support both ``python tools/trade_crawler.py`` and running from ``tools``.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.business.trade_workbench_web import validate_public_url


EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(?:\+?\d[\d ()-]{6,}\d)")
PRODUCT_HINTS = ("product", "catalog", "products", "item", "goods", "产品", "产品目录")


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: list[str] = []
        self.text: list[str] = []
        self.links: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "title":
            self._in_title = True
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href.strip())

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        value = " ".join(data.split())
        if value:
            self.text.append(value)
            if self._in_title:
                self.title.append(value)


def _canonical(url: str) -> str:
    clean, _ = urldefrag(url)
    parsed = urlparse(clean)
    path = parsed.path or "/"
    return parsed._replace(fragment="", path=path).geturl().rstrip("/") or clean


def _extract_item(url: str, parser: _PageParser, content: str, depth: int) -> dict:
    text = " ".join(parser.text)
    title = " ".join(parser.title).strip()
    emails = sorted(set(EMAIL_RE.findall(content + " " + text)))
    phones = sorted(set(PHONE_RE.findall(text)))
    links = [urljoin(url, link) for link in parser.links]
    product_links = [link for link in links if any(h in link.lower() for h in PRODUCT_HINTS)]
    return {
        "url": url,
        "title": title,
        "description": text[:500],
        "contact_email": emails[0] if emails else "",
        "contact_phone": phones[0] if phones else "",
        "product_link_count": len(set(product_links)),
        "depth": depth,
        "content_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


DSP_FIELDS = [
    "cateUrl", "cateName", "cateLongName", "productUrl", "productName",
    "productImg", "productImgList", "productInfo", "sourceUrl",
]


def _with_page_size(url: str, page_size: int) -> str:
    """Match the reference spider's ``?n=100`` category request."""
    parsed = urlparse(url)
    query = parsed.query
    query = re.sub(r"(?:^|&)n=\d+", "", query).strip("&")
    query = f"{query}&n={page_size}" if query else f"n={page_size}"
    return parsed._replace(query=query).geturl()


def _absolute(base: str, value: str | None) -> str:
    return urljoin(base, (value or "").strip()) if value else ""


def _clean_html(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


async def crawl_dsprolight(seed_url: str, *, max_categories: int = 100,
                           max_products: int = 1000) -> tuple[list[dict], list[dict]]:
    """Implement the category/list/detail flow from ``dsp.spiders.dsprolight``.

    Selectors intentionally mirror the reference project. The resulting item
    keeps its original field names so it can be loaded by the old CMS pipeline.
    """
    safe_seed = validate_public_url(seed_url)
    domain = urlparse(safe_seed).hostname.lower().rstrip(".")
    is_exportersindia = domain.endswith("exportersindia.com")
    report: list[dict] = []
    products: dict[str, dict] = {}

    async with httpx.AsyncClient(follow_redirects=False, timeout=15,
                                 headers={"User-Agent": "NanoClawDsprolightCrawler/1.0"}) as client:
        async def get_html(url: str) -> tuple[str, str | None]:
            try:
                safe = validate_public_url(url, {domain})
                response = await client.get(safe)
                if response.status_code in {301, 302, 303, 307, 308}:
                    safe = validate_public_url(_absolute(safe, response.headers.get("location")), {domain})
                    response = await client.get(safe)
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").lower()
                if "html" not in content_type and "text/plain" not in content_type:
                    raise ValueError("trade_source_type_unsupported")
                return safe, response.text
            except Exception as exc:
                report.append({"url": url, "status": "failed", "error": getattr(exc, "code", str(exc))})
                return url, None

        category_url, category_html = await get_html(safe_seed)
        if not category_html:
            return [], report
        category_soup = BeautifulSoup(category_html, "html.parser")
        if is_exportersindia:
            category_candidates = category_soup.select("a[href*='/industry/']")
            categories = []
            category_seen: set[str] = set()
            for candidate in category_candidates:
                href = _absolute(category_url, candidate.get("href"))
                if href and href.rstrip("/") != f"https://{domain}/industry" and href not in category_seen:
                    category_seen.add(href); categories.append(candidate)
            categories = categories[:max_categories]
        else:
            categories = category_soup.select("#categories_block_left ul li a")[:max_categories]
        if not categories:
            report.append({"url": category_url, "status": "no_categories", "selector": "#categories_block_left ul li a"})
        for category in categories:
            cate_url = _absolute(category_url, category.get("href"))
            cate_name = _clean_html(category.get_text(" ", strip=True))
            cate_long_name = _clean_html(category.get("title") or cate_name)
            if not cate_url:
                continue
            list_url, list_html = await get_html(_with_page_size(cate_url, 100) if not is_exportersindia else cate_url)
            if not list_html:
                continue
            list_soup = BeautifulSoup(list_html, "html.parser")
            product_nodes = (list_soup.select("div.product-list div.product") if is_exportersindia
                             else list_soup.select("div.products.clearfix ul li"))
            for product in product_nodes:
                if len(products) >= max_products:
                    break
                anchor = (product.select_one("a[href*='/product-detail/']") if is_exportersindia
                          else product.select_one("a"))
                if not anchor or not anchor.get("href"):
                    continue
                product_url = _absolute(list_url, anchor.get("href"))
                if not product_url or urlparse(product_url).hostname != domain:
                    continue
                product_name = _clean_html(anchor.get("title") or anchor.get_text(" ", strip=True))
                image = product.select_one("img")
                list_image = _absolute(list_url, image.get("src") if image else "")
                if is_exportersindia and not product_name:
                    name_node = product.select_one("p a")
                    product_name = _clean_html(name_node.get_text(" ", strip=True) if name_node else (image.get("alt", "") if image else ""))
                detail_url, detail_html = await get_html(product_url)
                if not detail_html:
                    continue
                detail = BeautifulSoup(detail_html, "html.parser")
                if is_exportersindia:
                    main_image = detail.select_one("meta[property='og:image']")
                    bigpic_url = main_image.get("content") if main_image else ""
                    thumbs = [node.get("data-src") or node.get("src") for node in detail.select("img.thumb")]
                    info_node = detail.select_one(".fedeContent") or detail.select_one(".cpd-left")
                else:
                    bigpic = detail.select_one("#bigpic")
                    bigpic_url = bigpic.get("src") if bigpic else ""
                    thumbs = [_absolute(detail_url, node.get("href")) for node in detail.select("#thumbs_list_frame li a[href]")]
                    info_node = detail.select_one("div.more_info_block.clearfix")
                item = {
                    "cateUrl": cate_url,
                    "cateName": cate_name,
                    "cateLongName": cate_long_name,
                    "productUrl": detail_url,
                    "productName": product_name,
                    "productImg": _absolute(detail_url, bigpic_url) or list_image,
                    "productImgList": list(dict.fromkeys(_absolute(detail_url, image) for image in thumbs if image)),
                    "productInfo": str(info_node) if info_node else "",
                    "sourceUrl": detail_url,
                }
                # The reference pipeline updates an existing title instead of inserting it again.
                products[product_url] = item
                report.append({"url": detail_url, "status": "fetched", "type": "product", "productName": product_name})
            if len(products) >= max_products:
                break
    return list(products.values()), report


async def crawl(seed_urls: list[str], *, max_pages: int = 30, max_depth: int = 2,
                concurrency: int = 4) -> tuple[list[dict], list[dict]]:
    if not seed_urls:
        raise ValueError("至少需要一个 --url")
    domains = {urlparse(validate_public_url(url)).hostname.lower().rstrip(".") for url in seed_urls}
    queue = deque((_canonical(url), 0) for url in seed_urls)
    seen: set[str] = set()
    items: list[dict] = []
    report: list[dict] = []
    semaphore = asyncio.Semaphore(max(1, concurrency))

    async with httpx.AsyncClient(follow_redirects=False, timeout=15,
                                 headers={"User-Agent": "NanoClawTradeCrawler/1.0"}) as client:
        while queue and len(seen) < max_pages:
            batch: list[tuple[str, int]] = []
            while queue and len(batch) < concurrency and len(seen) + len(batch) < max_pages:
                url, depth = queue.popleft()
                if url not in seen:
                    seen.add(url)
                    batch.append((url, depth))

            async def fetch(url: str, depth: int) -> tuple[str, int, dict | None, str | None]:
                async with semaphore:
                    try:
                        safe = validate_public_url(url, domains)
                        response = await client.get(safe)
                        if response.status_code in {301, 302, 303, 307, 308}:
                            target = validate_public_url(urljoin(safe, response.headers.get("location", "")), domains)
                            response = await client.get(target)
                            safe = target
                        response.raise_for_status()
                        content_type = response.headers.get("content-type", "").lower()
                        if "html" not in content_type and "text/plain" not in content_type:
                            return url, depth, None, "trade_source_type_unsupported"
                        parser = _PageParser(); parser.feed(response.text)
                        return safe, depth, {"parser": parser, "content": response.text}, None
                    except Exception as exc:  # errors are recorded per URL and do not abort a batch
                        return url, depth, None, getattr(exc, "code", type(exc).__name__)

            results = await asyncio.gather(*(fetch(url, depth) for url, depth in batch))
            for url, depth, page, error in results:
                if error:
                    report.append({"url": url, "depth": depth, "status": "failed", "error": error})
                    continue
                parser = page["parser"]; content = page["content"]
                item = _extract_item(url, parser, content, depth)
                if not any(existing["content_hash"] == item["content_hash"] for existing in items):
                    items.append(item)
                report.append({"url": url, "depth": depth, "status": "fetched", "content_hash": item["content_hash"]})
                if depth < max_depth:
                    for link in parser.links:
                        target = _canonical(urljoin(url, link))
                        host = urlparse(target).hostname or ""
                        if host.lower().rstrip(".") in domains and target not in seen:
                            queue.append((target, depth + 1))
    return items, report


async def run(args: argparse.Namespace) -> dict:
    mode = getattr(args, "mode", "generic")
    if mode == "dsprolight":
        items, report = await crawl_dsprolight(args.url[0], max_categories=args.max_categories,
                                               max_products=args.max_products)
        fields = DSP_FIELDS
        filenames = ("products.csv", "products.json", "crawl_report.json")
    else:
        items, report = await crawl(args.url, max_pages=args.max_pages, max_depth=args.max_depth,
                                    concurrency=args.concurrency)
        fields = ["url", "title", "description", "contact_email", "contact_phone", "product_link_count", "depth", "content_hash"]
        filenames = ("trade_items.csv", "trade_items.json", "crawl_report.json")
    out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
    with (out / filenames[0]).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(items)
    (out / filenames[1]).write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / filenames[2]).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"count": len(items), "failed": sum(row["status"] == "failed" for row in report),
            "outputs": [str(out / name) for name in filenames]}


def main() -> int:
    parser = argparse.ArgumentParser(description="按 dsprolight 的分类、列表、详情流程采集外贸产品")
    parser.add_argument("--url", action="append", required=True, help="起始 URL，可重复传入")
    parser.add_argument("--mode", choices=("dsprolight", "generic"), default="dsprolight")
    parser.add_argument("--output-dir", default="outputs/trade-crawl")
    parser.add_argument("--max-categories", type=int, default=100)
    parser.add_argument("--max-products", type=int, default=1000)
    parser.add_argument("--max-pages", type=int, default=30)
    parser.add_argument("--max-depth", type=int, default=2)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(args)), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
