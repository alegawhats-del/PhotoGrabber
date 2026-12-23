"""Live check against real listing sites (runs on the CI Windows machine, not shipped).

For every site: open the search page, take the first listings, run the same steps the program
runs (open listing -> read car data -> collect photo URLs -> download and filter), then write
out/summary.json, a contact sheet of the saved photos and a screenshot of the page.
"""
import json
import re
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import photo_grabber as pg  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

OUT = ROOT / "out_live"
OUT.mkdir(exist_ok=True)

SITES = {
    "autoscout24": ("https://www.autoscout24.de/lst?sort=age&desc=1&atype=C", r"autoscout24\.de/(angebote|smyle/angebote)/[^/?#]+"),
    "otomoto": ("https://www.otomoto.pl/osobowe", r"otomoto\.pl/osobowe/oferta/"),
    "autoplius": ("https://autoplius.lt/skelbimai/naudoti-automobiliai", r"autoplius\.lt/skelbimai/[^?]+-\d+\.html"),
    "mobile_de": ("https://suchen.mobile.de/fahrzeuge/search.html?isSearchRequest=true&s=Car&vc=Car&sb=doc&od=down",
                  r"mobile\.de/fahrzeuge/details\.html"),
    "openlane": ("https://www.openlane.eu/en/findcar", r"openlane\.eu/[a-z]{2}/car/info"),
}
# sites that answered the plain browser with a block page on the CI machine: try the
# undetected driver in a visible window and give the check time to pass
UNDETECTED = {"autoplius", "mobile_de", "openlane"}
import os
PER_SITE = int(os.environ.get("PG_PER_SITE", "2"))
# evaluation mode: no AI filter, keep every photo (downscaled) and the text files for offline checks
EVAL = os.environ.get("PG_EVAL") == "1"
SEARCH_PAGE = int(os.environ.get("PG_SEARCH_PAGE", "1"))


def expected_photo_count(driver, site):
    """How many photos the listing itself says it has (from the page's own data), if we can tell."""
    try:
        if site in ("autoscout24", "otomoto"):
            raw = driver.execute_script(
                "var e=document.getElementById('__NEXT_DATA__'); return e ? e.textContent : ''")
            if not raw:
                return None
            data = json.loads(raw)
            best = 0

            def walk(node):
                nonlocal best
                if isinstance(node, dict):
                    for key, val in node.items():
                        if key in ("images", "photos") and isinstance(val, list) and val:
                            best = max(best, len(val))
                        walk(val)
                elif isinstance(node, list):
                    for val in node:
                        walk(val)
            walk(data)
            return best or None
        if site == "autoplius":
            return driver.execute_script(
                "return (typeof mediaGalleryItems !== 'undefined' && mediaGalleryItems.length) || null")
    except Exception:
        return None
    return None


def probe_sizes(session, site, url, fallback):
    """Which address gives the biggest picture? Tries the address we use, the page one, and size variants."""
    from io import BytesIO
    variants = {"used": url, "page": fallback}
    result = {"page_tail": (fallback or "")[-40:]}
    for name, u in variants.items():
        if not u:
            continue
        try:
            r = session.get(u, timeout=20)
            if r.ok:
                im = Image.open(BytesIO(r.content))
                result[name] = f"{im.size[0]}x{im.size[1]} {im.format} {len(r.content) // 1024}KB"
            else:
                result[name] = f"HTTP {r.status_code}"
        except Exception as e:
            result[name] = f"{type(e).__name__}"
    return result


