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

def clean_text(text):
    # Strip HTML tags like <li>, </li>, <sup>
    text = re.sub(r"<[^>]+>", "", text)
    # Remove null bytes and control characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Replace ~ and ¬ with standard possessive apostrophe and remove italics asterisks
    text = text.replace("~", "'").replace("¬", "'").replace("*", "")
    return re.sub(r"\s+", " ", text).strip()

def is_article_title(line):
    line_clean = re.sub(r"<[^>]+>", "", line).strip()
    if len(line_clean) < 3 or line_clean in ("PREFATORY NOTE", "*NOTE*"):
        return False
    if line_clean.startswith(("{", "$", "|", "@", "¦")) or line_clean.endswith(","):
        return False
    letters_and_dots = [c for c in line_clean if c.isalpha() or c == "."]
    if not letters_and_dots:
        return False
    upper_count = sum(1 for c in letters_and_dots if c.isupper())
    return (upper_count / len(letters_and_dots)) > 0.70

def parse_file(filepath):
    filename = os.path.basename(filepath)
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        lines = [l.rstrip("\r\n") for l in f]

    volume_title = filename.replace(".txt", "")
    article_group = ""
    location_date = ""
    article_title = "General"
    scriptures_read = ""
    current_page = "0"
    buffer_text = []
    buffer_start_page = "0"
    rows = []

    def flush_buffer():
        if not buffer_text:
            return
        full_text = clean_text(" ".join(buffer_text))
        if len(full_text) < 40:
            buffer_text.clear()
            return

        chunk_size = 2500
        for i in range(0, len(full_text), chunk_size):
            chunk = full_text[i:i + chunk_size]
            chunk_refs = re.findall(r"@([1-3]?\s?[A-Za-z]+\s+\d+(?::[\d,\-]+)?)", chunk)
            rows.append({
                "file_name": filename,
                "volume_title": volume_title,
                "article_group": article_group,
                "location_date": location_date,
                "article_title": article_title,
                "page": buffer_start_page,
                "scriptures_read": scriptures_read,
                "inline_verses": ", ".join(dict.fromkeys(chunk_refs)),
                "content": chunk.replace("@", "")
            })
        buffer_text.clear()

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("{#") and line.endswith("}"):
            flush_buffer()
            volume_title = clean_text(line[2:-1])
            i += 1
        elif re.match(r"^\{(\d+)\}$", line):
            current_page = re.match(r"^\{(\d+)\}$", line).group(1)
            if not buffer_text:
                buffer_start_page = current_page
            i += 1
        elif line.startswith("$"):
            flush_buffer()
            article_group = clean_text(line[1:])
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("|"):
                loc_raw = lines[i + 1].strip().strip("|").strip()
                location_date = clean_text(loc_raw.replace("|", " • "))
                i += 3
            else:
                i += 1
        elif line.startswith(("¦", "<sup>")):
            i += 1
        elif is_article_title(line):
            flush_buffer()
            article_title = clean_text(line)
            buffer_start_page = current_page
            scriptures_read = ""
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("@"):
                refs = [clean_text(r).lstrip("@") for r in lines[i + 1].split(";") if r.strip()]
                scriptures_read = ", ".join(refs)
                i += 2
            else:
                i += 1
        else:
            if line:
                if not buffer_text:
                    buffer_start_page = current_page
                buffer_text.append(line)
            i += 1

    flush_buffer()
    return rows

def post_with_retry(url, batch, filename):
    for attempt in range(4):
        resp = requests.post(url, headers=HEADERS, json=batch, timeout=30)
        if resp.ok:
            return
        print(f"Retry {attempt + 1} on {filename} ({resp.status_code}): {resp.text[:150]}")
        time.sleep(2 * (attempt + 1))
    resp.raise_for_status()

def get_existing_files():
    existing = set()
    offset = 0
    page_size = 1000
    while True:
        url = f"{SUPABASE_URL}/rest/v1/ministry_readings?select=file_name&order=id.asc&limit={page_size}&offset={offset}"
        r = requests.get(url, headers=HEADERS, timeout=30)
        if not r.ok:
            break
        data = r.json()
        if not data:
            break
        for row in data:
            existing.add(row["file_name"])
        if len(data) < page_size:
            break
        offset += page_size
    return existing

def sync_file(filepath):
    filename = os.path.basename(filepath)
    print(f"Syncing {filename}...")

    del_url = f"{SUPABASE_URL}/rest/v1/ministry_readings?file_name=eq.{filename}"
    for attempt in range(3):
        r = requests.delete(del_url, headers=HEADERS, timeout=30)
        if r.ok:
            break
        time.sleep(2)
    r.raise_for_status()

    if os.path.exists(filepath):
        rows = parse_file(filepath)
        ins_url = f"{SUPABASE_URL}/rest/v1/ministry_readings"
        for i in range(0, len(rows), 25):
            batch = rows[i:i + 25]
            post_with_retry(ins_url, batch, filename)
            time.sleep(0.1)
        print(f"Uploaded {len(rows)} chunks for {filename}.")

if __name__ == "__main__":
    if "--all" in sys.argv:
        existing = get_existing_files()
        print(f"Skipping {len(existing)} already-synced files...")
        target_dir = "upstream_repo"
        for root, _, files in os.walk(target_dir):
            if "dev/text/ministry" not in root.replace("\\", "/"):
                continue
            for f in sorted(files):
                if f.endswith(".txt") and f not in existing:
                    sync_file(os.path.join(root, f))
    else:
        for f in sys.argv[1:]:
            if f.endswith(".txt") and "dev/text/ministry" in f.replace("\\", "/"):
                sync_file(f)
