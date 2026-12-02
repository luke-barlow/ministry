import os
import re
import requests

PROJECT_ID = os.environ["SUPABASE_PROJECT_ID"].strip()
SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"].strip()

SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"
HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal"
}

# Public-domain ABC notation hymn sources
ABC_SOURCES = [
    ("://githubusercontent.com", "jperricone/OpenHymnal/master/OpenHymnal.abc"),
    ("://githubusercontent.com", "brennancheung/hymns/master/hymns.abc")
]

NOTE_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

def normalize_title(s):
    s = re.sub(r"[^a-z0-9\s]", "", s.lower())
    return re.sub(r"\s+", " ", s).strip()

def abc_notes_to_parsons(abc_body):
    # Strip chords in quotes, bar lines, and metadata
    cleaned = re.sub(r'"[^"]*"', "", abc_body)
    tokens = re.findall(r"([_=^]?)([A-Ga-g])([',]*)", cleaned)
    midis = []
    for acc, letter, oct_marks in tokens[:24]:
        octave = 5 if letter.islower() else 4
        octave += oct_marks.count("'") - oct_marks.count(",")
        semitone = NOTE_BASE[letter.upper()] + (1 if acc == "^" else (-1 if acc == "_" else 0))
        midis.append(octave * 12 + semitone)

    if len(midis) < 5:
        return None
    parsons = ["*"]
    for prev, curr in zip(midis, midis[1:]):
        if curr > prev:
            parsons.append("U")
        elif curr < prev:
            parsons.append("D")
        else:
            parsons.append("R")
    return "".join(parsons[:18])

def parse_abc_collection(text):
    tunes = []
    blocks = re.split(r"\nX:\s*\d+", "\n" + text)
    for b in blocks[1:]:
        titles = re.findall(r"^T:\s*(.+)$", b, flags=re.MULTILINE)
        # Body starts after K: (key signature) line
        k_split = re.split(r"^K:.*$", b, maxsplit=1, flags=re.MULTILINE)
        if not titles or len(k_split) < 2:
            continue
        parsons = abc_notes_to_parsons(k_split[1])
        if not parsons:
            continue
        tune_name = titles[-1].strip() if len(titles) > 1 else titles[0].strip()
        for t in titles:
            tunes.append((normalize_title(t), tune_name.upper(), parsons))
    return tunes

def main():
    # 1. Fetch existing hymns from Supabase
    r = requests.get(
        f"{SUPABASE_URL}/rest/v1/hymns?select=id,hymn_number,first_line,tune_name&limit=5000",
        headers=HEADERS,
        timeout=30
    )
    r.raise_for_status()
    hymns = r.json()
    by_first_line = {}
    for h in hymns:
        key = normalize_title(h.get("first_line") or "")
        if key:
            by_first_line.setdefault(key, []).append(h)

    # 2. Download & parse open-source ABC hymnbooks
    matched = 0
    for host, path in ABC_SOURCES:
        url = f"https://{host}/{path}"
        print(f"Fetching {url}...")
        resp = requests.get(url, timeout=25)
        if not resp.ok:
            print(f"Skipped ({resp.status_code})")
            continue
        for norm_t, tune_name, parsons in parse_abc_collection(resp.text):
            if norm_t in by_first_line:
                for h in by_first_line[norm_t]:
                    patch_url = f"{SUPABASE_URL}/rest/v1/hymns?id=eq.{h['id']}"
                    pr = requests.patch(
                        patch_url,
                        headers=HEADERS,
                        json={"tune_name": tune_name, "parsons_code": parsons},
                        timeout=20
                    )
                    if pr.ok:
                        matched += 1
                        print(f"Matched #{h['hymn_number']} ({h['first_line'][:30]}) -> {tune_name}")

    print(f"Done! Updated {matched} hymns with tune names & Parsons contours.")

if __name__ == "__main__":
    main()
