"""
Arma los datos del juego: para cada personaje canon con página propia en la
One Piece Wiki calcula las pistas y el link a su fotito (retrato).

Pistas:
  género, raza, afiliación, región, fruta del diablo (tipo), haki,
  recompensa, capítulo/arco de debut

Lee data/characters_canon.json (generado por fetch_characters.py) y escribe
data/game_characters.json.

Uso (desde la raíz del proyecto):
    python scripts/build_game_data.py
"""
import json
import re
import time
from collections import Counter
from datetime import date
from pathlib import Path

from fetch_characters import LINK, api, clean, strip_templates
from rank_characters import add_tiers

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# --- Tablas de traducción -----------------------------------------------------

GENDER = {"Male Characters": "Masculino", "Female Characters": "Femenino"}

# Orden = prioridad (el primero que coincide gana). Ej.: Franky es humano y
# cyborg -> "Cyborg"; Kuma es bucanero y cyborg -> "Bucanero".
RACES = [
    ("Mink Tribe", "Mink"),
    ("Fish-Men", "Gyojin"),
    ("Merfolk", "Sirena/Tritón"),
    ("Giants", "Gigante"),
    ("Dwarves", "Enano"),
    ("Longarms", "Brazos largos"),
    ("Longlegs", "Piernas largas"),
    ("Lunarians", "Lunariano"),
    ("Sky Island Natives", "Habitante del cielo"),
    ("Buccaneers", "Bucanero"),
    ("Hybrids", "Híbrido"),
    ("Cyborgs", "Cyborg"),
    ("Living Weapons", "Arma viviente"),
    ("Mythological Beings", "Ser mitológico"),
    ("Characters Created by Devil Fruits", "Creado por una fruta"),
    ("Characters Created by Science", "Creado por la ciencia"),
    ("Animals", "Animal"),
    ("Anthropomorphic Characters", "Antropomorfo"),
    ("Humans", "Humano"),
]

# Región: categoría "X Residents" de la wiki -> región del juego.
REGIONS = [
    ("East Blue Residents", "East Blue"),
    ("West Blue Residents", "West Blue"),
    ("North Blue Residents", "North Blue"),
    ("South Blue Residents", "South Blue"),
    ("Sky Island Residents", "Isla del cielo"),
    ("Red Line Residents", "Red Line"),
    ("Calm Belt Residents", "Calm Belt"),
    ("New World Residents", "Nuevo Mundo"),
    ("Paradise Residents", "Paraíso"),
    ("Grand Line Residents", "Grand Line"),
]
ORIGIN_TEXT = [  # texto del campo "origin" de la ficha -> región
    ("East Blue", "East Blue"), ("West Blue", "West Blue"), ("North Blue", "North Blue"),
    ("South Blue", "South Blue"), ("Sky Island", "Isla del cielo"), ("Red Line", "Red Line"),
    ("Calm Belt", "Calm Belt"), ("New World", "Nuevo Mundo"), ("Paradise", "Paraíso"),
    ("Grand Line", "Grand Line"),
]
GRAND_LINE = {"Grand Line", "Paraíso", "Nuevo Mundo"}

HAKI = [("Observation Haki Users", "Observación"), ("Armament Haki Users", "Armadura"),
        ("Supreme King Haki Users", "Rey")]

ARCS_ES = {
    "Romance Dawn Arc": "Romance Dawn", "Orange Town Arc": "Orange Town",
    "Syrup Village Arc": "Villa Syrup", "Baratie Arc": "Baratie",
    "Arlong Park Arc": "Arlong Park", "Loguetown Arc": "Loguetown",
    "Reverse Mountain Arc": "Reverse Mountain", "Whisky Peak Arc": "Whisky Peak",
    "Little Garden Arc": "Little Garden", "Drum Island Arc": "Isla de Drum",
    "Arabasta Arc": "Arabasta", "Jaya Arc": "Jaya", "Skypiea Arc": "Skypiea",
    "Long Ring Long Land Arc": "Long Ring Long Land", "Water 7 Arc": "Water 7",
    "Enies Lobby Arc": "Enies Lobby", "Post-Enies Lobby Arc": "Post-Enies Lobby",
    "Thriller Bark Arc": "Thriller Bark", "Sabaody Archipelago Arc": "Archipiélago Sabaody",
    "Amazon Lily Arc": "Amazon Lily", "Impel Down Arc": "Impel Down",
    "Marineford Arc": "Marineford", "Post-War Arc": "Post-guerra",
    "Return to Sabaody Arc": "Regreso a Sabaody", "Fish-Man Island Arc": "Isla Gyojin",
    "Punk Hazard Arc": "Punk Hazard", "Dressrosa Arc": "Dressrosa", "Zou Arc": "Zou",
    "Whole Cake Island Arc": "Whole Cake Island", "Levely Arc": "Levely",
    "Wano Country Arc": "País de Wano", "Egghead Arc": "Egghead", "Elbaph Arc": "Elbaf",
}

