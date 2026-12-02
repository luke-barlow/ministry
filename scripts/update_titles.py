import os
import re
import requests
from bs4 import BeautifulSoup

PROJECT_ID = os.environ["SUPABASE_PROJECT_ID"].strip()
SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"].strip()

SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"
HEADERS = {
    "apikey": SERVICE_KEY,
    "Authorization": f"Bearer {SERVICE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=minimal"
}

AUTHORS = {
    "cac": "C.A. Coates",
    "fer": "F.E. Raven",
    "grc": "G.R. Cowell",
    "jbs": "J.B. Stoney",
    "jnd": "J.N. Darby",
    "jt":  "J. Taylor Snr",
    "chm": "C.H. Mackintosh",
    "gvw": "G.V. Wigram",
    "wj":  "W. Kelly / W.J."
}

HOST = "www.mcclean.me.uk"
BASE_DIR = "mse"
volume_map = {}

for code, author_name in AUTHORS.items():
    url = f"https://{HOST}/{BASE_DIR}/{code}/{code}.htm"
    print(f"Fetching {url}...")
    resp = requests.get(url, timeout=20)
    if not resp.ok:
        print(f"Skipped {code}: {resp.status_code}")
        continue
    soup = BeautifulSoup(resp.text, "html.parser")

    for a in soup.find_all("a", href=True):
        href = a["href"].split("#")[0].strip().lower()
        m = re.match(rf"^({code}\d+[a-z]?)\.htm$", os.path.basename(href))
        if m:
            file_txt = f"{m.group(1)}.txt"
            parent_text = a.parent.get_text(" ", strip=True) if a.parent else a.get_text(" ", strip=True)
            parent_text = re.sub(r"\(contents\)", "", parent_text, flags=re.IGNORECASE).strip()
            parent_text = re.sub(r"\s+", " ", parent_text)
            if file_txt not in volume_map and len(parent_text) > 1:
                volume_map[file_txt] = f"{author_name} — Vol. {parent_text}"

print(f"Found {len(volume_map)} volume titles. Updating Supabase...")

for file_txt, full_title in sorted(volume_map.items()):
    patch_url = f"{SUPABASE_URL}/rest/v1/ministry_readings?file_name=eq.{file_txt}"
    r = requests.patch(patch_url, headers=HEADERS, json={"volume_title": full_title}, timeout=30)
    if r.ok:
        print(f"Updated {file_txt} -> {full_title}")
    else:
        print(f"Skipped {file_txt}: {r.status_code}")

print("Done!")
