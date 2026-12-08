"""Download a document (usually an annual report PDF) and extract its text, following marketing-platform wrappers.

Usage:
  python3 -B scripts/fetch_document.py <url> <output_dir>

Report PDFs are often linked through tracking pages (Pardot `go.` links, HubSpot, email tools) that return a small
HTML page embedding or redirecting to the real file, which WebFetch can't follow. This script downloads the URL and,
if it gets HTML, looks for the document link in it (embed or iframe src, a script redirect, a meta refresh, or a
link ending in .pdf) and follows it, up to three hops.

Writes <output_dir>/<name>.pdf and, if `pdftotext` is installed (poppler), <name>.txt with the layout kept.
Prints the final URL, the page count and the paths. Tables that are images won't be in the text: render those
pages with `pdftoppm -png -r 100 -f <page> -l <page> <pdf> <prefix>` and look at them, or read the PDF with
the Read tool's `pages` option.
"""

import argparse
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PATTERNS = [
    r"""<embed[^>]+src=['"]([^'"]+)['"]""",
    r"""<iframe[^>]+src=['"]([^'"]+)['"]""",
    r"""location\.(?:replace|href)\s*\(?\s*=?\s*['"]([^'"]+)['"]""",
    r"""http-equiv=['"]refresh['"][^>]+url=([^'">\s]+)""",
    r"""href=['"]([^'"]+\.pdf(?:\?[^'"]*)?)['"]""",
]


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) audit-document-fetch"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.geturl(), response.headers.get("Content-Type", ""), response.read()


def find_document_link(html, base):
    for pattern in PATTERNS:
        for match in re.findall(pattern, html, flags=re.IGNORECASE):
            link = urllib.parse.urljoin(base, match.strip())
            if link.startswith("http"):
                return link
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("output_dir")
    args = parser.parse_args()

    url = args.url
    for _ in range(4):
        try:
            final, ctype, body = download(url)
        except Exception as error:  # noqa: BLE001 - report any network failure plainly
            print(f"ERROR could not download {url}: {error}")
            sys.exit(1)
        if body[:5] == b"%PDF-" or "pdf" in ctype.lower():
            break
        link = find_document_link(body.decode(errors="replace"), final)
        if not link or link == url:
            print(f"ERROR {final} returned {ctype or 'unknown type'} with no document link in it")
            sys.exit(1)
        print(f"FOLLOW {final} -> {link}")
        url = link
    else:
        print("ERROR too many hops without reaching a document")
        sys.exit(1)

    if body[:5] != b"%PDF-":
        print(f"ERROR {final} is {ctype}, not a PDF")
        sys.exit(1)

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(urllib.parse.urlparse(final).path).stem or "document")[:80]
    pdf = out / f"{name}.pdf"
    pdf.write_bytes(body)
    print(f"SAVED {pdf} ({len(body) // 1024} KB) from {final}")

    if shutil.which("pdfinfo"):
        info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
        pages = re.search(r"Pages:\s+(\d+)", info)
        print(f"PAGES {pages.group(1) if pages else '?'}")
    if shutil.which("pdftotext"):
        txt = out / f"{name}.txt"
        subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=False)
        print(f"TEXT  {txt} ({txt.stat().st_size // 1024} KB)")
    else:
        print("NOTE  pdftotext not installed (brew install poppler); read the PDF with the Read tool's pages option")


if __name__ == "__main__":
    main()
