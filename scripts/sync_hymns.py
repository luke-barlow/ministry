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
        # Preserve stanza breaks (\n\n) and line breaks (\n)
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

        # Detect hymn header markers like {102}, #102, or standalone number line
        m_num = re.match(r"^(?:\{(\d+[a-z]?)\}|#(\d+[a-z]?)|(\d+[a-z]?)\.?)$", s, re.IGNORECASE)
        if m_num:
            flush_hymn()
            current_num = m_num.group(1) or m_num.group(2) or m_num.group(3)
            current_author = ""
            current_meter = ""
            stanza_lines = []
            continue

        # Detect meter / author lines (e.g. "8.8.8.8." or "@Author Name")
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

def sync_hymn_file(filepath):
    filename = os.path.basename(filepath)
    print(f"Syncing hymn file {filename}...")

    del_url = f"{SUPABASE_URL}/rest/v1/hymns?file_name=eq.{filename}"
    requests.delete(del_url, headers=HEADERS, timeout=30).raise_for_status()

    rows = parse_hymn_file(filepath)
    if not rows:
        print(f"No hymns parsed from {filename}.")
        return

    ins_url = f"{SUPABASE_URL}/rest/v1/hymns"
    for i in range(0, len(rows), 50):
        batch = rows[i:i + 50]
        r = requests.post(ins_url, headers=HEADERS, json=batch, timeout=30)
        r.raise_for_status()
        time.sleep(0.1)

    print(f"Uploaded {len(rows)} hymns from {filename}.")

if __name__ == "__main__":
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