def contact_sheet(folder: Path, dest: Path):
    files = sorted(folder.glob("photo_*.jpg"))
    if not files:
        return
    cols, tw, th = 6, 240, 180
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 18)), (20, 22, 28))
    draw = ImageDraw.Draw(sheet)
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGB")
        im.thumbnail((tw - 4, th - 4))
        x, y = (i % cols) * tw, (i // cols) * (th + 18)
        sheet.paste(im, (x + 2, y + 2))
        draw.text((x + 4, y + th), f.name.replace("photo_", "")[:36], fill=(230, 200, 90))
    sheet.save(dest, quality=80)


def find_listings(driver, pattern):
    hrefs = driver.execute_script("return Array.from(document.querySelectorAll('a[href]')).map(a => a.href)") or []
    seen, result = set(), []
    for h in hrefs:
        key = h if ("auctionId" in h or "details.html" in h) else h.split("?")[0]
        if re.search(pattern, h) and key not in seen:
            seen.add(key)
            result.append(h)
    return result


def run_listing(driver, site, url, tag, cfg):
    rec = {"url": url}
    lines = []
    t0 = time.time()
    driver.get(url)
    try:
        pg.WebDriverWait(driver, 20).until(lambda d: d.execute_script("return document.readyState") == "complete")
    except Exception:
        pass
    time.sleep(cfg.pause)
    rec["blocked"] = pg.page_blocked(driver)
    rec["page_title"] = driver.title
    if rec["blocked"]:
        driver.save_screenshot(str(OUT / f"{tag}_blocked.png"))
        return rec
    extractor = pg.CarDataExtractor(driver, url)
    info = extractor.extract()
    rec["title"], rec["price"] = info.title, info.price
    rec["data_fields"] = {k: len(getattr(info, k) or {}) for k in
                          ("overview", "basic_data", "history", "technical", "equipment", "color")}
    rec["expected_photos"] = expected_photo_count(driver, site)
    collector = pg.Collector(driver, url, cfg, lambda t, m: lines.append(m))
    found = collector.collect()
    rec["urls_found"] = len(found)
    rec["url_samples"] = found[:3]
    driver.save_screenshot(str(OUT / f"{tag}_page.png"))
    folder = OUT / tag
    pipe = pg.Pipeline(cfg, lambda t, *a: lines.append(a[0]) if t == "log" else None)
    parsed = pg.urlparse(url)
    saved = pipe.run(found, str(folder), referer=f"{parsed.scheme}://{parsed.netloc}/",
                     user_agent=driver.pg_user_agent, cookies=driver.get_cookies(), fallbacks=collector.fallbacks)
    snap = pipe.stats.snapshot()
    rec.update(saved=saved, duplicates=snap["duplicates"], too_small=snap["filtered_size"],
               ai_rejected=snap["filtered_ai"], errors=snap["errors"],
               exterior=snap["exterior_count"], interior=snap["interior_count"],
               seconds=round(time.time() - t0, 1))
    rec["sizes"] = sorted({f.stem.split("_")[-1] for f in folder.glob("photo_*.jpg")})
    if found:
        rec["size_probe"] = probe_sizes(pipe.session, site, found[0], collector.fallbacks.get(found[0]))
    if EVAL:
        try:
            raw = driver.execute_script("var e=document.getElementById('__NEXT_DATA__'); return e ? e.textContent : ''") or ""
            (OUT / f"{tag}_next.json").write_text(raw, encoding="utf-8")
            if not found or not raw:
                (OUT / f"{tag}_page.html").write_text(driver.page_source, encoding="utf-8", errors="replace")
        except Exception as e:
            rec["next_data_error"] = str(e)[:100]
        rec["text_files"] = [Path(f).name for f in extractor.save_to_file(info, str(folder)) if f]
        rec["description_chars"] = len(info.description or "")
        for f in folder.glob("photo_*.jpg"):
            im = Image.open(f).convert("RGB")
            im.thumbnail((512, 512))
            im.save(f, quality=82)
    else:
        contact_sheet(folder, OUT / f"{tag}_sheet.jpg")
    (OUT / f"{tag}_log.txt").write_text("\n".join(str(x) for x in lines), encoding="utf-8")
    return rec


def run_urls(urls, cfg):
    """Exact links given by the user: open each the way the program does (hidden window, then a visible one,
    then the undetected driver) and record which attempt got through."""
    summary = {"urls": []}
    attempts = [("standard, hidden", lambda: pg.create_driver(True, None)),
                ("standard, visible", lambda: pg.create_driver(False, None)),
                ("undetected, visible", lambda: pg.create_driver_undetected(False, None))]
    for n, url in enumerate(urls, 1):
        site = pg.detect_site(url)
        entry = {"url": url, "site": site, "attempts": []}
        summary["urls"].append(entry)
        print(f"\n=== {n}: {site} ===", flush=True)
        if site == "unknown":
            continue
        for name, make in attempts:
            if name.startswith("undetected") and not pg.UC_AVAILABLE:
                continue
            driver = None
            tag = f"url{n}_{name.split(',')[0]}_{'hidden' if 'hidden' in name else 'visible'}"
            try:
                driver = make()
                driver.set_page_load_timeout(60)
                driver.get(url)
                for _ in range(12):
                    time.sleep(2)
                    if not pg.page_blocked(driver):
                        break
                pg.close_cookies(driver)
                rec = run_listing(driver, site, url, tag, cfg)
                try:
                    (OUT / f"{tag}_page.html").write_text(driver.page_source, encoding="utf-8", errors="replace")
                    driver.save_screenshot(str(OUT / f"{tag}_shot.png"))
                except Exception:
                    pass
            except Exception as e:
                rec = {"exception": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-800:]}
            finally:
                if driver:
                    try:
                        driver.quit()
                    except Exception:
                        pass
            rec["driver"] = name
            entry["attempts"].append(rec)
            print(json.dumps({k: v for k, v in rec.items() if k not in ("trace", "url_samples")}, ensure_ascii=False), flush=True)
            if rec.get("saved"):
                break
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nsummary written")


