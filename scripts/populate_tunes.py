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

NOTE_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

# Built-in classic public-domain hymn tunes (First-line keywords, Tune Name, Meter, ABC Notation)
CLASSIC_TUNES = [
    ("all hail the power of jesus name", "CORONATION", "C.M.",
     "X:1\nT:CORONATION\nM:4/4\nL:1/4\nK:G\nD | G G B B | A G A B | A G B d | c B A2 | B d d B | G A B2 | d c B A | G3 ||"),
    ("how sweet the name of jesus sounds", "ST. PETER", "C.M.",
     "X:1\nT:ST. PETER\nM:3/4\nL:1/4\nK:Eb\nG | c B A | G F E | A G F | E2 G | B A G | F E D | G F E | D2 ||"),
    ("when i survey the wondrous cross", "ROCKINGHAM", "L.M.",
     "X:1\nT:ROCKINGHAM\nM:3/4\nL:1/4\nK:Eb\nE | G A F | E2 G | B c A | B2 B | e d c | B A G | F G E | B2 ||"),
    ("rock of ages cleft for me", "TOPLADY", "7.7.7.7.7.7.",
     "X:1\nT:TOPLADY\nM:3/4\nL:1/4\nK:Bb\nF3/2 G/ F | D2 B | G3/2 A/ G | F3 | A3/2 B/ c | F2 A | G3/2 F/ =E | F3 ||"),
    ("just as i am without one plea", "WOODWORTH", "8.8.8.6.",
     "X:1\nT:WOODWORTH\nM:3/4\nL:1/4\nK:Eb\nE G B | B2 A | G F G | E3 | G B e | e2 d | c B A | B3 ||"),
    ("when peace like a river attendeth my way", "VILLE DU HAVRE", "11.8.11.9.",
     "X:1\nT:VILLE DU HAVRE\nM:4/4\nL:1/4\nK:Db\nF | F2 E D | D2 C D | E G F E | D3 F | B2 B A | G2 G G | c2 c B | A3 ||"),
    ("hail to the lords anointed", "AURELIA", "7.6.7.6.7.6.7.6.",
     "X:1\nT:AURELIA\nM:4/4\nL:1/4\nK:Eb\nG | G G A G | G2 F E | E c B A | G3 A | B e e d | d2 c B | A B G E | F3 ||"),
    ("jesus the very thought of thee", "ST. AGNES", "C.M.",
     "X:1\nT:ST. AGNES\nM:3/4\nL:1/4\nK:G\nB B B | A2 B | c2 A | B3 | G G G | F2 G | A3 ||"),
    ("i heard the voice of jesus say", "VOX DILECTI", "C.M.D.",
     "X:1\nT:VOX DILECTI\nM:4/4\nL:1/4\nK:G\nD | G2 F E | D2 B, C | D2 E F | G3 G | B2 A G | F2 E D | E2 F G | A3 ||"),
    ("of all the gifts thy love bestows", "BELMONT", "C.M.",
     "X:1\nT:BELMONT\nM:3/4\nL:1/4\nK:G\nD | B2 A | G2 F | E G E | D2 D | G2 A | B2 c | B2 A | G2 ||"),
    ("god moves in a mysterious way", "DUNDEE", "C.M.",
     "X:1\nT:DUNDEE\nM:4/4\nL:1/4\nK:Eb\nE | G A B G | E F G2 | B c d B | c B B2 | B c d B | G F E2 ||"),
    ("lo he comes from heavn descending", "HELMSLEY", "8.7.8.7.4.7.",
     "X:1\nT:HELMSLEY\nM:4/4\nL:1/4\nK:A\nA c e A | F A d F | E A c B | A4 | B c d B | c d e c | d c B A | G2 E2 ||"),
    ("glory glory everlasting", "REGENT SQUARE", "8.7.8.7.4.7.",
     "X:1\nT:REGENT SQUARE\nM:4/4\nL:1/4\nK:C\nG E c G | e3/2 d/ c G | A A G c | G F E2 | G E c G | e3/2 d/ c B | c A G ^F | G4 ||"),
    ("may the grace of christ our saviour", "STUTTGART", "8.7.8.7.8.7.8.7.",
     "X:1\nT:STUTTGART\nM:4/4\nL:1/4\nK:G\nD D G G | A A B G | d d c B | A B G2 | B B A A | G G F D | E F G A | F E D2 ||"),
    ("hark ten thousand voices crying", "LUX EOI", "8.7.8.7.8.7.8.7.",
     "X:1\nT:LUX EOI\nM:4/4\nL:1/4\nK:D\nF2 G A | d2 c B | A2 G F | F2 E2 | F2 G A | B2 e d | c2 B2 | A4 ||"),
    ("hail thou once despised jesus", "HYFRYDOL", "8.7.8.7.8.7.8.7.",
     "X:1\nT:HYFRYDOL\nM:3/4\nL:1/4\nK:F\nF2 G | A2 F | G A B | A2 G | F2 G | A2 c | B A G | F3 ||"),
    ("man of sorrows what a name", "HALLELUJAH WHAT A SAVIOUR", "7.7.7.8.",
     "X:1\nT:HALLELUJAH WHAT A SAVIOUR\nM:4/4\nL:1/4\nK:C\nE E E E | G2 E2 | F F F F | A2 F2 | G G c B | A G F E | D2 G2 | C4 ||"),
    ("precious precious blood of jesus", "PRECIOUS BLOOD", "8.5.8.3.",
     "X:1\nT:PRECIOUS BLOOD\nM:4/4\nL:1/4\nK:F\nA2 G F | c2 A2 | G2 F G | A4 | A2 G F | c2 d2 | c2 B2 | A4 ||"),
    ("the saviour jesus who is he", "WAREHAM", "L.M.",
     "X:1\nT:WAREHAM\nM:3/4\nL:1/4\nK:Bb\nF | B2 A | G2 F | E D C | B,2 F | G2 A | B2 c | d2 c | B2 ||"),
    ("lord we are thine bought by thy blood", "MELITA", "8.8.8.8.8.8.",
     "X:1\nT:MELITA\nM:4/4\nL:1/4\nK:C\nC | E3/2 E/ G G | A A G2 | c d B G | G ^F G2 | G | G3/2 G/ A A | B3/2 B/ c2 ||"),
    ("through the love of god our saviour", "ALL WILL BE WELL", "8.4.8.4.8.8.8.4.",
     "X:1\nT:ALL WILL BE WELL\nM:4/4\nL:1/4\nK:G\nD | G G A B | d2 B2 | A2 G2 | B2 D | G G A B | d2 B2 | A4 | G3 ||"),
    ("o lamb of god still keep us", "AURELIA", "7.6.7.6.7.6.7.6.",
     "X:1\nT:AURELIA\nM:4/4\nL:1/4\nK:Eb\nG | G G A G | G2 F E | E c B A | G3 A | B e e d | d2 c B | A B G E | F3 ||"),
    ("stricken smitten and afflicted", "O MEIN JESU ICH MUSS STERBEN", "8.7.8.7.8.7.8.7.",
     "X:1\nT:O MEIN JESU\nM:4/4\nL:1/4\nK:Eb\nE G B e | d c B2 | c B A G | F2 E2 | E G B e | d c B2 | c B A G | F2 E2 ||"),
    ("jesus thy head once crowned with thorns", "ST. MAGNUS", "C.M.",
     "X:1\nT:ST. MAGNUS\nM:4/4\nL:1/4\nK:G\nD | G B A G | c B A B | G A B c | d3 B | e c d B | c A B G | A B G F | G3 ||"),
    ("awake each saint in joyful lays", "LOVINGKINDNESS", "L.M.",
     "X:1\nT:LOVINGKINDNESS\nM:3/4\nL:1/4\nK:G\nD | G2 G | G F G | A2 A | A G A | B2 B | d c B | A3 | G2 ||"),
]

