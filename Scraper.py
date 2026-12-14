import os
import re
import hashlib
from collections import deque
from urllib.parse import urljoin, urlparse
from xml.sax.saxutils import escape

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

load_dotenv()
BASE_URL = os.getenv("BASE_URL", "https://prowess.training/")
OUTPUT_DIR = "data/scraped_pdfs"
DEBUG_DIR = "data/debug"
MAX_PAGES = 60
HEADLESS = True              # False karoge to browser dikhega (debug ke liye)
BROWSER_CHANNEL = "msedge"   # "chrome" ya None bhi kar sakte ho

SKIP_EXT = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".mp4", ".webm", ".mp3", ".zip", ".rar", ".doc", ".docx",
    ".xls", ".xlsx", ".ppt", ".pptx", ".css", ".js", ".xml", ".json",
)

CLICK_SELECTORS = (
    "header a, header button, nav a, nav button, "
    "[role=button], [role=link], [role=tab], [class*=nav] a, [class*=menu] a"
)

styles = getSampleStyleSheet()
base_netloc = urlparse(BASE_URL).netloc.replace("www.", "")


def is_valid(url):
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        return False
    if p.netloc.replace("www.", "") != base_netloc:
        return False
    if p.path.lower().endswith(SKIP_EXT):
        return False
    return True


def clean_url(url):
    # normal #anchor hatao, lekin #/route ya #!/route (hash routing) rakho
    if "#" in url:
        base, frag = url.split("#", 1)
        if frag.startswith("/") or frag.startswith("!"):
            return url.rstrip("/")
        url = base
    return url.rstrip("/") if urlparse(url).path not in ("", "/") else url


def safe_name(text):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", text.strip("/") or "home")[:50]


# ---------- browser helpers ----------
def block_media(route):
    if route.request.resource_type == "media":   # sirf video/audio rokte hain
        route.abort()
    else:
        route.continue_()


def wait_for_content(page, timeout=30000):
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    try:
        page.wait_for_function(
            "document.body && document.body.innerText.trim().length > 200",
            timeout=timeout,
        )
    except Exception:
        pass
    page.wait_for_timeout(1500)


def auto_scroll(page):
    page.evaluate(
        """
        async () => {
            await new Promise(resolve => {
                let y = 0;
                const t = setInterval(() => {
                    window.scrollBy(0, 500);
                    y += 500;
                    if (y >= document.body.scrollHeight + 500) { clearInterval(t); resolve(); }
                }, 150);
            });
            window.scrollTo(0, 0);
        }
        """
    )
    page.wait_for_timeout(800)


def get_lines(page):
    auto_scroll(page)
    text = page.evaluate("() => document.body ? document.body.innerText : ''")
    lines, seen = [], set()
    for line in text.splitlines():
        line = line.strip()
        if len(line) >= 2 and line not in seen:
            seen.add(line)
            lines.append(line)
    return lines


def get_hrefs(page):
    try:
        hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
    except Exception:
        hrefs = []
    return {clean_url(h) for h in hrefs if is_valid(h)}


def get_click_labels(page):
    try:
        labels = page.eval_on_selector_all(
            CLICK_SELECTORS,
            "els => els.map(e => (e.innerText || '').trim())",
        )
    except Exception:
        labels = []
    out = []
    for l in labels:
        l = l.split("\n")[0].strip()
        if 2 <= len(l) <= 40 and l not in out:
            out.append(l)
    return out


# ---------- PDF ----------
def build_story(title, url, lines):
    story = [
        Paragraph(escape(title), styles["Heading2"]),
        Paragraph(f"URL: {escape(url)}", styles["Heading5"]),
        Spacer(1, 12),
    ]
    for line in lines:
        words = line.split()
        for i in range(0, len(words), 120):
            story.append(Paragraph(escape(" ".join(words[i:i + 120])), styles["BodyText"]))
        story.append(Spacer(1, 4))
    return story


def save_pdf(story, filename):
    SimpleDocTemplate(filename, pagesize=A4).build(story)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(DEBUG_DIR, exist_ok=True)

    start = clean_url(BASE_URL)
    queue = deque([start])
    queued = {start}
    visited = set()
    tried_labels = set()
    seen_hashes = set()
    combined = []
    saved = 0

    def save_snapshot(title, url, lines):
        nonlocal saved
        if not lines:
            return False
        h = hashlib.md5("\n".join(lines).encode("utf-8")).hexdigest()
        if h in seen_hashes:      # same content dobara save nahi karna
            return False
        seen_hashes.add(h)
        saved += 1
        story = build_story(title, url, lines)
        save_pdf(story, os.path.join(OUTPUT_DIR, f"page_{saved}_{safe_name(title)}.pdf"))
        combined.extend(story)
        combined.append(PageBreak())
        print(f"  Saved: {title} ({sum(len(l) for l in lines)} chars)")
        return True

    with sync_playwright() as p:
        kwargs = {"headless": HEADLESS}
        if BROWSER_CHANNEL:
            kwargs["channel"] = BROWSER_CHANNEL
        browser = p.chromium.launch(**kwargs)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
        )
        page = context.new_page()
        page.route("**/*", block_media)

        while queue and len(visited) < MAX_PAGES:
            url = queue.popleft()
            if url in visited:
                continue
            visited.add(url)

            print(f"\n[{len(visited)}] Opening: {url}")
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
            except Exception as e:
                print(f"  Error: {e}")
                continue
            wait_for_content(page)

            if len(visited) == 1:
                page.screenshot(path=os.path.join(DEBUG_DIR, "home.png"), full_page=True)

            lines = get_lines(page)
            print(f"  Lines: {len(lines)}")
            save_snapshot(urlparse(url).path or "home", url, lines)

            # 1) normal links
            for l in get_hrefs(page):
                if l not in queued:
                    queued.add(l)
                    queue.append(l)

            # 2) menu / buttons ko click karke sections nikalo
            for label in get_click_labels(page):
                if label in tried_labels:
                    continue
                tried_labels.add(label)
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    wait_for_content(page, timeout=15000)
                    page.get_by_text(label, exact=True).first.click(timeout=4000)
                    page.wait_for_timeout(2000)
                    wait_for_content(page, timeout=8000)
                except Exception:
                    continue

                new_url = clean_url(page.url)
                new_lines = get_lines(page)
                print(f"  Click '{label}' -> {new_url} ({len(new_lines)} lines)")
                save_snapshot(label, new_url, new_lines)

                for l in get_hrefs(page):
                    if l not in queued:
                        queued.add(l)
                        queue.append(l)

        browser.close()

    if combined:
        save_pdf(combined, os.path.join(OUTPUT_DIR, "all_pages.pdf"))

    print(f"\nDone! Visited: {len(visited)} | PDFs saved: {saved}")
    print(f"PDFs: {OUTPUT_DIR} | Screenshot: {DEBUG_DIR}/home.png")


if __name__ == "__main__":
    main()