def main():
    only = sys.argv[1:]
    url_file = ROOT / "tools" / "live_urls.txt"
    if "--urls" in only:
        urls = [u.strip() for u in url_file.read_text(encoding="utf-8").splitlines() if u.strip().startswith("http")]
        cfg = pg.AppConfig()
        cfg.use_ai_filter = True
        print("browsers:", pg.find_browsers(), "| undetected available:", pg.UC_AVAILABLE)
        if not pg.clip_model.load():
            print("AI model failed:", pg.clip_model.load_error)
        return run_urls(urls, cfg)
    cfg = pg.AppConfig()
    cfg.use_ai_filter = not EVAL
    print("browsers:", pg.find_browsers(), "| undetected available:", pg.UC_AVAILABLE)
    if not pg.clip_model.load():
        print("AI model failed:", pg.clip_model.load_error)
    summary = {}
    for site, (search_url, pattern) in SITES.items():
        if SEARCH_PAGE > 1:
            search_url += ("&" if "?" in search_url else "?") + f"page={SEARCH_PAGE}"
        if only and site not in only:
            continue
        print(f"\n=== {site} ===", flush=True)
        entry = summary[site] = {"listings": []}
        driver = None
        try:
            use_uc = site in UNDETECTED
            entry["driver"] = "undetected, visible" if use_uc else "standard, hidden"
            driver = pg.create_driver_undetected(False, None) if use_uc else pg.create_driver(True, None)
            entry["browser"], entry["user_agent"] = driver.pg_browser, driver.pg_user_agent
            driver.set_page_load_timeout(60)
            driver.get(search_url)
            time.sleep(4)
            if use_uc:
                for _ in range(20):
                    if not pg.page_blocked(driver):
                        break
                    time.sleep(2)
                entry["search_blocked"] = pg.page_blocked(driver)
                driver.save_screenshot(str(OUT / f"{site}_search.png"))
            entry["search_blocked_hidden"] = False if use_uc else pg.page_blocked(driver)
            if entry["search_blocked_hidden"]:
                # same fallback as the program: reopen in a visible window, give the check time to pass
                driver.quit()
                driver = pg.create_driver(False, None)
                driver.set_page_load_timeout(60)
                driver.get(search_url)
                for _ in range(15):
                    time.sleep(2)
                    if not pg.page_blocked(driver):
                        break
                entry["search_blocked_visible"] = pg.page_blocked(driver)
            pg.close_cookies(driver)
            links = []
            for step in range(10):
                links = find_listings(driver, pattern)
                if links:
                    break
                driver.execute_script("window.scrollBy(0, 900)")
                time.sleep(2)
            entry["search_title"] = driver.title
            entry["links_found"] = len(links)
            if not links:
                driver.save_screenshot(str(OUT / f"{site}_search.png"))
                hrefs = driver.execute_script(
                    "return Array.from(document.querySelectorAll('a[href]')).map(a => a.href)") or []
                entry["href_samples"] = sorted({h.split("?")[0] for h in hrefs})[:60]
            for i, link in enumerate(links[:PER_SITE], 1):
                try:
                    rec = run_listing(driver, site, link, f"{site}_{i}", cfg)
                except Exception as e:
                    rec = {"url": link, "exception": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-800:]}
                entry["listings"].append(rec)
                print(json.dumps({k: v for k, v in rec.items() if k not in ("trace", "url_samples")}, ensure_ascii=False), flush=True)
        except Exception as e:
            entry["exception"] = f"{type(e).__name__}: {e}"
            print("FAILED:", entry["exception"], flush=True)
        finally:
            if driver:
                try:
                    driver.quit()
                except Exception:
                    pass
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nsummary written")


if __name__ == "__main__":
    main()
