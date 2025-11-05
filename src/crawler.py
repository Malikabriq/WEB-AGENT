import requests
from bs4 import BeautifulSoup
from types import SimpleNamespace
from urllib.parse import urlparse, urljoin
import markdownify

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
}

def extract_article_text(html):
    soup = BeautifulSoup(html, "html.parser")
    selectors = ["article", "main", "div[class*='article']", "div[class*='content']"]

    tag = None
    for sel in selectors:
        found = soup.select_one(sel)
        if found and len(found.get_text(strip=True)) > 200:
            tag = found
            break

    if not tag:
        tag = soup.body or soup

    for bad in tag.select("script, style, nav, footer, aside, noscript"):
        bad.decompose()

    md = markdownify.markdownify(str(tag), heading_style="ATX")
    return "\n".join([line.rstrip() for line in md.splitlines() if line.strip()])

def fetch_page(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        r.raise_for_status()
        html = r.text
        md = extract_article_text(html)
        return SimpleNamespace(url=url, content=html, markdown=md)
    except Exception as e:
        return SimpleNamespace(url=url, content="", markdown=f"<!-- fetch error: {e} -->")

def gather_links(html, base_url, limit=10):
    soup = BeautifulSoup(html, "html.parser")
    base = urlparse(base_url).netloc
    links = []

    for a in soup.find_all("a", href=True):
        full = urljoin(base_url, a["href"])
        if urlparse(full).netloc == base:
            full = urlparse(full)._replace(fragment="").geturl()
            if full not in links:
                links.append(full)
        if len(links) >= limit:
            break
    return links

def crawl(start_url, max_pages=1):
    visited, queue, pages = set(), [start_url], []

    while queue and len(pages) < max_pages:
        url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)

        page = fetch_page(url)
        pages.append(page)

        if page.content and len(pages) < max_pages:
            for L in gather_links(page.content, url, limit=max_pages * 2):
                if L not in visited and L not in queue:
                    queue.append(L)

    return SimpleNamespace(pages=pages)