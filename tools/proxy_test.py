"""Full chain check on a real browser: browser -> local bridge -> upstream proxy with login/password -> site.
The upstream proxy is a tiny one started here; it refuses requests without the right password."""
import base64, os, socket, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PG_NO_GUI", "1")
import photo_grabber as pg

hits = {"ok": 0, "denied": 0}


def relay(a, b):
    def pump(x, y):
        try:
            while True:
                d = x.recv(65536)
                if not d:
                    break
                y.sendall(d)
        except Exception:
            pass
        for z in (x, y):
            try:
                z.close()
            except Exception:
                pass
    threading.Thread(target=pump, args=(a, b), daemon=True).start()
    threading.Thread(target=pump, args=(b, a), daemon=True).start()


def upstream(user, pw):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(64)
    want = b"Basic " + base64.b64encode(f"{user}:{pw}".encode())

    def handle(c):
        try:
            head = b""
            while b"\r\n\r\n" not in head:
                chunk = c.recv(4096)
                if not chunk:
                    return
                head += chunk
            first = head.split(b"\r\n")[0].split()
            if want not in head:
                hits["denied"] += 1
                c.sendall(b"HTTP/1.1 407 Proxy Authentication Required\r\nContent-Length: 0\r\n\r\n")
                c.close()
                return
            if first[0] != b"CONNECT":
                c.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                c.close()
                return
            host, port = first[1].decode().rsplit(":", 1)
            up = socket.create_connection((host, int(port)), timeout=20)
            hits["ok"] += 1
            c.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            relay(c, up)
        except Exception:
            try:
                c.close()
            except Exception:
                pass

    def run():
        while True:
            c, _ = srv.accept()
            threading.Thread(target=handle, args=(c,), daemon=True).start()
    threading.Thread(target=run, daemon=True).start()
    return srv.getsockname()[1]


def main():
    port = upstream("manager", "pass123")
    spec = pg.parse_proxy(f"127.0.0.1:{port}:manager:pass123")
    print("check_proxy:", pg.check_proxy(spec))
    print("wrong password:", pg.check_proxy(pg.parse_proxy(f"127.0.0.1:{port}:manager:nope"), timeout=6))
    address = pg.ProxyBridge.address_for(spec)
    before = hits["ok"]
    driver = pg.create_driver(True, address)
    try:
        driver.set_page_load_timeout(60)
        driver.get("https://www.otomoto.pl/osobowe")
        time.sleep(3)
        title = driver.title
        blocked = pg.page_blocked(driver)
    finally:
        driver.quit()
    through = hits["ok"] - before
    print(f"browser: title={title!r} blocked={blocked} connections through the proxy={through} denied={hits['denied']}")
    if through < 3 or not title:
        print("FAIL")
        sys.exit(1)
    print("OK")


def offscreen():
    """The fallback window for sites that refuse a hidden browser must stay off the screen and still work."""
    from PIL import ImageGrab, ImageChops
    before = ImageGrab.grab().convert("L")
    driver = pg.create_driver(False, None, True)
    try:
        driver.set_page_load_timeout(60)
        driver.get("https://www.otomoto.pl/osobowe")
        time.sleep(4)
        pg.close_cookies(driver)
        links = driver.execute_script(
            "return Array.from(document.querySelectorAll('a[href*=\"/osobowe/oferta/\"]')).map(a => a.href)") or []
        url = links[0]
        driver.get(url)
        time.sleep(4)
        after = ImageGrab.grab().convert("L")
        diff = ImageChops.difference(before, after).point(lambda v: 255 if v > 24 else 0)
        changed = sum(diff.histogram()[255:]) / (diff.size[0] * diff.size[1])
        pos = driver.get_window_position()
        raf = driver.execute_async_script(
            "var cb = arguments[arguments.length - 1], n = 0, t = performance.now();"
            "function f() { n++; if (performance.now() - t < 1000) requestAnimationFrame(f); else cb(n); } requestAnimationFrame(f);")
        state = driver.execute_script("return document.visibilityState")
        lines = []
        found = pg.Collector(driver, url, pg.AppConfig(), lambda t, m: lines.append(m)).collect()
        print(f"offscreen: position={pos} screen changed={changed:.1%} frames/s={raf} visibility={state} photos={len(found)}")
        pg.show_browser_window(driver)
        time.sleep(1)
        print("shown:", driver.get_window_position())
        if pos["x"] > -1000 or changed > 0.05 or len(found) < 3 or raf < 5:
            print("FAIL")
            sys.exit(1)
        print("OK")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
    offscreen()
