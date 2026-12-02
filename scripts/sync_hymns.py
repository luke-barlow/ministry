import os
import sys
import re
import time
import requests

PROJECT_ID = os.environ["SUPABASE_PROJECT_ID"].strip()
SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"].strip()

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal"
}

def clean_line(text):
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    return text.replace("~", "'").replace("¬", "'").replace("*", "").strip()

def parse_hymn_file(filepath):
    filename = os.path.basename(filepath)
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        lines = [l.rstrip("\r\n") for l in f]

    hymnbook = filename.replace(".txt", "").upper()
    rows = []

    current_num = None
    current_author = ""
    current_meter = ""
    stanza_lines = []

    def flush_hymn():
        if current_num is None and not stanza_lines:
            return
        raw_lyrics = "\n".join(stanza_lines).strip()
        raw_lyrics = re.sub(r"\n{3,}", "\n\n", raw_lyrics)
        if not raw_lyrics:
            return
        first_line = ""
        for ln in stanza_lines:
            stripped = re.sub(r"^\d+[\.\)]\s*", "", ln).strip()
            if stripped:
                first_line = stripped
                break

        rows.append({
            "file_name": filename,
            "hymnbook": hymnbook,
            "hymn_number": current_num or "",
            "first_line": first_line,
            "author": current_author,
            "meter": current_meter,
            "lyrics": raw_lyrics
        })

    for line in lines:
        s = line.strip()
        if s.startswith("{#") and s.endswith("}"):
            hymnbook = clean_line(s[2:-1]) or hymnbook
            continue
        if s.startswith(("¦", "<sup>", "$", "|")):
            continue

        m_num = re.match(r"^(?:\{(\d+[a-z]?)\}|#(\d+[a-z]?)|(\d+[a-z]?)\.?)$", s, re.IGNORECASE)
        if m_num:
            flush_hymn()
            current_num = m_num.group(1) or m_num.group(2) or m_num.group(3)
            current_author = ""
            current_meter = ""
            stanza_lines = []
            continue

        if s.startswith("@"):
            current_author = clean_line(s.lstrip("@"))
            continue
        if re.match(r"^[\d\.\s]+(?:D\.?|Trochaic|Iambic|C\.M\.|L\.M\.|S\.M\.)$", s, re.IGNORECASE):
            current_meter = clean_line(s)
            continue

        if s == "":
            if stanza_lines and stanza_lines[-1] != "":
                stanza_lines.append("")
        else:
            stanza_lines.append(clean_line(s))

    flush_hymn()
    return rows

def post_with_retry(url, batch, filename):
    for attempt in range(4):
        resp = requests.post(url, headers=HEADERS, json=batch, timeout=30)
        if resp.ok:
            return
        print(f"Retry {attempt + 1} on {filename} ({resp.status_code}): {resp.text[:150]}")
        time.sleep(2 * (attempt + 1))
    resp.raise_for_status()

def sync_hymn_file(filepath):
    filename = os.path.basename(filepath)
    print(f"Syncing hymn file {filename}...")

    del_url = f"{SUPABASE_URL}/rest/v1/hymns?file_name=eq.{filename}"
    for attempt in range(3):
        r = requests.delete(del_url, headers=HEADERS, timeout=30)
        if r.ok:
            break
        time.sleep(2)
    r.raise_for_status()

    if os.path.exists(filepath):
        rows = parse_hymn_file(filepath)
        if not rows:
            print(f"No hymns parsed from {filename}.")
            return

        ins_url = f"{SUPABASE_URL}/rest/v1/hymns"
        for i in range(0, len(rows), 50):
            batch = rows[i:i + 50]
            post_with_retry(ins_url, batch, filename)
            time.sleep(0.1)

        print(f"Uploaded {len(rows)} hymns from {filename}.")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            if f.endswith(".txt") and "/hymn" in f.replace("\\", "/").lower():
                sync_hymn_file(f)
    else:
        target_dir = "upstream_repo"
        found = 0
        for root, _, files in os.walk(target_dir):
            norm_root = root.replace("\\", "/").lower()
            if "/hymn" not in norm_root:
                continue
            for f in sorted(files):
                if f.endswith(".txt"):
                    found += 1
                    sync_hymn_file(os.path.join(root, f))
        print(f"Finished syncing {found} hymn files.")
