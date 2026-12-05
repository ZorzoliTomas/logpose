"""
Descarga la lista completa de personajes de One Piece desde la One Piece Wiki
(onepiece.fandom.com) y la guarda en data/.

Fuentes:
  - List of Canon Characters (4 subpáginas A-E, F-K, L-R, S-Z): todo personaje
    con nombre que apareció o fue mencionado en el manga, databooks o SBS.
  - List of Non-Canon Characters: anime filler, películas, juegos, novelas, etc.
  - Páginas "Episode N" (todas): quién aparece en cada episodio del anime, para
    separar los personajes canon en anime / solo manga.

Uso (desde la raíz del proyecto):
    python scripts/fetch_characters.py
"""
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

API = "https://onepiece.fandom.com/api.php"
WIKI = "https://onepiece.fandom.com/wiki/"
UA = {"User-Agent": "OnePieceDle-fetcher/1.0"}
CANON_PARTS = ["A-E", "F-K", "L-R", "S-Z"]
OUT = Path(__file__).resolve().parent.parent / "data"

LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
CELL_ATTR = re.compile(r'^(?:[\w-]+\s*=\s*"[^"]*"\s*)+\|\s*')


def api(**params):
    params.update(format="json")
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))


def wikitext(page):
    return api(action="parse", page=page, prop="wikitext")["parse"]["wikitext"]["*"]


def rendered_names(page, section):
    """Nombres tal como aparecen en la tabla renderizada (para validar el parseo)."""
    import html as h
    text = api(action="parse", page=page, prop="text", section=section)["parse"]["text"]["*"]
    names = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(tds) >= 2:
            names.append(h.unescape(re.sub(r"<[^>]+>", "", tds[1])).strip())
    return names


def clean(s):
    s = LINK.sub(lambda m: m.group(2) or m.group(1), s)
    s = re.sub(r"'{2,}", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\{\{[^}]*\}\}", "", s)
    return s.strip()


def is_name_cell(c):
    c = c.lstrip("'")
    return c.startswith("[[") and not re.match(r"\[\[(Chapter|Episode|File)\b", c)


def parse_canon(text):
    rows = []
    for block in re.split(r"\n\|-[^\n]*\n", text):
        cells = [l[1:].strip() for l in block.split("\n")
                 if l.startswith("|") and not l.startswith(("|}", "|-"))]
        cells = [CELL_ATTR.sub("", c) for c in cells]
        idx = next((i for i, c in enumerate(cells) if is_name_cell(c)), None)
        if idx is None:
            continue
        page = LINK.search(cells[idx]).group(1).strip()
        rest = cells[idx + 1:] + [""] * 4
        ch = re.search(r"Chapter (\d+)", rest[0])
        episode, other = parse_episode_cell(rest[1])
        yr = re.search(r"(\d{4})", rest[2])
        rows.append({
            "name": clean(cells[idx]),
            "wikiPage": page,
            "debutChapter": int(ch.group(1)) if ch else None,
            "debutEpisode": episode,
            "animeDebutOther": other,
            "debutYear": int(yr.group(1)) if yr else None,
            "note": clean(rest[3]) or None,
        })
    return rows


def parse_episode_cell(cell):
    """Devuelve (episodio, otro_debut_animado) a partir de la columna Episode.

    - "[[Episode 1|0001]]" -> (1, None)
    - "[[Chapter 968|0968]]": error de tipeo de la wiki, en realidad es el
      episodio 968 (verificado contra las páginas de episodios) -> (968, None)
    - "[[One Piece: Stampede|Stampede]]": debut en película/especial -> (None, "One Piece: Stampede")
    """
    m = re.search(r"\[\[(?:Episode|Chapter) (\d+)\s*[|\]]", cell, re.I)
    if m:
        return int(m.group(1)), None
    m = LINK.search(cell)
    if m:
        return None, m.group(1).strip()
    return None, None


EPISODE_LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")


