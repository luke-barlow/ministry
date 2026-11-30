import os
import sys
import re
import requests

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]
HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal"
}

def clean_text(text):
    text = text.replace("~", "'").replace("¬", "'").replace("*", "")
    return re.sub(r"\s+", " ", text).strip()

def is_article_title(line):
    line_clean = line.strip()
    if len(line_clean) < 3 or line_clean in ("PREFATORY NOTE", "*NOTE*"):
        return False
    if line_clean.startswith(("{", "$", "|", "@", "¦", "<sup>")):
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

        chunk_size = 1200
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
            if i + 1 < len(lines) and ("@" in lines[i + 1] or ";" in lines[i + 1]):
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

def sync_file(filepath):
    filename = os.path.basename(filepath)
    print(f"Syncing {filename}...")

    # Delete existing rows for this file
    del_url = f"{SUPABASE_URL}/rest/v1/ministry_readings?file_name=eq.{filename}"
    requests.delete(del_url, headers=HEADERS).raise_for_status()

    # If file exists, parse & insert in batches of 500
    if os.path.exists(filepath):
        rows = parse_file(filepath)
        ins_url = f"{SUPABASE_URL}/rest/v1/ministry_readings"
        for i in range(0, len(rows), 500):
            batch = rows[i:i + 500]
            requests.post(ins_url, headers=HEADERS, json=batch).raise_for_status()
        print(f"Uploaded {len(rows)} chunks for {filename}.")

if __name__ == "__main__":
    # Run with '--all' for initial load, or pass specific file paths for incremental updates
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        for root, _, files in os.walk("dev/text/ministry"):
            for f in sorted(files):
                if f.endswith(".txt"):
                    sync_file(os.path.join(root, f))
    else:
        for f in sys.argv[1:]:
            if f.endswith(".txt") and "dev/text/ministry" in f:
                sync_file(f)