EXCLUDE_CATS = {"Mentioned Only Characters", "Unknown Appearance Characters"}

# Subcategorías que no indican raza/región real (ej. Sanji está en "Modified
# Humans", que cuelga de "Created by Science"; haber sido preso de Impel Down no
# significa ser del Calm Belt).
RACE_TREE_SKIP = {"Modified Humans", "Toys"}  # "Toys": convertidos en juguete por Sugar
REGION_TREE_SKIP = re.compile(r"Prisoners|Slaves|Escape Team")

# Traducciones de grupos que la wiki en español no tiene enlazados.
AFFILIATION_ES = {
    "Beasts Pirates": "Piratas de las Bestias", "Charlotte Family": "Familia Charlotte",
    "Kouzuki Family": "Familia Kozuki", "Roger Pirates": "Piratas de Roger",
    "Tontatta Kingdom": "Reino Tontatta", "Kid Pirates": "Piratas de Kid",
    "Walrus School": "Escuela Walrus", "Spade Pirates": "Piratas de Spade",
    "Mokomo Dukedom": "Ducado de Mokomo", "Big Mom Pirates": "Piratas de Big Mom",
    "Thriller Bark Pirates": "Piratas de Thriller Bark", "Donquixote Pirates": "Piratas Donquixote",
    "Giant Warrior Pirates": "Piratas Guerreros Gigantes", "Kuja Pirates": "Piratas Kuja",
    "Foxy Pirates": "Piratas de Foxy", "New Fish-Man Pirates": "Nuevos Piratas Gyojin",
    "Heart Pirates": "Piratas Heart", "Archaeologist": "Arqueólogos",
    "Fake Straw Hat Crew": "Falsos Sombrero de Paja", "Kurozumi Family": "Familia Kurozumi",
    "Corrida Colosseum": "Coliseo Corrida", "Arlong Pirates": "Piratas de Arlong",
    "Ninja-Pirate-Mink-Samurai Alliance": "Alianza Ninja-Pirata-Mink-Samurái",
    "Bellamy Pirates": "Piratas de Bellamy", "Knights of God": "Caballeros de Dios",
    "Neptune Family": "Familia Neptune", "New Giant Warrior Pirates": "Nuevos Piratas Guerreros Gigantes",
    "Shimotsuki Family": "Familia Shimotsuki", "Vinsmoke Family": "Familia Vinsmoke",
    "Rocks Pirates": "Piratas de Rocks", "Fire Tank Pirates": "Piratas Fire Tank",
    "Underworld": "Bajos fondos", "Bonney Pirates": "Piratas de Bonney",
    "Operation Utopia": "Operación Utopía", "Ukkari Hot-Spring Island": "Isla Ukkari",
    "Straw Hat Grand Fleet": "Gran Flota de Sombrero de Paja", "Germa 66": "Germa 66",
    "Seven Warlords of the Sea": "Siete Señores de la Guerra del Mar",
    "Four Emperors": "Cuatro Emperadores", "Five Elders": "Cinco Ancianos",
    "World Nobles": "Dragones Celestiales", "Celestial Dragons": "Dragones Celestiales",
    "Krieg Pirates": "Piratas de Krieg", "Buggy Pirates": "Piratas de Buggy",
    "Black Cat Pirates": "Piratas del Gato Negro", "Alvida Pirates": "Piratas de Alvida",
    "Sun Pirates": "Piratas del Sol", "Gecko Pirates": "Piratas de Gecko",
    "Donquixote Family": "Familia Donquixote", "Nefertari Family": "Familia Nefertari",
    "Franky Family": "Familia Franky", "Dadan Family": "Familia Dadan",
    "Baratie": "Baratie", "Impel Down": "Impel Down", "Cipher Pol": "Cipher Pol",
}
AFFILIATION_RULES = [
    (r"^(.+) Pirates$", r"Piratas de \1"), (r"^(.+) Family$", r"Familia \1"),
    (r"^(.+) Kingdom$", r"Reino de \1"), (r"^(.+) Dukedom$", r"Ducado de \1"),
    (r"^(.+) School$", r"Escuela \1"), (r"^(.+) Island$", r"Isla \1"),
    (r"^(.+) Village$", r"Aldea \1"), (r"^(.+) Army$", r"Ejército de \1"),
]