def fetch_anime_appearances():
    """Recorre todas las páginas de episodios del anime y devuelve
    ({pagina_wiki: primer_episodio_donde_aparece}, ultimo_episodio).

    Usa la sección "Characters in Order of Appearance" y el campo charDebut
    de cada episodio.
    """
    first = {}
    n, last = 1, 0
    while True:
        titles = [f"Episode {i}" for i in range(n, n + 50)]
        pages = api(action="query", prop="revisions", rvprop="content", rvslots="main",
                    titles="|".join(titles))["query"]["pages"].values()
        found = 0
        for p in sorted((p for p in pages if "missing" not in p), key=lambda p: int(p["title"].split()[1])):
            num = int(p["title"].split()[1])
            text = p["revisions"][0]["slots"]["main"]["*"]
            found += 1
            last = max(last, num)
            sec = re.search(r"==\s*Characters in Order of Appearance\s*==(.*?)(?:\n==[^=]|\Z)", text, re.S)
            deb = re.search(r"\|\s*charDebut\s*=\s*([^\n]*)", text)
            for src in (sec.group(1) if sec else "", deb.group(1) if deb else ""):
                for m in EPISODE_LINK.finditer(src):
                    pg = m.group(1).strip().replace("_", " ")
                    pg = pg[:1].upper() + pg[1:]
                    if pg and (pg not in first or num < first[pg]):
                        first[pg] = num
        print(f"  episodios {n}-{n + 49}: {found}")
        if found == 0:
            break
        n += 50
        time.sleep(0.5)
    resolved = resolve(list(first))
    out = {}
    for pg, num in first.items():
        t = resolved.get(pg, pg)
        if t not in out or num < out[t]:
            out[t] = num
    return out, last


def strip_templates(s):
    prev = None
    while prev != s:
        prev, s = s, re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", " ", s)
    return clean(s)


def fetch_infobox_first(pages):
    """{pagina: texto del campo 'first' de su ficha} (sin plantillas ni refs)."""
    pages = sorted({p.split("#")[0].strip() for p in pages})
    out = {}
    for i in range(0, len(pages), 50):
        chunk = pages[i:i + 50]
        q = api(action="query", prop="revisions", rvprop="content", rvslots="main",
                redirects="1", titles="|".join(chunk))["query"]
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        red = {r["from"]: r["to"] for r in q.get("redirects", [])}
        text = {p["title"]: p["revisions"][0]["slots"]["main"]["*"]
                for p in q["pages"].values() if "revisions" in p}
        for pg in chunk:
            n = norm.get(pg, pg)
            m = re.search(r"\|\s*first\s*=\s*([^\n]*)", text.get(red.get(n, n), ""))
            if m:
                out[pg] = strip_templates(m.group(1))
        time.sleep(0.3)
    return out


def classify_anime(canon, resolved, first_ep, last_episode):
    """Marca cada personaje canon como:
      - "anime": aparece en el anime (serie de TV, o película/especial si no hay episodio)
      - "manga_pending": todavía no apareció porque el anime no llegó a su capítulo
      - "manga_only": su capítulo ya fue adaptado (o solo sale en SBS/databooks/portadas)
        pero no aparece en el anime
    """
    # Hasta qué capítulo llegó el anime: el mayor capítulo de debut entre los
    # personajes que aparecieron por primera vez en los últimos 30 episodios.
    recent = []
    for r in canon:
        target = resolved[r["wikiPage"].split("#")[0].strip()]
        if r["debutEpisode"] is None and r["hasOwnPage"] and target in first_ep:
            r["debutEpisode"] = first_ep[target]
        if r["debutEpisode"] and r["debutEpisode"] > last_episode - 30 and r["debutChapter"]:
            recent.append(r["debutChapter"])
    last_chapter = max(recent)

    # Tercer chequeo: el campo "first" de la ficha (Char Box) de los que siguen
    # sin episodio. Ej.: Mr. Sacrifice -> "Chapter 107; Episode 64".
    pending = [r for r in canon if r["debutEpisode"] is None and not r["animeDebutOther"]]
    firsts = fetch_infobox_first([r["wikiPage"] for r in pending])
    for r in pending:
        first = firsts.get(r["wikiPage"].split("#")[0].strip())
        r["_first"] = first
        m = re.search(r"Episode (\d+)", first or "")
        if m and r["hasOwnPage"]:
            r["debutEpisode"] = int(m.group(1))

    for r in canon:
        if r["debutEpisode"] is not None or r["animeDebutOther"]:
            r["animeStatus"] = "anime"
        elif r["debutChapter"] and r["debutChapter"] > last_chapter:
            r["animeStatus"] = "manga_pending"
        else:
            r["animeStatus"] = "manga_only"
        r["inAnime"] = r["animeStatus"] == "anime"
    return last_chapter