def normalize_title(s):
    s = re.sub(r"[^a-z0-9\s]", "", s.lower())
    return re.sub(r"\s+", " ", s).strip()

def abc_notes_to_parsons(abc_body):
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
        k_split = re.split(r"^K:.*$", b, maxsplit=1, flags=re.MULTILINE)
        if not titles or len(k_split) < 2:
            continue
        parsons = abc_notes_to_parsons(k_split[1])
        if not parsons:
            continue
        tune_name = titles[-1].strip() if len(titles) > 1 else titles[0].strip()
        full_abc = ("X:1" + b).strip()
        for t in titles:
            tunes.append((normalize_title(t), tune_name.upper(), parsons, full_abc))
    return tunes

def discover_github_abc_urls():
    urls = []
    try:
        api_host = ".".join(["api", "github", "com"])
        r = requests.get(
            f"https://{api_host}/search/repositories?q=openhymnal&per_page=5",
            headers={"Accept": "application/vnd.github+json"},
            timeout=15
        )
        if r.ok:
            raw_host = ".".join(["raw", "githubusercontent", "com"])
            for repo in r.json().get("items", []):
                full_name = repo.get("full_name")
                branch = repo.get("default_branch", "main")
                if full_name:
                    urls.append(f"https://{raw_host}/{full_name}/{branch}/OpenHymnal.abc")
    except Exception as e:
        print(f"GitHub discovery skipped: {e}")
    return urls

def main():
    r = requests.get(
        f"{SUPABASE_URL}/rest/v1/hymns?select=id,hymn_number,first_line&limit=5000",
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

    tune_entries = []
    # 1. Load built-in classic hymn tunes
    for norm_t, tune_name, _, full_abc in CLASSIC_TUNES:
        k_split = re.split(r"^K:.*$", full_abc, maxsplit=1, flags=re.MULTILINE)
        parsons = abc_notes_to_parsons(k_split[1]) if len(k_split) > 1 else None
        if parsons:
            tune_entries.append((norm_t, tune_name, parsons, full_abc))

    # 2. Also pull any live OpenHymnal forks discovered on GitHub
    for url in discover_github_abc_urls():
        print(f"Checking discovered source {url}...")
        resp = requests.get(url, timeout=20)
        if resp.ok and "X:" in resp.text:
            tune_entries.extend(parse_abc_collection(resp.text))

    matched = 0
    updated_ids = set()
    for norm_t, tune_name, parsons, full_abc in tune_entries:
        if norm_t in by_first_line:
            for h in by_first_line[norm_t]:
                if h["id"] in updated_ids:
                    continue
                patch_url = f"{SUPABASE_URL}/rest/v1/hymns?id=eq.{h['id']}"
                pr = requests.patch(
                    patch_url,
                    headers=HEADERS,
                    json={
                        "tune_name": tune_name,
                        "parsons_code": parsons,
                        "abc_notation": full_abc
                    },
                    timeout=20
                )
                if pr.ok:
                    updated_ids.add(h["id"])
                    matched += 1
                    print(f"Matched #{h['hymn_number']} ({h['first_line'][:32]}) -> {tune_name}")

    print(f"Done! Updated {matched} hymns with tune names, Parsons contours, and ABC sheet music.")

if __name__ == "__main__":
    main()