def affiliation_es(name, langlinks):
    if name in AFFILIATION_ES:
        return AFFILIATION_ES[name]
    if name in langlinks:
        return langlinks[name]
    for pat, rep in AFFILIATION_RULES:
        if re.match(pat, name):
            return re.sub(pat, rep, name)
    return name


# --- Descargas -----------------------------------------------------------------

def chunks(seq, n=50):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def fetch_pages(titles, section0=True):
    """{titulo: wikitext} (solo la sección 0 si section0)."""
    out = {}
    for chunk in chunks(sorted(set(titles))):
        params = dict(action="query", prop="revisions", rvprop="content", rvslots="main",
                      titles="|".join(chunk))
        if section0:
            params["rvsection"] = "0"
        q = api(**params)["query"]
        norm = {n["to"]: n["from"] for n in q.get("normalized", [])}
        for p in q["pages"].values():
            if "revisions" in p:
                out[norm.get(p["title"], p["title"])] = p["revisions"][0]["slots"]["main"]["*"]
        time.sleep(0.3)
    return out


def fetch_categories(titles):
    out = {t: [] for t in titles}
    for chunk in chunks(sorted(set(titles))):
        cont = {}
        while True:
            d = api(action="query", prop="categories", cllimit="max", titles="|".join(chunk), **cont)
            norm = {n["to"]: n["from"] for n in d["query"].get("normalized", [])}
            for p in d["query"]["pages"].values():
                t = norm.get(p["title"], p["title"])
                if t in out:
                    out[t] += [c["title"][len("Category:"):] for c in p.get("categories", [])]
            if "continue" not in d:
                break
            cont = d["continue"]
        time.sleep(0.3)
    return out


def subcategory_tree(root):
    """Todas las subcategorías (recursivo) de una categoría, sin las no-canon."""
    seen, stack = set(), [root]
    while stack:
        cat, cont = stack.pop(), {}
        while True:
            d = api(action="query", list="categorymembers", cmtitle="Category:" + cat,
                    cmtype="subcat", cmlimit="500", **cont)
            for m in d["query"]["categorymembers"]:
                s = m["title"][len("Category:"):]
                if s not in seen and "Non-Canon" not in s:
                    seen.add(s)
                    stack.append(s)
            if "continue" not in d:
                break
            cont = d["continue"]
        time.sleep(0.15)
    return seen


def fetch_arcs():
    """Lista de arcos con su rango de capítulos, siguiendo prev/next del Arc Box."""
    arc, arcs = "Romance Dawn Arc", []
    while arc:
        t = fetch_pages([arc]).get(arc, "")
        arcs.append(arc)
        m = re.search(r"\|\s*next\s*=\s*\[\[([^\]|]+)", t)
        arc = m.group(1).strip() if m else None
    text = "\n".join(f"{a}@@{{{{Range/auto|{a}|ch}}}}" for a in arcs)
    out = api(action="expandtemplates", text=text, prop="wikitext")["expandtemplates"]["wikitext"]
    res = []
    for line in out.split("\n"):  # ej. "1-7, 7 chapters" o "1126-" (arco en curso)
        a, r = line.split("@@")
        m = re.match(r"\s*(\d+)\s*-\s*(\d+)?", r)
        res.append({"arc": a, "from": int(m.group(1)), "to": int(m.group(2)) if m.group(2) else None})
    return res


def fetch_spanish_titles(pages):
    """{pagina_en: titulo en la wiki en español} usando los interwikis."""
    out = {}
    for chunk in chunks(sorted(set(pages))):
        q = api(action="query", prop="langlinks", lllang="es", redirects="1",
                titles="|".join(chunk))["query"]
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        red = {r["from"]: r["to"] for r in q.get("redirects", [])}
        ll = {p["title"]: p["langlinks"][0]["*"] for p in q["pages"].values() if p.get("langlinks")}
        for t in chunk:
            n = norm.get(t, t)
            es = ll.get(red.get(n, n))
            if es:
                out[t] = es
        time.sleep(0.3)
    return out