def parse_noncanon(text):
    start = text.index("==Individuals==")
    nxt = re.search(r"\n==[^=]", text[start + 5:])
    section = text[start:start + 5 + nxt.start()] if nxt else text[start:]
    rows = []
    for block in re.split(r"\n\|-[^\n]*\n", section):
        block = block.strip()
        if not block.startswith("|") or block.startswith("|}"):
            continue
        cells = [c.strip() for c in block.lstrip("|").split("||")]
        idx = next((i for i, c in enumerate(cells) if is_name_cell(c)), None)
        if idx is None:
            continue
        page = LINK.search(cells[idx]).group(1).strip()
        rest = cells[idx + 1:] + [""] * 4
        yr = re.search(r"(\d{4})", rest[2])
        rows.append({
            "name": clean(cells[idx]),
            "wikiPage": page,
            "source": clean(rest[0]).replace("TV special", "TV Special"),
            "sourceNumber": clean(rest[1]) or None,
            "year": int(yr.group(1)) if yr else None,
            "appearsIn": clean(rest[3]) or None,
        })
    return rows


def resolve(titles):
    """Devuelve {titulo: pagina_final} siguiendo redirecciones."""
    titles = sorted({t.split("#")[0].strip() for t in titles if t.split("#")[0].strip()})
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        q = api(action="query", redirects="1", titles="|".join(chunk))["query"]
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        red = {r["from"]: r["to"] for r in q.get("redirects", [])}
        for t in chunk:
            n = norm.get(t, t)
            out[t] = red.get(n, n)
        time.sleep(0.2)
    return out


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def add_ids_and_urls(rows, resolved):
    targets = Counter(resolved[r["wikiPage"].split("#")[0].strip()] for r in rows)
    used = set()
    for r in rows:
        base = r["wikiPage"].split("#")[0].strip()
        target = resolved[base]
        cid = slug(r["name"])
        if cid in used:
            cid = slug(r["wikiPage"].replace("#", " "))
        n = 2
        while cid in used:
            cid = f"{slug(r['name'])}-{n}"
            n += 1
        used.add(cid)
        r["wikiUrl"] = WIKI + urllib.parse.quote(r["wikiPage"].replace(" ", "_"), safe="/()#,'!-.")
        # True si el personaje tiene artículo propio en la wiki (no comparte
        # página de grupo ni es una redirección a otra página).
        r["hasOwnPage"] = "#" not in r["wikiPage"] and target == base and targets[target] == 1
        r_ordered = {"id": cid, **r}
        r.clear()
        r.update(r_ordered)


