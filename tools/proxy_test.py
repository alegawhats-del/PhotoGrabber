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


if __name__ == "__main__":
    main()