def fetch_images(rows):
    """{wikiPage: url de miniatura cuadrada}. Usa '<página> Portrait.png';
    si no existe, recorta arriba la imagen de la ficha (anime o manga)."""
    candidates = {}
    for r in rows:
        base = r["wikiPage"]
        names = [base, r["name"], base.split("/")[-1]]
        candidates[base] = [f"File:{n} Portrait.png" for n in names] + \
                           [f"File:{n} {k} Infobox.png" for n in names[:1] for k in ("Anime", "Manga")]
    files = sorted({f for fs in candidates.values() for f in fs})
    info = {}
    for chunk in chunks(files):
        q = api(action="query", prop="imageinfo", iiprop="url", iiurlwidth="120",
                titles="|".join(chunk))["query"]
        norm = {n["to"]: n["from"] for n in q.get("normalized", [])}
        for p in q["pages"].values():
            if "imageinfo" in p:
                info[norm.get(p["title"], p["title"])] = p["imageinfo"][0]
        time.sleep(0.3)
    out = {}
    for page, files_ in candidates.items():
        for f in files_:
            ii = info.get(f)
            if not ii:
                continue
            if f.endswith("Portrait.png"):
                out[page] = {"url": ii.get("thumburl") or ii["url"], "kind": "portrait"}
            else:  # imagen de cuerpo entero: recorte cuadrado desde arriba
                base, _, query = ii["url"].partition("?")
                out[page] = {"url": f"{base}/top-crop/width/120/height/120?{query}", "kind": "infobox-crop"}
            break
    return out


# --- Parseo de la ficha -----------------------------------------------------------

def char_box(text):
    """Campos del {{Char Box}} como {campo: valor_crudo}."""
    i = text.find("{{Char Box")
    if i < 0:
        return {}
    depth, j = 0, i
    while j < len(text):
        if text.startswith("{{", j):
            depth += 1; j += 2; continue
        if text.startswith("}}", j):
            depth -= 1; j += 2
            if depth == 0:
                break
            continue
        j += 1
    body = text[i + 2:j - 2]
    parts, depth, cur, k = [], 0, "", 0
    while k < len(body):
        two = body[k:k + 2]
        if two in ("{{", "[["):
            depth += 1; cur += two; k += 2; continue
        if two in ("}}", "]]"):
            depth -= 1; cur += two; k += 2; continue
        if body[k] == "|" and depth == 0:
            parts.append(cur); cur = ""; k += 1; continue
        cur += body[k]; k += 1
    parts.append(cur)
    fields = {}
    for p in parts[1:]:
        if "=" in p:
            key, val = p.split("=", 1)
            fields[key.strip().lower()] = val.strip()
    return fields


def without_refs(v):
    """Saca referencias, comentarios y plantillas, pero deja los [[links]]."""
    prev = None
    while prev != v:
        prev, v = v, re.sub(r"\{\{[^{}]*\}\}", "", v)
    v = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", "", v, flags=re.S)
    return v


