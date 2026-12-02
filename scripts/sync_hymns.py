import os
import sys
import json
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

LANG_NAMES = {
    "":    "English (1962/1973)",
    "_de": "German (Deutsch)",
    "_it": "Italian (Italiano)",
    "_fr": "French (Français)",
    "_es": "Spanish (Español)",
    "_nl": "Dutch (Nederlands)",
    "_sv": "Swedish (Svenska)"
}

def safe_int(val):
    try:
        return int(str(val).strip())
    except Exception:
        return 999999

def parse_hymns_json(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        root_data = json.load(f)

    tables = {}
    for entry in root_data:
        if isinstance(entry, dict) and entry.get("type") == "table":
            tables[entry["name"]] = entry.get("data", [])

    # 1. Build author_id -> fullname lookup
    authors_map = {}
    for row in tables.get("authors", []):
        aid = str(row.get("id", "")).strip()
        name = (row.get("fullname") or "").strip()
        if aid and name and name.lower() not in ("unknown", "anonymous"):
            authors_map[aid] = name
        elif aid and name:
            authors_map[aid] = name

    all_rows = []

    # 2. Find every hymn_line* table (hymn_line, hymn_line_de, hymn_line_it, etc.)
    for tname, line_rows in tables.items():
        if not tname.startswith("hymn_line"):
            continue
        suffix = tname[len("hymn_line"):]  # "", "_de", "_it", etc.
        book_label = LANG_NAMES.get(suffix, f"Hymns ({suffix.lstrip('_').upper()})")
        meta_table = tables.get(f"hymn{suffix}", tables.get("hymn", []))

        # Map hymn_no -> {meter, author}
        meta_map = {}
        for m in meta_table:
            hno = str(m.get("hymn_no", "")).strip()
            aid = str(m.get("author_id", "")).strip()
            meta_map[hno] = {
                "meter": (m.get("meter") or "").strip(),
                "author": authors_map.get(aid, "")
            }

        # Group lines by hymn_no -> vers_no -> [(line_no, line_text)]
        grouped = {}
        for lr in line_rows:
            hno = str(lr.get("hymn_no", "")).strip()
            vno = safe_int(lr.get("vers_no", 1))
            lno = safe_int(lr.get("line_no", 1))
            txt = (lr.get("line_text") or "").strip()
            if not hno or not txt:
                continue
            grouped.setdefault(hno, {}).setdefault(vno, []).append((lno, txt))

        # Assemble sorted stanzas for each hymn
        for hno in sorted(grouped.keys(), key=safe_int):
            verses_dict = grouped[hno]
            stanzas = []
            first_line = ""
            for vno in sorted(verses_dict.keys()):
                sorted_lines = [t for _, t in sorted(verses_dict[vno], key=lambda x: x[0])]
                if not first_line and sorted_lines:
                    first_line = sorted_lines[0]
                stanzas.append("\n".join(sorted_lines))

            lyrics = "\n\n".join(stanzas).strip()
            if not lyrics:
                continue

            meta = meta_map.get(hno, {})
            all_rows.append({
                "file_name": f"hymns{suffix}.json",
                "hymnbook": book_label,
                "hymn_number": hno,
                "first_line": first_line,
                "author": meta.get("author", ""),
                "meter": meta.get("meter", ""),
                "lyrics": lyrics
            })

    return all_rows

def post_with_retry(url, batch):
    for attempt in range(4):
        resp = requests.post(url, headers=HEADERS, json=batch, timeout=30)
        if resp.ok:
            return
        print(f"Retry {attempt + 1} ({resp.status_code}): {resp.text[:150]}")
        time.sleep(2 * (attempt + 1))
    resp.raise_for_status()

def sync_all_hymns():
    target_path = os.path.join("upstream_repo", "dev", "text", "hymns", "hymns.json")
    if not os.path.exists(target_path):
        # Fallback search if path differs
        for root, _, files in os.walk("upstream_repo"):
            if "hymns.json" in files:
                target_path = os.path.join(root, "hymns.json")
                break

    print(f"Parsing {target_path}...")
    rows = parse_hymns_json(target_path)
    print(f"Parsed {len(rows)} hymns across all languages. Clearing old rows...")

    # Clear existing hymns table rows cleanly
    del_url = f"{SUPABASE_URL}/rest/v1/hymns?id=gt.0"
    requests.delete(del_url, headers=HEADERS, timeout=30).raise_for_status()

    ins_url = f"{SUPABASE_URL}/rest/v1/hymns"
    for i in range(0, len(rows), 50):
        batch = rows[i:i + 50]
        post_with_retry(ins_url, batch)
        time.sleep(0.1)

    print(f"Successfully uploaded {len(rows)} hymns to Supabase!")

if __name__ == "__main__":
    sync_all_hymns()
