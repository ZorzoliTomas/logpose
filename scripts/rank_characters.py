"""Ordena a los personajes por "fama" y les asigna un nivel de dificultad.

Fama = cuánto aparece en el manga (capítulos donde figura en la sección
Characters de cada página "Chapter N") o cuánto escribe la wiki sobre él
(largo de su página). Se toma el mejor de los dos percentiles, así entran
tanto los que aparecen mucho como los villanos clave de pocos capítulos
(Kuro sale en 17 capítulos pero tiene una página enorme).

Niveles (cada uno incluye a los anteriores):
  1 Grumete   ~150 más conocidos
  2 Pirata    ~400
  3 Supernova ~800
  4 Yonkou    todos

Se corre solo desde build_game_data.py, o a mano para recalcular los
niveles sin regenerar todo:  python scripts/rank_characters.py
"""
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from fetch_characters import api, resolve

DATA = Path(__file__).resolve().parent.parent / "data"
TIER_CUTS = (150, 400, 800)   # último puesto de Grumete, Pirata y Supernova

# Ajustes a mano sobre el orden automático: id -> nivel.
OVERRIDES = {
    # Muy conocidos aunque aparezcan poco o la wiki escriba menos de ellos.
    "shimotsuki-kuina": 1, "hiriluk": 1, "zeff": 1, "alvida": 1, "morgan": 1,
    "kureha": 1, "bell-mere": 1, "helmeppo": 1, "spandam": 1, "daz-bonez": 1,
    "curly-dadan": 1, "benn-beckman": 1, "yasopp": 1, "laboon": 1,
    "topman-warcury": 1, "ethanbaron-v-nusjuro": 1, "shepherd-ju-peter": 1,
    "marcus-mars": 1, "jaygarcia-saturn": 1,
    "makino": 2, "merry": 2, "higuma": 2, "woop-slap": 2, "thatch": 2, "tom": 2,
    "kaya": 2,
    # Mascotas, cameos y secundarios que el orden automático subía de más.
    "napoleon": 2, "karoo": 2, "hattori": 2, "lilith": 2, "chimney": 2,
    "zambai": 2, "kashii": 2, "oimo": 2, "leo": 2, "sai": 2, "chinjao": 2,
    "who-s-who": 2, "hogback": 2, "jabra": 2,
    "gonbe": 3, "uta": 3, "pandaman": 3,
}

LINE_LINK = re.compile(r"^\*+\s*\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\](.*)$", re.M)


def chapter_appearances():
    """{página: set(capítulos)} sin contar apariciones solo en la portada."""
    seen = defaultdict(set)
    n, last = 1, 0
    while True:
        titles = [f"Chapter {i}" for i in range(n, n + 50)]
        pages = api(action="query", prop="revisions", rvprop="content", rvslots="main",
                    titles="|".join(titles))["query"]["pages"].values()
        found = 0
        for p in pages:
            if "missing" in p or "revisions" not in p:
                continue
            num = int(p["title"].split()[1])
            found += 1
            last = max(last, num)
            sec = re.search(r"===\s*Characters\s*===(.*?)(?:\n==[^=]|\Z)",
                            p["revisions"][0]["slots"]["main"]["*"], re.S)
            for m in LINE_LINK.finditer(sec.group(1) if sec else ""):
                if "cover" in m.group(2).lower():
                    continue
                pg = m.group(1).strip().replace("_", " ")
                seen[pg[:1].upper() + pg[1:]].add(num)
        print(f"  capítulos {n}-{n + 49}: {found}", flush=True)
        if found == 0:
            break
        n += 50
        time.sleep(0.4)
    resolved = resolve(list(seen))
    out = defaultdict(set)
    for pg, s in seen.items():
        out[resolved.get(pg, pg)] |= s
    return out, last


def page_sizes(pages):
    sizes = {}
    pages = sorted(set(pages))
    for i in range(0, len(pages), 50):
        r = api(action="query", prop="info", titles="|".join(pages[i:i + 50]), redirects=1)
        back = {x["to"]: x["from"] for x in r["query"].get("redirects", [])}
        for p in r["query"]["pages"].values():
            if "length" in p:
                sizes[back.get(p["title"], p["title"])] = p["length"]
        time.sleep(0.3)
    return sizes


def add_tiers(result):
    """Agrega 'tier' y 'chapters' a cada personaje de game_characters.json."""
    canon = json.loads((DATA / "characters_canon.json").read_text(encoding="utf-8"))["characters"]
    page_of = {c["id"]: c["wikiPage"] for c in canon}
    own = {c["id"] for c in canon if c.get("hasOwnPage")}
    chars = result["characters"]

    print("Contando apariciones por capítulo…")
    chapters, last = chapter_appearances()
    print("Midiendo páginas de la wiki…")
    sizes = page_sizes(page_of[c["id"]] for c in chars if c["id"] in own)

    for c in chars:
        pg = page_of.get(c["id"])
        c["chapters"] = len(chapters.get(pg, ()))
        c["_size"] = sizes.get(pg, 0) if c["id"] in own else 0

    pool = [c for c in chars if c["canBeAnswer"]]
    n = len(pool)

    def percentile(key):
        order = sorted(pool, key=key)
        return {c["id"]: i / max(1, n - 1) for i, c in enumerate(order)}

    p_ch = percentile(lambda c: c["chapters"])
    p_sz = percentile(lambda c: c["_size"])
    pool.sort(key=lambda c: (-max(p_ch[c["id"]], p_sz[c["id"]]), -c["chapters"], c["name"]))
    for i, c in enumerate(pool, 1):
        c["tier"] = next((t for t, cut in enumerate(TIER_CUTS, 1) if i <= cut), 4)
    unknown = [k for k in OVERRIDES if not any(c["id"] == k for c in pool)]
    if unknown:
        print("  ¡ojo! ajustes para ids que no son respuesta posible:", unknown)
    for c in pool:
        c["tier"] = OVERRIDES.get(c["id"], c["tier"])
    for c in chars:
        c.pop("_size", None)
        c.setdefault("tier", 4)

    result["lastChapter"] = last
    sizes_by_tier = [sum(1 for c in pool if c["tier"] <= t) for t in (1, 2, 3, 4)]
    result["tierCounts"] = sizes_by_tier
    print("  personajes por nivel (acumulado):", sizes_by_tier)
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path = DATA / "game_characters.json"
    result = json.loads(path.read_text(encoding="utf-8"))
    add_tiers(result)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Listo:", path)


if __name__ == "__main__":
    main()