def split_items(v):
    """Separa una lista de la ficha por ';', saltos de línea y comas (las comas
    solo fuera de paréntesis y links: "[[Marines]] ([[SWORD]]), Marine X (former)")."""
    v = re.sub(r"<br\s*/?>", ";", without_refs(v))
    items, cur, depth = [], "", 0
    i = 0
    while i < len(v):
        two = v[i:i + 2]
        if two in ("[[", "]]"):
            depth += 1 if two == "[[" else -1
            cur += two; i += 2; continue
        ch = v[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch in ";\n" or (ch == "," and depth <= 0):
            items.append(cur); cur = ""
        else:
            cur += ch
        i += 1
    items.append(cur)
    return [x.strip() for x in items if x.strip()]


def parse_affiliations(v):
    out = []
    for item in split_items(v or ""):
        m = LINK.search(item)
        name = m.group(1).split("#")[0].strip() if m else clean(re.sub(r"\(.*?\)", "", item))
        if not name:
            continue
        former = bool(re.search(r"\((?:[^)]*\b)?(former|formerly|defected|disbanded|deceased)\b", item, re.I))
        if not any(a["name"] == name for a in out):
            out.append({"name": name, "former": former})
    return out


def parse_bounty(v):
    if not v:
        return None, False  # sin recompensa
    v = without_refs(v)
    current = re.sub(r"<s>.*?</s>", "", v, flags=re.S)
    for txt in (current, v):  # si todas están tachadas, la última conocida
        m = re.search(r"(\d{1,3}(?:,\d{3})+|\d{5,})", txt)
        if m:
            return int(m.group(1).replace(",", "")), True
    return None, True  # tiene campo pero sin número (ej. "Unknown")


def fruit_type(t):
    if re.search(r"Mythical Zoan", t): return "Zoan Mítica"
    if re.search(r"Ancient Zoan", t): return "Zoan Antigua"
    if re.search(r"Artificial|SMILE", t, re.I): return "Zoan Artificial"
    if "Logia" in t: return "Logia"
    if "Zoan" in t: return "Zoan"
    if "Paramecia" in t: return "Paramecia"
    return None


def parse_fruits(box, cats):
    fruits = []
    for suffix in ("", "2", "3"):
        name = box.get("dfname" + suffix) or box.get("dfename" + suffix)
        typ = fruit_type(box.get("dftype" + suffix, ""))
        if name or typ:
            fruits.append({"name": clean(strip_templates(re.sub(r"<br\s*/?>", " ", name or ""))) or None,
                           "type": typ})
    if not fruits:  # respaldo: categorías de usuarios de frutas
        for c in cats:
            if c.endswith("Devil Fruit Users") and "Non-Canon" not in c:
                typ = fruit_type(c)
                if typ:
                    fruits.append({"name": None, "type": typ})
                    break
    return fruits


# --- Armado -------------------------------------------------------------------------

def main():
    meta = json.loads((DATA / "characters_canon.json").read_text(encoding="utf-8"))
    rows = [r for r in meta["characters"] if r["hasOwnPage"]]
    pages = [r["wikiPage"] for r in rows]
    print(f"{len(rows)} personajes con página propia")

    print("Bajando fichas...")
    texts = fetch_pages(pages)
    tabs = {}
    for p, t in texts.items():
        m = re.search(r"\{\{([^{}|]+ Tabs Top)", t)
        if m and "{{Char Box" not in t:
            tabs[p] = "Template:" + m.group(1).strip()
    tab_texts = fetch_pages(tabs.values(), section0=False)
    for p, tpl in tabs.items():
        texts[p] = tab_texts.get(tpl, "") + "\n" + texts[p]

    print("Bajando categorías...")
    cats = fetch_categories(pages)
    print("Recorriendo árboles de categorías (raza y región)...")
    race_tree = {root: ({root} | subcategory_tree(root)) - RACE_TREE_SKIP for root, _ in RACES}
    race_tree["Humans"].add("Modified Humans")
    region_tree = {root: {c for c in {root} | subcategory_tree(root) if not REGION_TREE_SKIP.search(c)}
                   for root, _ in REGIONS}
    print("Bajando arcos...")
    arcs = fetch_arcs()
    print(f"  {len(arcs)} arcos")

    boxes = {p: char_box(texts.get(p, "")) for p in pages}
    affs = {p: parse_affiliations(boxes[p].get("affiliation") or boxes[p].get("affiliations")) for p in pages}
    print("Traduciendo afiliaciones con la wiki en español...")
    es = fetch_spanish_titles({a["name"] for v in affs.values() for a in v})
    print("Buscando fotitos...")
    images = fetch_images(rows)

    def arc_of(ch):
        if ch is None:
            return None
        for a in arcs:
            if a["from"] <= ch and (a["to"] is None or ch <= a["to"]):
                return ARCS_ES.get(a["arc"], a["arc"].removesuffix(" Arc"))
        return None

    out = []
    for r in rows:
        p = r["wikiPage"]
        box, cs = boxes[p], set(cats[p])

        genders = [GENDER[c] for c in GENDER if c in cs]
        gender = genders[0] if len(genders) == 1 else "Otro"

        race = next((label for root, label in RACES if cs & race_tree[root]), None)

        region = None
        origin = without_refs(box.get("origin", ""))
        if origin:
            region = next((label for key, label in ORIGIN_TEXT if key in origin), None)
        # Si vive en varias regiones según las categorías, prioriza la residencia
        # que figura en la ficha (ej. Rayleigh: Sabaody antes que Calm Belt).
        by_cat = None
        res_link = LINK.search(without_refs(box.get("residence", "")))
        if res_link:
            res_cat = res_link.group(1).split("#")[0].strip() + " Residents"
            if res_cat in cs:
                by_cat = next((label for root, label in REGIONS if res_cat in region_tree[root]), None)
        if by_cat is None:
            by_cat = next((label for root, label in REGIONS if cs & region_tree[root]), None)
        if region is None:
            region = by_cat
        elif region == "Grand Line" and by_cat in ("Paraíso", "Nuevo Mundo"):
            region = by_cat  # precisar Grand Line con dónde vive

        aff_list = [{**a, "nameEs": affiliation_es(a["name"], es)} for a in affs[p]]
        current = [a for a in aff_list if not a["former"]]
        # Si no tiene ninguna actual (ej. Rayleigh, ex Piratas de Roger), la última que tuvo.
        primary = current[0] if current else (aff_list[0] if aff_list else None)

        fruits = parse_fruits(box, cs)
        haki = [label for c, label in HAKI if c in cs]
        bounty, has_bounty_field = parse_bounty(box.get("bounty"))

        has_image = p in images
        reasons = []
        if any(c.endswith("Ships") for c in cs):
            reasons.append("es un barco")
        if cs & EXCLUDE_CATS:
            reasons.append("solo mencionado / sin apariencia conocida")
        if r["debutChapter"] is None:
            reasons.append("no aparece en los capítulos del manga")
        if not has_image:
            reasons.append("sin imagen")

        out.append({
            "id": r["id"],
            "name": r["name"],
            "image": images[p]["url"] if has_image else None,
            "imageKind": images[p]["kind"] if has_image else None,
            "canBeAnswer": not reasons,
            "excludeReasons": reasons,
            "clues": {
                "gender": gender,
                "race": race,
                "affiliation": primary["nameEs"] if primary else None,
                "affiliationFormer": bool(primary and primary["former"]),
                "affiliations": aff_list,
                "region": region,
                "regionGroup": "Grand Line" if region in GRAND_LINE else region,
                "devilFruit": [f["type"] for f in fruits if f["type"]] or (["Desconocido"] if fruits else []),
                "devilFruitNames": [f["name"] for f in fruits if f["name"]],
                "haki": haki,
                "bounty": bounty,
                "bountyKnown": bounty is not None or not has_bounty_field,
                # Recompensa que la Cross Guild pone a los marines (★ = 100M, corona = 1.000M).
                # "Estimated": la wiki la completa según el rango (tabla de Oda, tomo 111),
                # no se vio un cartel de ese personaje en el manga.
                "bountyCrossGuild": bool(re.search(r"★|\{\{C\||marinebounties", box.get("bounty", ""))),
                "bountyEstimated": bool(re.search(r"at least", box.get("bounty", ""), re.I)),
                "debutChapter": r["debutChapter"],
                "debutArc": arc_of(r["debutChapter"]),
            },
            "inAnime": r["inAnime"],
            "animeStatus": r["animeStatus"],
            "wikiUrl": r["wikiUrl"],
        })

    out.sort(key=lambda x: x["name"].lower())
    result = {
        "source": "https://onepiece.fandom.com",
        "built": date.today().isoformat(),
        "lastAnimeEpisode": meta.get("lastAnimeEpisode"),
        "lastAdaptedChapter": meta.get("lastAdaptedChapter"),
        "count": len(out),
        "answerCount": sum(x["canBeAnswer"] for x in out),
        "arcs": [{"name": ARCS_ES.get(a["arc"], a["arc"]), "from": a["from"], "to": a["to"]} for a in arcs],
        "characters": out,
    }
    add_tiers(result)   # nivel de dificultad (Grumete / Pirata / Supernova / Yonkou)
    (DATA / "game_characters.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    def pct(f):
        return f"{100 * sum(1 for x in out if f(x)) / len(out):.0f}%"
    print(f"Listo: {len(out)} personajes, {result['answerCount']} pueden ser respuesta")
    print("  cobertura -> género:", pct(lambda x: x['clues']['gender'] != 'Otro'),
          "| raza:", pct(lambda x: x['clues']['race']),
          "| afiliación:", pct(lambda x: x['clues']['affiliation']),
          "| región:", pct(lambda x: x['clues']['region']),
          "| debut:", pct(lambda x: x['clues']['debutChapter']),
          "| fotito:", pct(lambda x: x['image']))
    print("  exclusiones:", Counter(r for x in out for r in x["excludeReasons"]).most_common())


if __name__ == "__main__":
    main()
