"""Public-domain / open-license human anatomy, proportion & motion reference library.

Queries the Wikimedia Commons MediaWiki API with strict open-license filtering
(Public Domain / PD / CC0 / CC BY / CC BY-SA only), downloads curated study
plates at <= 800px wide, writes full provenance to art_src/references/catalog.json,
and generates 80x80 pixel-art silhouette/proportion study contact sheets.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "AlikhannArtToolkit/1.0 (https://straybytestudios.itch.io/alikhann; lore.straybyte@example.org)"
MAX_BYTES = 2_600_000
ALLOWED_LICENSES = ("public domain", "pd", "cc0", "cc by", "cc-by")
REJECT_LICENSES = ("fair use", "non-free", "copyrighted", "all rights reserved", "nc", "nd")

# Each category tries Wikimedia Commons categories first, then fallback file searches.
CATEGORY_SPECS: list[dict] = [
    {
        "name": "durer_proportions",
        "target": 12,
        "categories": [
            "Category:Vier_bÃ¼cher_von_menschlicher_proportion",
            "Category:Four_Books_on_Human_Proportion",
        ],
        "queries": [
            "Albrecht DÃ¼rer human proportion book",
            "Vier BÃ¼cher von menschlicher Proportion",
        ],
    },
    {
        "name": "classical_anatomy",
        "target": 14,
        "categories": [
            "Category:De_humani_corporis_fabrica_1543",
            "Category:Tabulae_sceleti_et_musculorum_corporis_humani",
            "Category:Anatomical_drawings_by_Leonardo_da_Vinci",
        ],
        "queries": [
            "Vesalius fabrica muscleman skeleton",
            "Albinus tabulae sceleti musculorum",
            "Vitruvian Man Leonardo da Vinci",
            "Gray's Anatomy 1918 muscles body",
        ],
    },
    {
        "name": "muybridge_motion",
        "target": 14,
        "categories": [
            "Category:Motion_studies_by_Eadweard_Muybridge",
            "Category:Animal_Locomotion",
        ],
        "queries": [
            "Muybridge Animal Locomotion walking",
            "Muybridge Animal Locomotion running",
            "Muybridge Animal Locomotion fencing",
            "Muybridge Animal Locomotion throwing",
            "Muybridge Animal Locomotion jumping",
        ],
    },
    {
        "name": "body_diversity",
        "target": 10,
        "categories": [
            "Category:Human_body_proportions",
            "Category:Somatotypes",
            "Category:Anthropometry",
        ],
        "queries": [
            "human body proportions head heights chart",
            "somatotype ectomorph mesomorph endomorph",
            "male female human body proportions comparison",
            "human growth proportions child adult",
        ],
    },
    {
        "name": "skin_tones",
        "target": 8,
        "categories": [
            "Category:Monk_Skin_Tone_Scale",
            "Category:Fitzpatrick_scale",
            "Category:Von_Luschan's_chromatic_scale",
            "Category:Human_skin_color",
        ],
        "queries": [
            "Monk Skin Tone Scale",
            "Fitzpatrick skin type chart",
            "Von Luschan chromatic scale",
            "human skin tone map palette",
        ],
    },
    {
        "name": "fechtbuch_german",
        "target": 12,
        "categories": [
            "Category:Fechtbuch_(Talhoffer)",
            "Category:Joachim_Meyer",
            "Category:Paulus_Hector_Mair",
        ],
        "queries": [
            "Talhoffer Fechtbuch longsword",
            "Joachim Meyer GrÃ¼ndtliche Beschreibung Kunst des Fechtens",
            "Paulus Hector Mair De Arte Athletica",
        ],
    },
    {
        "name": "fechtbuch_italian",
        "target": 10,
        "categories": [
            "Category:Fiore_dei_Liberi",
            "Category:Achille_Marozzo",
            "Category:Ridolfo_Capo_Ferro",
        ],
        "queries": [
            "Fiore dei Liberi Flos Duellatorum sword",
            "Achille Marozzo Opera Nova",
            "Capo Ferro Gran Simulacro rapier",
        ],
    },
    {
        "name": "boxing_pugilism",
        "target": 8,
        "categories": [
            "Category:Boxing_in_art",
            "Category:Bare-knuckle_boxing",
        ],
        "queries": [
            "Muybridge boxing",
            "boxing manual illustration 1890",
            "pugilism sparring engraving",
            "John L Sullivan boxing",
        ],
    },
    {
        "name": "kenjutsu_katana",
        "target": 8,
        "categories": [
            "Category:Kenjutsu",
            "Category:Kendo_in_ukiyo-e",
            "Category:Japanese_sword_guards",
        ],
        "queries": [
            "kenjutsu samurai woodblock",
            "kendo swordsmanship ukiyo-e",
            "katana samurai fencing print",
            "Miyamoto Musashi woodblock sword",
        ],
    },
    {
        "name": "dagger_cqc_hema",
        "target": 8,
        "categories": [
            "Category:Dagger_in_art",
        ],
        "queries": [
            "Talhoffer dagger",
            "Fiore dei Liberi dagger daga",
            "Joachim Meyer dagger Dolch",
            "Paulus Hector Mair dagger",
        ],
    },
    {
        "name": "axe_montante_hema",
        "target": 8,
        "categories": [
            "Category:Battle_axes",
            "Category:Halberds",
            "Category:ZweihÃ¤nder",
        ],
        "queries": [
            "battle axe historical illustration",
            "halberd 16th century woodcut",
            "zweihander sword illustration",
            "poleaxe medieval manuscript",
        ],
    },
    {
        "name": "dwarf_folklore",
        "target": 6,
        "categories": [
            "Category:Alberich",
            "Category:Laurin_(dwarf)",
            "Category:Blacksmiths_in_art",
            "Category:Paintings_by_John_Bauer",
            "Category:Dwarves_in_art",
            "Category:Arthur_Rackham_illustrations_for_Der_Ring_des_Nibelungen",
        ],
        "queries": [
            "Arthur Rackham Alberich dwarf",
            "John Bauer dwarf gnome illustration",
            "Nordic mythology dwarf smith engraving",
        ],
    },
    {
        "name": "cavalry_equestrian",
        "target": 6,
        "categories": [
            "Category:Horse_gaits",
            "Category:Knights_on_horseback",
            "Category:Stables_in_art",
            "Category:Ostriches_in_art",
            "Category:Horse_anatomy",
        ],
        "queries": [
            "Muybridge horse gallop",
            "knight on horseback engraving",
            "ostrich running illustration",
        ],
    },
]

_TAG_RE = re.compile(r"<[^>]+>")


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    txt = _TAG_RE.sub("", html.unescape(str(value)))
    return re.sub(r"\s+", " ", txt).strip()


def is_open_license(license_name: str, usage_terms: str = "") -> bool:
    combined = f"{license_name} {usage_terms}".lower().strip()
    if not combined:
        return False
    for bad in REJECT_LICENSES:
        # Match standalone 'nc'/'nd' tokens so words like 'science' or 'and' are never rejected.
        if len(bad) <= 2:
            if re.search(rf"(?<![a-z]){bad}(?![a-z])", combined):
                return False
        elif bad in combined:
            return False
    return any(good in combined for good in ALLOWED_LICENSES)


def _urlopen_polite(url: str, timeout: float = 25.0, max_retries: int = 4) -> bytes:
    """HTTP GET with exponential backoff for Wikimedia Commons 429/5xx throttling."""
    last_exc: Exception | None = None
    for attempt in range(max_retries):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read(MAX_BYTES + 1)
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code in (429, 500, 502, 503, 504):
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    wait_s = float(retry_after) if retry_after else (3.0 * (2 ** attempt))
                except ValueError:
                    wait_s = 3.0 * (2 ** attempt)
                time.sleep(min(wait_s, 30.0))
                continue
            raise
        except Exception as exc:
            last_exc = exc
            time.sleep(2.0 * (attempt + 1))
    assert last_exc is not None
    raise last_exc


def _api_get(params: dict, timeout: float = 20.0) -> dict:
    query = urllib.parse.urlencode({**params, "format": "json"})
    url = f"{API_URL}?{query}"
    raw = _urlopen_polite(url, timeout=timeout)
    return json.loads(raw.decode("utf-8"))


def _download(url: str, dest: Path, timeout: float = 25.0) -> tuple[bool, int, str]:
    try:
        data = _urlopen_polite(url, timeout=timeout)
    except Exception as exc:
        return False, 0, str(exc)
    if len(data) > MAX_BYTES or len(data) < 512:
        return False, len(data), "size_out_of_bounds"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    return True, len(data), sha


def _fetch_category_members(category: str, limit: int = 30) -> list[str]:
    data = _api_get({
        "action": "query",
        "list": "categorymembers",
        "cmtitle": category,
        "cmtype": "file",
        "cmlimit": str(limit),
    })
    return [m["title"] for m in data.get("query", {}).get("categorymembers", []) if m.get("title", "").startswith("File:")]


def _search_files(query: str, limit: int = 16) -> list[str]:
    data = _api_get({
        "action": "query",
        "list": "search",
        "srnamespace": "6",
        "srsearch": query,
        "srlimit": str(limit),
    })
    return [m["title"] for m in data.get("query", {}).get("search", []) if m.get("title", "").startswith("File:")]


def _fetch_image_infos(titles: list[str], thumb_width: int = 800) -> list[dict]:
    out: list[dict] = []
    for i in range(0, len(titles), 15):
        batch = titles[i : i + 15]
        data = _api_get({
            "action": "query",
            "titles": "|".join(batch),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": str(thumb_width),
        })
        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            infos = page.get("imageinfo")
            if not infos:
                continue
            ii = infos[0]
            mime = str(ii.get("mime", "")).lower()
            if not any(t in mime for t in ("jpeg", "png", "svg", "webp")):
                continue
            meta = ii.get("extmetadata", {})
            lic = _clean_text(meta.get("LicenseShortName", {}).get("value"))
            terms = _clean_text(meta.get("UsageTerms", {}).get("value"))
            if not is_open_license(lic, terms):
                continue
            thumb_url = ii.get("thumburl") or ii.get("url")
            if not thumb_url or not str(thumb_url).lower().startswith("https://"):
                continue
            # Prefer rasterized thumb URLs for SVGs and large scans.
            if mime == "image/svg+xml" and ".png" not in thumb_url.lower():
                continue
            out.append({
                "title": page.get("title", ""),
                "author": _clean_text(meta.get("Artist", {}).get("value")) or "Unknown / Historical",
                "date": _clean_text(meta.get("DateTimeOriginal", {}).get("value")) or _clean_text(meta.get("DateTime", {}).get("value")),
                "license": lic or terms,
                "description_url": ii.get("descriptionurl", ""),
                "thumb_url": thumb_url,
                "width": int(ii.get("thumbwidth") or ii.get("width") or 0),
                "height": int(ii.get("thumbheight") or ii.get("height") or 0),
                "mime": mime,
            })
        time.sleep(0.25)
    return out


def _safe_slug(text: str, idx: int, ext: str) -> str:
    stem = text.removeprefix("File:")
    stem = Path(stem).stem
    stem = re.sub(r"[^a-zA-Z0-9]+", "_", stem).strip("_").lower()[:48] or "plate"
    return f"{idx:02d}_{stem}{ext}"


def fetch_references(root: Path, per_category_cap: int | None = None, delay_s: float = 1.0) -> dict:
    """Download curated public-domain/open-license references into art_src/references/."""
    from PIL import Image

    ref_root = root / "art_src/references"
    ref_root.mkdir(parents=True, exist_ok=True)
    catalog_entries: list[dict] = []
    skipped: list[dict] = []
    seen_titles: set[str] = set()
    category_counts: dict[str, int] = {}

    for spec in CATEGORY_SPECS:
        cat = spec["name"]
        target = int(per_category_cap or spec["target"])
        cat_dir = ref_root / cat
        cat_dir.mkdir(parents=True, exist_ok=True)
        candidates: list[str] = []

        for wcat in spec["categories"][:2]:
            try:
                candidates.extend(_fetch_category_members(wcat, limit=20))
                time.sleep(delay_s)
            except Exception as exc:
                skipped.append({"category": cat, "source": wcat, "reason": str(exc)})
        if len(candidates) < target * 2:
            for q in spec["queries"][:2]:
                try:
                    candidates.extend(_search_files(q, limit=12))
                    time.sleep(delay_s)
                except Exception as exc:
                    skipped.append({"category": cat, "source": q, "reason": str(exc)})

        # Deduplicate while preserving order; skip portraits/covers/text-only junk keywords.
        uniq: list[str] = []
        for t in candidates:
            tl = t.lower()
            if t in seen_titles or t in uniq:
                continue
            if any(bad in tl for bad in ("title_page", "title page", "cover", "signature", "portrait_of", "grave", "coin", "stamp")):
                continue
            if not any(tl.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".svg", ".webp")):
                continue
            uniq.append(t)

        infos = _fetch_image_infos(uniq[:45], thumb_width=800)
        got = 0
        for info in infos:
            if got >= target:
                break
            url = info["thumb_url"]
            ext = ".png" if ".png" in url.lower().split("?")[0] else ".jpg"
            fname = _safe_slug(info["title"], got + 1, ext)
            dest = cat_dir / fname
            if dest.exists() and dest.stat().st_size > 512:
                ok, nbytes, sha = True, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest()
            else:
                # Use a single thumbwidth<=640 fallback to respect Wikimedia's rate limits cleanly.
                ok, nbytes, sha = _download(url, dest)
                time.sleep(delay_s)
            if not ok:
                skipped.append({"category": cat, "title": info["title"], "reason": sha})
                continue
            try:
                with Image.open(dest) as im:
                    w, h = im.size
                    if min(w, h) < 120:
                        dest.unlink(missing_ok=True)
                        skipped.append({"category": cat, "title": info["title"], "reason": "too_small"})
                        continue
            except Exception as exc:
                dest.unlink(missing_ok=True)
                skipped.append({"category": cat, "title": info["title"], "reason": f"bad_image:{exc}"})
                continue

            seen_titles.add(info["title"])
            got += 1
            entry_id = f"{cat[:4].upper()}-{got:02d}"
            catalog_entries.append({
                "id": entry_id,
                "category": cat,
                "title": info["title"],
                "author": info["author"],
                "date": info["date"],
                "license": info["license"],
                "description_url": info["description_url"],
                "thumb_url": url,
                "local_path": str(dest.relative_to(root)).replace("\\", "/"),
                "width": w,
                "height": h,
                "bytes": nbytes,
                "sha256": sha,
                "tags": [cat, info["mime"]],
            })
        category_counts[cat] = got

    catalog = {
        "source": "Wikimedia Commons (public domain / open license only)",
        "total_plates": len(catalog_entries),
        "category_counts": category_counts,
        "entries": catalog_entries,
        "skipped_count": len(skipped),
        "skipped_sample": skipped[:25],
    }
    cat_path = ref_root / "catalog.json"
    cat_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return catalog


def convert_plate_to_study_80(path: Path, figure_height: int = 56, feet_y: int = 68, colors: int = 10):
    """Convert a downloaded reference plate into an 80x80 RGBA pixel-art study sprite."""
    from PIL import Image, ImageChops, ImageDraw, ImageOps

    with Image.open(path) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGBA")
    w, h = im.size
    # Estimate paper/margin color from corners and flood-remove edge-connected background.
    px = im.load()
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))
    diff = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, bg)).split()
    dist = ImageChops.lighter(ImageChops.lighter(diff[0], diff[1]), diff[2])
    mask = dist.point(lambda v: 255 if v <= 34 else 0)
    border = ImageOps.expand(mask, border=1, fill=255)
    ImageDraw.floodfill(border, (0, 0), 128)
    edge_bg = ImageOps.crop(border, 1).point(lambda v: 255 if v == 128 else 0)
    im.paste((0, 0, 0, 0), mask=edge_bg)

    bbox = im.getchannel("A").getbbox()
    if bbox is None:
        return Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    crop = im.crop(bbox)
    cw, ch = crop.size
    scale = min(figure_height / max(ch, 1), 72 / max(cw, 1))
    nw = max(4, int(round(cw * scale)))
    nh = max(4, int(round(ch * scale)))
    small = crop.resize((nw, nh), Image.Resampling.BOX)
    alpha = small.getchannel("A").point(lambda v: 255 if v >= 96 else 0)
    # Quantize RGB safely without losing transparency.
    quant = small.convert("RGB").quantize(colors=max(2, colors), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")
    quant.putalpha(alpha)

    canvas = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    dx = (80 - nw) // 2
    dy = max(0, min(80 - nh, feet_y - nh + 1))
    canvas.alpha_composite(quant, (dx, dy))
    return canvas


def generate_pixel_studies(root: Path, per_category: int = 4) -> dict:
    """Build a visual contact sheet comparing downloaded plates against 80x80 pixel-art studies."""
    from PIL import Image, ImageDraw

    cat_path = root / "art_src/references/catalog.json"
    if not cat_path.is_file():
        return {"ok": False, "error": "catalog.json not found; run fetch-refs first"}
    catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    by_cat: dict[str, list[dict]] = {}
    for e in catalog.get("entries", []):
        by_cat.setdefault(e["category"], []).append(e)

    cats = [s["name"] for s in CATEGORY_SPECS if by_cat.get(s["name"])]
    cell = 80
    scale = 2
    tile = cell * scale
    cols = per_category * 2  # [original thumb, 80x80 pixel study] pairs
    sheet_w = cols * tile + 16
    sheet_h = max(1, len(cats)) * (tile + 26) + 20
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (20, 17, 24, 255))
    draw = ImageDraw.Draw(sheet)

    studies_built = 0
    for r, cat in enumerate(cats):
        y0 = 14 + r * (tile + 26)
        draw.text((10, y0 - 12), f"{cat} ({len(by_cat[cat])} plates)", fill=(235, 184, 94, 255))
        for i, entry in enumerate(by_cat[cat][:per_category]):
            p = root / entry["local_path"]
            if not p.is_file():
                continue
            ox = 8 + i * 2 * tile
            # Left tile: resized original plate.
            with Image.open(p) as raw:
                thumb = raw.convert("RGBA")
                thumb.thumbnail((tile - 6, tile - 6), Image.Resampling.LANCZOS)
                draw.rectangle([ox, y0, ox + tile - 2, y0 + tile - 2], fill=(42, 38, 46, 255))
                sheet.alpha_composite(thumb, (ox + (tile - thumb.width) // 2, y0 + (tile - thumb.height) // 2))
            # Right tile: 80x80 pixel study at 2x nearest.
            study = convert_plate_to_study_80(p)
            study_2x = study.resize((tile, tile), Image.Resampling.NEAREST)
            draw.rectangle([ox + tile, y0, ox + 2 * tile - 2, y0 + tile - 2], fill=(32, 36, 34, 255))
            sheet.alpha_composite(study_2x, (ox + tile, y0))
            studies_built += 1

    out_png = root / "docs/art_reports/reference_studies_sheet.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png, "PNG")
    return {
        "ok": True,
        "categories": len(cats),
        "studies_built": studies_built,
        "sheet": str(out_png.relative_to(root)).replace("\\", "/"),
    }


def fetch_fechtbuch(root: Path, delay_s: float = 1.0) -> dict:
    """Append German & Italian Fechtbuch plates to catalog.json without losing existing plates."""
    from PIL import Image

    ref_root = root / "art_src/references"
    cat_path = ref_root / "catalog.json"
    if cat_path.is_file():
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
        entries = [e for e in catalog.get("entries", []) if e["category"] not in ("fechtbuch_german", "fechtbuch_italian")]
        counts = dict(catalog.get("category_counts", {}))
    else:
        entries, counts = [], {}
    seen = {e["title"] for e in entries}

    for spec in CATEGORY_SPECS:
        cat = spec["name"]
        if cat not in ("fechtbuch_german", "fechtbuch_italian"):
            continue
        target = int(spec["target"])
        cat_dir = ref_root / cat
        cat_dir.mkdir(parents=True, exist_ok=True)
        candidates: list[str] = []
        for wcat in spec["categories"]:
            try:
                candidates.extend(_fetch_category_members(wcat, limit=18))
                time.sleep(delay_s)
            except Exception:
                pass
        for q in spec["queries"]:
            try:
                candidates.extend(_search_files(q, limit=12))
                time.sleep(delay_s)
            except Exception:
                pass
        uniq: list[str] = []
        for t in candidates:
            tl = t.lower()
            if t in seen or t in uniq:
                continue
            if any(b in tl for b in ("signature", "portrait", "title_page", "title page", "cover", "grave", "bust")):
                continue
            if any(tl.endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
                uniq.append(t)

        infos = _fetch_image_infos(uniq[:40], thumb_width=800)
        got = 0
        for info in infos:
            if got >= target:
                break
            url = info["thumb_url"]
            ext = ".png" if ".png" in url.lower().split("?")[0] else ".jpg"
            dest = cat_dir / _safe_slug(info["title"], got + 1, ext)
            if dest.exists() and dest.stat().st_size > 512:
                ok, nbytes, sha = True, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest()
            else:
                ok, nbytes, sha = _download(url, dest)
                time.sleep(delay_s)
            if not ok:
                continue
            try:
                with Image.open(dest) as im:
                    w, h = im.size
                    if min(w, h) < 160:
                        dest.unlink(missing_ok=True)
                        continue
            except Exception:
                dest.unlink(missing_ok=True)
                continue
            seen.add(info["title"])
            got += 1
            prefix = "FGER" if cat == "fechtbuch_german" else "FITA"
            entries.append({
                "id": f"{prefix}-{got:02d}",
                "category": cat,
                "title": info["title"],
                "author": info["author"],
                "date": info["date"],
                "license": info["license"],
                "description_url": info["description_url"],
                "thumb_url": url,
                "local_path": str(dest.relative_to(root)).replace("\\", "/"),
                "width": w,
                "height": h,
                "bytes": nbytes,
                "sha256": sha,
                "tags": [cat, "fechtbuch", "hema", info["mime"]],
            })
        counts[cat] = got

    out_cat = {
        "source": "Wikimedia Commons (public domain / open license only)",
        "total_plates": len(entries),
        "category_counts": counts,
        "entries": entries,
    }
    cat_path.write_text(json.dumps(out_cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_cat


def fetch_martial_refs(root: Path, per_category_cap: int = 6, delay_s: float = 1.0) -> dict:
    """Append open-license Wikimedia Commons plates for boxing, kenjutsu, HEMA dagger, and axe/montante."""
    from PIL import Image

    ref_root = root / "art_src/references"
    cat_path = ref_root / "catalog.json"
    existing = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.is_file() else {"entries": [], "category_counts": {}}
    entries: list[dict] = list(existing.get("entries", []))
    counts: dict[str, int] = dict(existing.get("category_counts", {}))
    seen = {e["title"] for e in entries}

    target_cats = {
        "boxing_pugilism": "BOX",
        "kenjutsu_katana": "KEN",
        "dagger_cqc_hema": "DAG",
        "axe_montante_hema": "AXE",
    }
    specs = {s["name"]: s for s in CATEGORY_SPECS}
    for cat, prefix in target_cats.items():
        if counts.get(cat, 0) >= per_category_cap:
            continue
        spec = specs[cat]
        cat_dir = ref_root / cat
        cat_dir.mkdir(parents=True, exist_ok=True)
        candidates: list[str] = []
        for wcat in spec["categories"]:
            try:
                candidates.extend(_fetch_category_members(wcat, limit=18))
                time.sleep(delay_s)
            except Exception:
                pass
        for q in spec["queries"]:
            try:
                candidates.extend(_search_files(q, limit=12))
                time.sleep(delay_s)
            except Exception:
                pass
        uniq: list[str] = []
        for t in candidates:
            tl = t.lower()
            if t in seen or t in uniq:
                continue
            if any(b in tl for b in ("signature", "title_page", "title page", "cover", "grave", "bust", "logo", "icon", "flag", "stamp", "coin")):
                continue
            if any(tl.endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
                uniq.append(t)

        infos = _fetch_image_infos(uniq[:40], thumb_width=800)
        got = counts.get(cat, 0)
        for info in infos:
            if got >= per_category_cap:
                break
            url = info["thumb_url"]
            ext = ".png" if ".png" in url.lower().split("?")[0] else ".jpg"
            dest = cat_dir / _safe_slug(info["title"], got + 1, ext)
            if dest.exists() and dest.stat().st_size > 512:
                ok, nbytes, sha = True, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest()
            else:
                ok, nbytes, sha = _download(url, dest)
                time.sleep(delay_s)
            if not ok:
                continue
            try:
                with Image.open(dest) as im:
                    w, h = im.size
                    if min(w, h) < 160:
                        dest.unlink(missing_ok=True)
                        continue
            except Exception:
                dest.unlink(missing_ok=True)
                continue
            seen.add(info["title"])
            got += 1
            entries.append({
                "id": f"{prefix}-{got:02d}",
                "category": cat,
                "title": info["title"],
                "author": info["author"],
                "date": info["date"],
                "license": info["license"],
                "description_url": info["description_url"],
                "thumb_url": url,
                "local_path": str(dest.relative_to(root)).replace("\\", "/"),
                "width": w,
                "height": h,
                "bytes": nbytes,
                "sha256": sha,
                "tags": [cat, "martial_arts", info["mime"]],
            })
        counts[cat] = got

    out_cat = {
        "source": "Wikimedia Commons (public domain / open license only)",
        "total_plates": len(entries),
        "category_counts": counts,
        "entries": entries,
    }
    cat_path.write_text(json.dumps(out_cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_cat


def fetch_dwarf_refs(root: Path, per_category_cap: int = 6, delay_s: float = 0.8) -> dict:
    """Append open-license Wikimedia Commons plates for folklore dwarfs & Nordic smiths (Rackham, Bauer, etc.)."""
    from PIL import Image

    ref_root = root / "art_src/references"
    cat_path = ref_root / "catalog.json"
    existing = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.is_file() else {"entries": [], "category_counts": {}}
    entries: list[dict] = list(existing.get("entries", []))
    counts: dict[str, int] = dict(existing.get("category_counts", {}))
    seen = {e["title"] for e in entries}

    cat = "dwarf_folklore"
    specs = {s["name"]: s for s in CATEGORY_SPECS}
    spec = specs[cat]
    cat_dir = ref_root / cat
    cat_dir.mkdir(parents=True, exist_ok=True)
    got = counts.get(cat, 0)
    if got < per_category_cap:
        candidates: list[str] = []
        for wcat in spec["categories"]:
            try:
                candidates.extend(_fetch_category_members(wcat, limit=18))
                time.sleep(delay_s)
            except Exception:
                pass
        for q in spec["queries"]:
            try:
                candidates.extend(_search_files(q, limit=12))
                time.sleep(delay_s)
            except Exception:
                pass
        uniq: list[str] = []
        for t in candidates:
            tl = t.lower()
            if t in seen or t in uniq:
                continue
            if any(b in tl for b in ("signature", "title_page", "title page", "cover", "logo", "icon", "flag", "stamp", "coin", "map", "chart", "grave")):
                continue
            if any(tl.endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
                uniq.append(t)
        infos = _fetch_image_infos(uniq[:45], thumb_width=800)
        for info in infos:
            if got >= per_category_cap:
                break
            url = info["thumb_url"]
            ext = ".png" if ".png" in url.lower().split("?")[0] else ".jpg"
            dest = cat_dir / _safe_slug(info["title"], got + 1, ext)
            if dest.exists() and dest.stat().st_size > 512:
                ok, nbytes, sha = True, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest()
            else:
                ok, nbytes, sha = _download(url, dest)
                time.sleep(delay_s)
            if not ok:
                continue
            try:
                with Image.open(dest) as im:
                    w, h = im.size
                    if min(w, h) < 160:
                        dest.unlink(missing_ok=True)
                        continue
            except Exception:
                dest.unlink(missing_ok=True)
                continue
            seen.add(info["title"])
            got += 1
            entries.append({
                "id": f"DWF-{got:02d}",
                "category": cat,
                "title": info["title"],
                "author": info["author"],
                "date": info["date"],
                "license": info["license"],
                "description_url": info["description_url"],
                "thumb_url": url,
                "local_path": str(dest.relative_to(root)).replace("\\", "/"),
                "width": w,
                "height": h,
                "bytes": nbytes,
                "sha256": sha,
                "tags": [cat, "folklore", "dwarf", info["mime"]],
            })
        counts[cat] = got

    out_cat = {
        "source": "Wikimedia Commons (public domain / open license only)",
        "total_plates": len(entries),
        "category_counts": counts,
        "entries": entries,
    }
    cat_path.write_text(json.dumps(out_cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_cat


def fetch_cavalry_refs(root: Path, per_category_cap: int = 6, delay_s: float = 0.8) -> dict:
    """Append open-license Wikimedia Commons plates for horse gaits, cavalry, stables & ratite birds."""
    from PIL import Image

    ref_root = root / "art_src/references"
    cat_path = ref_root / "catalog.json"
    existing = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.is_file() else {"entries": [], "category_counts": {}}
    entries: list[dict] = list(existing.get("entries", []))
    counts: dict[str, int] = dict(existing.get("category_counts", {}))
    seen = {e["title"] for e in entries}

    cat = "cavalry_equestrian"
    specs = {s["name"]: s for s in CATEGORY_SPECS}
    spec = specs[cat]
    cat_dir = ref_root / cat
    cat_dir.mkdir(parents=True, exist_ok=True)
    got = counts.get(cat, 0)
    if got < per_category_cap:
        candidates: list[str] = []
        for wcat in spec["categories"]:
            try:
                candidates.extend(_fetch_category_members(wcat, limit=18))
                time.sleep(delay_s)
            except Exception:
                pass
        uniq: list[str] = []
        for t in candidates:
            tl = t.lower()
            if t in seen or t in uniq:
                continue
            if any(b in tl for b in ("signature", "title_page", "cover", "logo", "icon", "flag", "stamp", "coin", "map", "chart", "grave", "statue")):
                continue
            if any(tl.endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
                uniq.append(t)
        infos = _fetch_image_infos(uniq[:45], thumb_width=800)
        for info in infos:
            if got >= per_category_cap:
                break
            url = info["thumb_url"]
            ext = ".png" if ".png" in url.lower().split("?")[0] else ".jpg"
            dest = cat_dir / _safe_slug(info["title"], got + 1, ext)
            if dest.exists() and dest.stat().st_size > 512:
                ok, nbytes, sha = True, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest()
            else:
                ok, nbytes, sha = _download(url, dest)
                time.sleep(delay_s)
            if not ok:
                continue
            try:
                with Image.open(dest) as im:
                    w, h = im.size
                    if min(w, h) < 160:
                        dest.unlink(missing_ok=True)
                        continue
            except Exception:
                dest.unlink(missing_ok=True)
                continue
            seen.add(info["title"])
            got += 1
            entries.append({
                "id": f"CAV-{got:02d}",
                "category": cat,
                "title": info["title"],
                "author": info["author"],
                "date": info["date"],
                "license": info["license"],
                "description_url": info["description_url"],
                "thumb_url": url,
                "local_path": str(dest.relative_to(root)).replace("\\", "/"),
                "width": w,
                "height": h,
                "bytes": nbytes,
                "sha256": sha,
                "tags": [cat, "cavalry", "equestrian", info["mime"]],
            })
        counts[cat] = got

    out_cat = {
        "source": "Wikimedia Commons (public domain / open license only)",
        "total_plates": len(entries),
        "category_counts": counts,
        "entries": entries,
    }
    cat_path.write_text(json.dumps(out_cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_cat


DRAGON_REF_SPECS: list[dict] = [
    {"name": "dragon_western", "prefix": "DRW", "categories": ["Category:Dragons in heraldry", "Category:Wyverns", "Category:Dragons in art", "Category:Lindworms"], "queries": ["medieval bestiary dragon illumination", "heraldic wyvern drawing", "Saint George dragon painting"], "tags": ["dragon", "western", "wyvern", "bestiary"]},
    {"name": "dragon_eastern", "prefix": "DRE", "categories": ["Category:Chinese dragons", "Category:Japanese dragons", "Category:Dragons in Chinese art", "Category:Korean dragons"], "queries": ["Hokusai dragon woodblock", "Chinese dragon scroll painting Ming", "Nine Dragons scroll Chen Rong"], "tags": ["dragon", "eastern", "long", "ryu", "yong"]},
    {"name": "big_beast_anatomy", "prefix": "BBA", "categories": ["Category:Bat skeletons", "Category:Komodo dragon", "Category:Crocodylus porosus", "Category:Pteranodon", "Category:Quetzalcoatlus"], "queries": ["bat wing skeleton anatomy", "pterosaur wing membrane reconstruction", "crocodile skull anatomy"], "tags": ["anatomy", "wing", "reptile", "pterosaur"]},
]
_DRAGON_BLOCK = ("signature", "title_page", "cover", "logo", "icon", "flag", "stamp", "coin", "map", "chart", "grave", "statue", "toy", "lego", "cosplay", "tattoo", "stadium", "parade", "lantern", "photograph of")


def fetch_dragon_refs(root: Path, per_category_cap: int = 10, delay_s: float = 0.8) -> dict:
    """Append open-license Wikimedia Commons plates for western/eastern dragons and big-beast anatomy.

    Only public-domain / CC0 / CC BY(-SA) plates are stored; the catalog keeps author, license and description URL.
    """
    from PIL import Image

    ref_root = root / "art_src/references"
    cat_path = ref_root / "catalog.json"
    existing = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.is_file() else {"entries": [], "category_counts": {}}
    entries: list[dict] = list(existing.get("entries", []))
    counts: dict[str, int] = dict(existing.get("category_counts", {}))
    seen = {e["title"] for e in entries}

    for spec in DRAGON_REF_SPECS:
        cat = spec["name"]
        cat_dir = ref_root / cat
        cat_dir.mkdir(parents=True, exist_ok=True)
        got = counts.get(cat, 0)
        if got >= per_category_cap:
            continue
        candidates: list[str] = []
        for wcat in spec["categories"]:
            try:
                candidates.extend(_fetch_category_members(wcat, limit=24))
                time.sleep(delay_s)
            except Exception:
                pass
        for q in spec["queries"]:
            try:
                candidates.extend(_search_files(q, limit=14))
                time.sleep(delay_s)
            except Exception:
                pass
        uniq: list[str] = []
        for t in candidates:
            tl = t.lower()
            if t in seen or t in uniq or any(b in tl for b in _DRAGON_BLOCK):
                continue
            if tl.endswith((".jpg", ".jpeg", ".png")):
                uniq.append(t)
        try:
            infos = _fetch_image_infos(uniq[:60], thumb_width=800)
        except Exception:
            infos = []
        for info in infos:
            if got >= per_category_cap:
                break
            url = info["thumb_url"]
            ext = ".png" if ".png" in url.lower().split("?")[0] else ".jpg"
            dest = cat_dir / _safe_slug(info["title"], got + 1, ext)
            if dest.exists() and dest.stat().st_size > 512:
                ok, nbytes, sha = True, dest.stat().st_size, hashlib.sha256(dest.read_bytes()).hexdigest()
            else:
                ok, nbytes, sha = _download(url, dest)
                time.sleep(delay_s)
            if not ok:
                continue
            try:
                with Image.open(dest) as im:
                    w, h = im.size
                    if min(w, h) < 160:
                        dest.unlink(missing_ok=True)
                        continue
            except Exception:
                dest.unlink(missing_ok=True)
                continue
            seen.add(info["title"])
            got += 1
            entries.append({
                "id": f"{spec['prefix']}-{got:02d}",
                "category": cat,
                "title": info["title"],
                "author": info["author"],
                "date": info["date"],
                "license": info["license"],
                "description_url": info["description_url"],
                "thumb_url": url,
                "local_path": str(dest.relative_to(root)).replace("\\", "/"),
                "width": w,
                "height": h,
                "bytes": nbytes,
                "sha256": sha,
                "tags": [cat, *spec["tags"], info["mime"]],
            })
        counts[cat] = got

    out_cat = {
        "source": "Wikimedia Commons (public domain / open license only)",
        "total_plates": len(entries),
        "category_counts": counts,
        "entries": entries,
    }
    cat_path.write_text(json.dumps(out_cat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_cat

def validate_catalog(root: Path) -> dict:
    cat_path = root / "art_src/references/catalog.json"
    if not cat_path.is_file():
        return {"ok": False, "error": "catalog.json missing", "total_plates": 0}
    catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    missing = []
    bad_lic = []
    for e in catalog.get("entries", []):
        if not (root / e["local_path"]).is_file():
            missing.append(e["local_path"])
        if not is_open_license(e.get("license", "")):
            bad_lic.append(e["id"])
    return {
        "ok": not missing and not bad_lic,
        "total_plates": len(catalog.get("entries", [])),
        "category_counts": catalog.get("category_counts", {}),
        "missing_files": missing,
        "invalid_licenses": bad_lic,
    }

