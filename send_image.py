import base64
import csv
import io
import os
import urllib.request
from playwright.sync_api import sync_playwright

SPREADSHEET_ID = "1uXRO3C6tputyZsnoye7_3nZlEBPaUXaqH7_ROJBS9hs"
GID = "1685888951"
SEATALK_WEBHOOK = os.environ.get(
    "SEATALK_WEBHOOK_URL",
    "https://openapi.seatalk.io/webhook/group/GRBOBj1cSWKEOSFKotrRcQ",
)

CSV_URL = (
    f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export"
    f"?format=csv&gid={GID}&range=A1:P18"
)


def fetch_rows():
    req = urllib.request.Request(CSV_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw_text = resp.read().decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(raw_text))
    return [row for row in reader if any(cell.strip() for cell in row)]


def clean_cell(val: str) -> str:
    s = (val or "").strip()
    if s in ("", "#VALUE!", "#DIV/0!", "#N/A", "#REF!"):
        return "-"
    return s


def build_html(rows):
    html_rows = []
    for r_idx, row in enumerate(rows):
        is_header = r_idx == 0
        tag = "th" if is_header else "td"
        cells = []
        for c_idx in range(16):
            val = clean_cell(row[c_idx] if c_idx < len(row) else "")
            align = "center" if is_header else ("left" if c_idx <= 1 else "right")
            bg = "#1e3a6e" if is_header else ("#f8fafc" if r_idx % 2 == 0 else "#ffffff")
            fg = "#ffffff" if is_header else "#111827"
            fw = "700" if is_header else "400"
            escaped = (
                val.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
            )
            cells.append(
                f"<{tag} style='background:{bg};color:{fg};font-weight:{fw};"
                f"text-align:{align};border:1px solid #cbd5e1;padding:5px 8px;white-space:nowrap;'>"
                f"{escaped}</{tag}>"
            )
        html_rows.append("<tr>" + "".join(cells) + "</tr>")

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:12px;background:#ffffff;font-family:Arial,sans-serif;font-size:11px;">
  <div id="capture" style="display:inline-block;background:#ffffff;">
    <table style="border-collapse:collapse;">
      {"".join(html_rows)}
    </table>
  </div>
</body>
</html>"""


def html_to_png_bytes(html: str) -> bytes:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
        page.set_content(html, wait_until="load")
        png_bytes = page.locator("#capture").screenshot(type="png")
        browser.close()
    return png_bytes


def send_png_to_seatalk(png_bytes: bytes):
    b64_str = base64.b64encode(png_bytes).decode("ascii")
    if len(b64_str) > 5 * 1024 * 1024:
        raise RuntimeError("Ukuran gambar Base64 melebihi batas 5 MB SeaTalk.")

    payload = (
        '{"tag":"image","image_base64":{"content":"' + b64_str + '"}}'
    ).encode("utf-8")

    req = urllib.request.Request(
        SEATALK_WEBHOOK,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        print("SeaTalk status:", resp.status, resp.read().decode("utf-8", errors="replace"))


def main():
    rows = fetch_rows()
    if len(rows) < 2:
        raise RuntimeError("Data sheet kosong atau tidak bisa diakses.")
    html = build_html(rows)
    png_bytes = html_to_png_bytes(html)
    send_png_to_seatalk(png_bytes)


if __name__ == "__main__":
    main()
