# app.py

import streamlit as st
import os, json, asyncio, markdownify, nest_asyncio, traceback, torch
from typing import List
from types import SimpleNamespace
from urllib.parse import urlparse, urljoin

import requests
from bs4 import BeautifulSoup

from transformers import pipeline, AutoTokenizer, AutoModelForSeq2SeqLM
import zipfile, io, time


nest_asyncio.apply()

# ------------------- Paths -------------------
BASE_PATH = os.getcwd()
DOCS_DIR = os.path.join(BASE_PATH, "local_docs")
MD_DIR = os.path.join(BASE_PATH, "scraped_markdown")
DOC_PATH = os.path.join(DOCS_DIR, "stored_docs.json")

os.makedirs(DOCS_DIR, exist_ok=True)
os.makedirs(MD_DIR, exist_ok=True)

# ------------------- Helper: extract content -------------------
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}

def extract_article_text(html):
    soup = BeautifulSoup(html, "html.parser")
    for bad in soup.select("script, style, nav, footer, aside, noscript"):
        bad.decompose()
    md = markdownify.markdownify(str(soup), heading_style="ATX")
    md = "\n".join([line.rstrip() for line in md.splitlines() if line.strip()])
    return md

def fetch_page_sync(url):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        resp.raise_for_status()
        html = resp.text
        md = extract_article_text(html)
        return SimpleNamespace(url=url, markdown=md, content=html)
    except Exception as e:
        return SimpleNamespace(url=url, markdown=f"<!-- error: {e} -->", content="")

def gather_links(html, base_url, limit=10):
    soup = BeautifulSoup(html, "html.parser")
    base = urlparse(base_url).netloc
    links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"])
        if urlparse(href).netloc == base and href not in links:
            links.append(href)
        if len(links) >= limit:
            break
    return links

def fetch_pages_sync(start_url, max_pages):
    visited = set()
    queue = [start_url]
    pages = []

    while queue and len(pages) < max_pages:
        url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)

        p = fetch_page_sync(url)
        pages.append(p)

        if len(pages) < max_pages and p.content:
            links = gather_links(p.content, url, limit=max_pages*2)
            queue.extend([l for l in links if l not in visited])

    return SimpleNamespace(pages=pages)

async def crawl_site_async(url, max_pages):
    return await asyncio.to_thread(fetch_pages_sync, url, max_pages)

# ------------------- JSON Storage -------------------
def save_as_json(docs, append=True):
    all_docs = []

    if append and os.path.exists(DOC_PATH):
        try:
            with open(DOC_PATH, "r", encoding="utf-8") as f:
                all_docs = json.load(f)
        except:
            pass

    all_docs.extend(docs)

    with open(DOC_PATH, "w", encoding="utf-8") as f:
        json.dump(all_docs, f, ensure_ascii=False, indent=2)

    return len(all_docs)

def load_docs():
    if not os.path.exists(DOC_PATH):
        return []
    try:
        with open(DOC_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

# ------------------- UI -------------------
st.set_page_config(page_title="Web → Local JSON + QA Agent", layout="wide")
st.title("🕸 Web → Local JSON + Local QA Agent")

tab1, tab2 = st.tabs(["🕷 Crawl & Store", "🤖 Ask the Agent"])

# --------- Crawl Tab ---------
with tab1:
    st.header("Crawl a page or entire site")

    crawl_mode = st.radio("Extraction Type:", ["Single Page", "Whole Website"])
    url = st.text_input("Enter URL:", value="https://www.bbc.com/")
    save_mode = st.radio("When saving:", ["Overwrite JSON file", "Append to JSON file"])
    do_crawl = st.button("🕷 Crawl & Save")

    if do_crawl:
        if not url.startswith("http"):
            st.warning("Enter a valid URL.")
        else:
            max_pages = 1 if crawl_mode == "Single Page" else 5
            with st.spinner("Crawling website..."):
                try:
                    data = asyncio.run(crawl_site_async(url, max_pages))
                except Exception:
                    st.error("Error while crawling:")
                    st.code(traceback.format_exc())
                    data = None

            if data:
                docs = []
                for p in data.pages:
                    fname = os.path.join(MD_DIR, f"{int(time.time()*1000)}.md")
                    with open(fname, "w", encoding="utf-8") as f:
                        f.write(p.markdown)

                    docs.append({"page_content": p.markdown, "metadata": {"source": p.url}})

                total = save_as_json(docs, append=(save_mode == "Append to JSON file"))
                st.success(f"✅ Stored: {len(docs)} pages. Total documents: {total}")

            stored = load_docs()
            st.write(f"🧾 Total stored documents: *{len(stored)}*")

            if os.path.exists(DOC_PATH):
                with open(DOC_PATH, "rb") as f:
                    st.download_button("⬇ Download stored_docs.json", f, "stored_docs.json")

            if os.listdir(MD_DIR):
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as z:
                    for file in os.listdir(MD_DIR):
                        z.write(os.path.join(MD_DIR, file), file)
                buf.seek(0)
                st.download_button("⬇ Download Markdown ZIP", buf, "markdown.zip")

# --------- QA Tab ---------
with tab2:
    st.header("Ask Questions from Stored Documents")
    docs = load_docs()

    query = st.text_input("Your question:")
    ask = st.button("🔍 Ask")

    if ask:
        if not docs:
            st.warning("No stored documents. Crawl first.")
        else:
            with st.spinner("Searching..."):
                context = "\n\n".join(d["page_content"] for d in docs)[:7000]
                model_name = "google/flan-t5-small"
                tokenizer = AutoTokenizer.from_pretrained(model_name)
                model = AutoModelForSeq2SeqLM.from_pretrained(model_name)

                qa = pipeline("text2text-generation", model=model, tokenizer=tokenizer)
                prompt = f"Use ONLY the context below:\n\n{context}\n\nQuestion: {query}\nAnswer:"
                answer = qa(prompt)[0]['generated_text']

                st.success(answer)