def main():
    OUT.mkdir(exist_ok=True)

    print("Bajando personajes canon...")
    canon = []
    for part in CANON_PARTS:
        rows = parse_canon(wikitext(f"List of Canon Characters/Names {part}"))
        print(f"  {part}: {len(rows)}")
        canon += rows
    expected = rendered_names("List of Canon Characters", 1)
    diff = Counter(expected) - Counter(r["name"] for r in canon)
    print(f"  total {len(canon)} (la wiki muestra {len(expected)})")
    if diff or len(canon) != len(expected):
        sys.exit(f"ERROR: el parseo canon no coincide con la wiki: faltan {dict(diff)}")

    print("Bajando personajes no canon...")
    noncanon = parse_noncanon(wikitext("List of Non-Canon Characters"))
    expected = rendered_names("List of Non-Canon Characters", 1)
    diff = Counter(expected) - Counter(r["name"] for r in noncanon)
    print(f"  total {len(noncanon)} (la wiki muestra {len(expected)})")
    if diff or len(noncanon) != len(expected):
        sys.exit(f"ERROR: el parseo no canon no coincide con la wiki: faltan {dict(diff)}")

    print("Resolviendo redirecciones...")
    resolved = resolve([r["wikiPage"] for r in canon + noncanon])
    add_ids_and_urls(canon, resolved)
    add_ids_and_urls(noncanon, resolved)

    print("Bajando episodios del anime (para ver quién aparece)...")
    first_ep, last_episode = fetch_anime_appearances()
    last_chapter = classify_anime(canon, resolved, first_ep, last_episode)
    counts = Counter(r["animeStatus"] for r in canon)
    print(f"  último episodio: {last_episode} (adapta hasta ~cap. {last_chapter}) -> {dict(counts)}")

    canon.sort(key=lambda r: r["name"].lower())
    noncanon.sort(key=lambda r: r["name"].lower())
    meta = {"source": "https://onepiece.fandom.com/wiki/List_of_Canon_Characters",
            "fetched": date.today().isoformat()}
    anime_meta = {"lastAnimeEpisode": last_episode, "lastAdaptedChapter": last_chapter,
                  "animeStatusCounts": dict(counts)}
    write_anime_lists(canon, last_episode, last_chapter)
    for r in canon:
        r.pop("_first", None)
    (OUT / "characters_canon.json").write_text(json.dumps(
        {**meta, **anime_meta, "count": len(canon), "characters": canon},
        ensure_ascii=False, indent=2), encoding="utf-8")
    meta["source"] = "https://onepiece.fandom.com/wiki/List_of_Non-Canon_Characters"
    (OUT / "characters_noncanon.json").write_text(json.dumps(
        {**meta, "count": len(noncanon), "characters": noncanon}, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "characters_canon.txt").write_text("\n".join(r["name"] for r in canon) + "\n", encoding="utf-8")

    print(f"Listo: {len(canon)} canon, {len(noncanon)} no canon -> {OUT}")


def write_anime_lists(canon, last_episode, last_chapter):
    def line(r):
        if r["debutChapter"]:
            extra = f"cap. {r['debutChapter']}"
        else:
            extra = r.get("_first") or "fuera de los capítulos"
        if r["animeStatus"] != "anime" and r.get("_first") and "cover" in r["_first"].lower():
            extra += ", historia de portada"
        if r["animeStatus"] == "anime":
            extra += f", ep. {r['debutEpisode']}" if r["debutEpisode"] is not None else f", {r['animeDebutOther']}"
        return f"{r['name']}  ({extra})"

    groups = {s: [r for r in canon if r["animeStatus"] == s] for s in ("anime", "manga_pending", "manga_only")}
    (OUT / "canon_anime.txt").write_text(
        f"# Personajes canon que aparecen en el anime ({len(groups['anime'])})\n"
        f"# Datos hasta el episodio {last_episode}\n\n"
        + "\n".join(line(r) for r in groups["anime"]) + "\n", encoding="utf-8")
    (OUT / "canon_solo_manga.txt").write_text(
        f"# Personajes canon que solo aparecen en el manga "
        f"({len(groups['manga_pending']) + len(groups['manga_only'])})\n\n"
        f"## Todavía no adaptados: el anime (ep. {last_episode}) llega hasta ~cap. {last_chapter} "
        f"({len(groups['manga_pending'])})\n"
        + "\n".join(line(r) for r in sorted(groups["manga_pending"], key=lambda r: r["debutChapter"]))
        + f"\n\n## No aparecen en el anime aunque su parte ya se adaptó, o solo salen fuera de la "
        f"historia principal: SBS, databooks, novelas, historias de portada ({len(groups['manga_only'])})\n"
        + "\n".join(line(r) for r in groups["manga_only"]) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
