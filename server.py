#!/usr/bin/env python3
"""
TO THE PRINCIPLE - complete backend + site server (Python standard library only).

    python server.py

Serves:
  - the website (site/ folder) with /admin and /product/... route fallback
  - the JSON API under /api/*  (products, orders, settings, hero slides, lookbook,
    reviews, announcements, categories, upload, auth)
  - admin login: POST /api/auth  with the password from config.json

Data is saved in data/db.json.  Admin password: config.json -> "admin_password".
"""
import json
import os
import re
import secrets
import time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = ROOT
DATA = ROOT
DB_PATH = os.path.join(DATA, "db.json")
TOKENS_PATH = os.path.join(DATA, "tokens.json")
CONFIG_PATH = os.path.join(ROOT, "config.json")
IMAGES_DIR = ROOT

os.makedirs(DATA, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)


def load_config():
    try:
        with open(CONFIG_PATH) as f:
            cfg = json.load(f)
    except Exception:
        cfg = {}
    cfg.setdefault("admin_password", "totheprinciple123")
    cfg.setdefault("port", 8080)
    return cfg


CFG = load_config()


def load_db():
    with open(DB_PATH) as f:
        return json.load(f)


def save_db(db):
    tmp = DB_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DB_PATH)


def load_tokens():
    try:
        with open(TOKENS_PATH) as f:
            return set(json.load(f))
    except Exception:
        return set()


def save_tokens(tokens):
    with open(TOKENS_PATH, "w") as f:
        json.dump(sorted(tokens), f)


TOKENS = load_tokens()


def num(v, d=0):
    try:
        return float(v)
    except Exception:
        return d


def summary(reviews):
    n = len(reviews)
    if not n:
        return {"count": 0, "avg_rating": 0}
    avg = round(sum(num(r.get("rating")) for r in reviews) / n, 1)
    return {"count": n, "avg_rating": avg}


def new_id(items, start=1000):
    m = start
    for it in items or []:
        try:
            m = max(m, int(it.get("id", 0)))
        except Exception:
            pass
    return m + 1


def parse_multipart(content_type, body):
    """Return {field_name: (filename, bytes)} for a multipart/form-data body."""
    m = re.search(r'boundary=(?:"([^"]+)"|([^;]+))', content_type or "")
    if not m:
        return {}
    boundary = (m.group(1) or m.group(2)).strip()
    parts = body.split(("--" + boundary).encode())
    out = {}
    for p in parts:
        if b"\r\n\r\n" not in p:
            continue
        head, data = p.split(b"\r\n\r\n", 1)
        if data.endswith(b"\r\n"):
            data = data[:-2]
        head_s = head.decode("utf-8", "replace")
        nm = re.search(r'name="([^"]*)"', head_s)
        fn = re.search(r'filename="([^"]*)"', head_s)
        if not nm:
            continue
        out[nm.group(1)] = (fn.group(1) if fn else None, data)
    return out


class Api:
    """All /api/* handling. Returns (status, payload)."""

    def __init__(self, method, path, query, body_raw, headers):
        self.method = method
        self.path = path
        self.query = query
        self.raw = body_raw
        self.headers = headers
        self.db = load_db()

    # ---------- helpers ----------
    def body(self):
        if not self.raw:
            return {}
        ct = self.headers.get("Content-Type", "")
        if "application/json" in ct:
            try:
                return json.loads(self.raw.decode("utf-8"))
            except Exception:
                return {}
        if "multipart/form-data" in ct:
            return parse_multipart(ct, self.raw)
        try:
            return json.loads(self.raw.decode("utf-8"))
        except Exception:
            return {}

    def authed(self):
        h = self.headers.get("Authorization", "")
        if not h.startswith("Bearer "):
            return False
        return h[7:].strip() in TOKENS

    def need_auth(self):
        return (401, {"error": "unauthorized"})

    # ---------- routing ----------
    def run(self):
        m = self.method
        p = self.path
        q = self.query
        b = self.body()

        # ---- auth ----
        if p == "/api/auth" and m == "POST":
            pw = str(b.get("password", ""))
            if pw and pw == CFG["admin_password"]:
                tok = secrets.token_hex(24)
                TOKENS.add(tok)
                save_tokens(TOKENS)
                return 200, {"token": tok}
            return 401, {"error": "Incorrect password"}

        # ---- settings ----
        if p == "/api/settings":
            if m == "PUT":
                if not self.authed(): return self.need_auth()
                self.db["settings"].update(b)
                save_db(self.db)
            return 200, self.db["settings"]

        # ---- products ----
        if p == "/api/products":
            if m == "GET":
                if q.get("all", ["0"])[0] == "1":
                    return 200, self.db["products"]
                return 200, [x for x in self.db["products"] if x.get("is_active", True) is not False]
            if m == "POST":
                if not self.authed(): return self.need_auth()
                np = {"is_active": True, "soldOut": False, "gallery": [], "sizes": [], "detailPoints": []}
                np.update(b)
                if not np.get("id"):
                    np["id"] = "P-" + str(int(time.time() * 1000))
                self.db["products"] = [x for x in self.db["products"] if str(x.get("id")) != str(np["id"])]
                self.db["products"].append(np)
                save_db(self.db)
                return 200, np
            if m == "PUT":
                if not self.authed(): return self.need_auth()
                pid = str(b.get("id"))
                for i, x in enumerate(self.db["products"]):
                    if str(x.get("id")) == pid:
                        self.db["products"][i] = {**x, **b}
                        save_db(self.db)
                        return 200, self.db["products"][i]
                return 404, {"error": "not found"}
            if m == "DELETE":
                if not self.authed(): return self.need_auth()
                pid = str(b.get("id"))
                self.db["products"] = [x for x in self.db["products"] if str(x.get("id")) != pid]
                save_db(self.db)
                return 200, {"ok": True}

        # ---- categories ----
        if p == "/api/categories":
            if m == "GET":
                return 200, self.db["categories"]
            if not self.authed(): return self.need_auth()
            if m == "POST":
                c = {"id": b.get("id") or str(int(time.time())), "name": b.get("name", "")}
                self.db["categories"] = [x for x in self.db["categories"] if str(x.get("id")) != str(c["id"])]
                self.db["categories"].append(c)
                save_db(self.db); return 200, c
            if m == "PUT":
                cid = str(b.get("id"))
                for i, x in enumerate(self.db["categories"]):
                    if str(x.get("id")) == cid:
                        self.db["categories"][i] = {**x, **b}
                        save_db(self.db); return 200, self.db["categories"][i]
                return 404, {"error": "not found"}
            if m == "DELETE":
                cid = str(b.get("id"))
                self.db["categories"] = [x for x in self.db["categories"] if str(x.get("id")) != cid]
                save_db(self.db); return 200, {"ok": True}

        # ---- announcements ----
        if p == "/api/announcements":
            if m == "GET":
                items = sorted(self.db["announcements"], key=lambda x: num(x.get("sort_order"), 0))
                if q.get("active", ["0"])[0] == "1":
                    items = [x for x in items if x.get("active", 1) != 0]
                return 200, items
            if not self.authed(): return self.need_auth()
            if m == "POST":
                a = {"id": new_id(self.db["announcements"]), "message": b.get("message", ""),
                     "sort_order": len(self.db["announcements"]), "active": 1}
                self.db["announcements"].append(a)
                save_db(self.db); return 200, a
            if m == "PUT":
                aid = str(b.get("id"))
                for i, x in enumerate(self.db["announcements"]):
                    if str(x.get("id")) == aid:
                        self.db["announcements"][i] = {**x, **b}
                        save_db(self.db); return 200, self.db["announcements"][i]
                return 404, {"error": "not found"}
            if m == "DELETE":
                aid = str(b.get("id"))
                self.db["announcements"] = [x for x in self.db["announcements"] if str(x.get("id")) != aid]
                save_db(self.db); return 200, {"ok": True}

        # ---- hero slides ----
        if p == "/api/hero-slides":
            if m == "GET":
                items = sorted(self.db["heroSlides"], key=lambda x: num(x.get("sort_order"), 0))
                if q.get("activeOnly", ["0"])[0] == "1":
                    items = [x for x in items if x.get("active", 1) != 0]
                return 200, items
            if not self.authed(): return self.need_auth()
            if m == "POST":
                h = {"id": new_id(self.db["heroSlides"]), "kicker": "", "title": "", "sub": "",
                     "cta": "SHOP NOW", "img": "", "sort_order": len(self.db["heroSlides"]) + 1, "active": 1}
                h.update(b)
                self.db["heroSlides"].append(h)
                save_db(self.db); return 200, h
            if m == "PUT":
                hid = str(b.get("id"))
                for i, x in enumerate(self.db["heroSlides"]):
                    if str(x.get("id")) == hid:
                        self.db["heroSlides"][i] = {**x, **b}
                        save_db(self.db); return 200, self.db["heroSlides"][i]
                return 404, {"error": "not found"}
            if m == "DELETE":
                hid = str(b.get("id"))
                self.db["heroSlides"] = [x for x in self.db["heroSlides"] if str(x.get("id")) != hid]
                save_db(self.db); return 200, {"ok": True}

        mm = re.match(r"^/api/hero-slides/(\d+)$", p)
        if mm and m == "DELETE":
            if not self.authed(): return self.need_auth()
            self.db["heroSlides"] = [x for x in self.db["heroSlides"] if str(x.get("id")) != mm.group(1)]
            save_db(self.db); return 200, {"ok": True}

        # ---- lookbook ----
        if p == "/api/lookbook":
            if m == "GET":
                return 200, sorted(self.db["lookbook"], key=lambda x: num(x.get("sort_order"), 0))
            if not self.authed(): return self.need_auth()
            if m == "POST":
                l = {"id": new_id(self.db["lookbook"]), "img": "", "alt": "", "media_type": "image",
                     "sort_order": len(self.db["lookbook"])}
                l.update(b)
                self.db["lookbook"].append(l)
                save_db(self.db); return 200, l
            if m == "PUT":
                lid = str(b.get("id"))
                for i, x in enumerate(self.db["lookbook"]):
                    if str(x.get("id")) == lid:
                        self.db["lookbook"][i] = {**x, **b}
                        save_db(self.db); return 200, self.db["lookbook"][i]
                return 404, {"error": "not found"}
            if m == "DELETE":
                lid = str(b.get("id"))
                self.db["lookbook"] = [x for x in self.db["lookbook"] if str(x.get("id")) != lid]
                save_db(self.db); return 200, {"ok": True}

        # ---- reviews ----
        if p == "/api/reviews":
            if m == "GET":
                if not self.authed(): return self.need_auth()
                return 200, self.db["reviews"]
            if m == "POST":
                r = {"id": new_id(self.db["reviews"]), "product_id": b.get("product_id"),
                     "customer_name": b.get("customer_name", ""), "rating": num(b.get("rating"), 5),
                     "comment": b.get("comment", ""), "approved": False,
                     "created_at": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}
                self.db["reviews"].append(r)
                save_db(self.db); return 200, r

        mm = re.match(r"^/api/reviews/([^/]+)/approve$", p)
        if mm and m == "PUT":
            if not self.authed(): return self.need_auth()
            for r in self.db["reviews"]:
                if str(r.get("id")) == mm.group(1):
                    r["approved"] = not r.get("approved", False)
                    save_db(self.db); return 200, r
            return 404, {"error": "not found"}

        mm = re.match(r"^/api/reviews/([^/]+)/edit$", p)
        if mm and m == "PUT":
            if not self.authed(): return self.need_auth()
            for r in self.db["reviews"]:
                if str(r.get("id")) == mm.group(1):
                    r.update({k: b[k] for k in ("customer_name", "rating", "comment") if k in b})
                    save_db(self.db); return 200, r
            return 404, {"error": "not found"}

        mm = re.match(r"^/api/reviews/([^/]+)$", p)
        if mm:
            if m == "DELETE":
                if not self.authed(): return self.need_auth()
                self.db["reviews"] = [x for x in self.db["reviews"] if str(x.get("id")) != mm.group(1)]
                save_db(self.db); return 200, {"ok": True}
            if m == "GET":
                pid = unquote(mm.group(1))
                return 200, [r for r in self.db["reviews"] if str(r.get("product_id")) == pid and r.get("approved")]

        if p == "/api/reviews-latest":
            limit = int(num(q.get("limit", ["3"])[0], 3))
            approved = [r for r in self.db["reviews"] if r.get("approved")]
            approved = sorted(approved, key=lambda r: r.get("created_at", ""), reverse=True)
            return 200, {"reviews": approved[:limit], "stats": summary(approved)}

        mm = re.match(r"^/api/reviews-summary/(.+)$", p)
        if mm:
            pid = unquote(mm.group(1))
            return 200, summary([r for r in self.db["reviews"] if str(r.get("product_id")) == pid])

        # ---- orders ----
        if p == "/api/orders":
            if m == "GET":
                if not self.authed(): return self.need_auth()
                return 200, self.db["orders"]
            if m == "POST":
                o = dict(b)
                o["id"] = o.get("id") or ("TTP-" + str(1042 + len(self.db["orders"])))
                o.setdefault("status", "Pending")
                o.setdefault("created_at", time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()))
                self.db["orders"].append(o)
                save_db(self.db)
                return 200, {"order_id": o["id"], "ok": True}
            if m == "PUT":
                if not self.authed(): return self.need_auth()
                oid = str(b.get("id"))
                for i, x in enumerate(self.db["orders"]):
                    if str(x.get("id")) == oid:
                        self.db["orders"][i] = {**x, **b}
                        save_db(self.db); return 200, self.db["orders"][i]
                return 404, {"error": "not found"}

        # ---- images ----
        if p == "/api/images-list" and m == "GET":
            names = []
            for fn in sorted(os.listdir(IMAGES_DIR)):
                if os.path.isfile(os.path.join(IMAGES_DIR, fn)):
                    names.append("/images/" + fn)
            return 200, names

        if p == "/api/upload" and m == "POST":
            if not self.authed(): return self.need_auth()
            up = b.get("file")
            if not up or not up[1]:
                return 400, {"error": "No file"}
            filename, data = up
            ext = os.path.splitext(filename or "")[1].lower() or ".jpg"
            if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".mp4", ".webm"):
                ext = ".jpg"
            out = "media-%d-%d%s" % (int(time.time() * 1000), int(time.time() * 1000) % 100000, ext)
            with open(os.path.join(IMAGES_DIR, out), "wb") as f:
                f.write(data)
            return 200, {"url": "/images/" + out}

        return 404, {"error": "unknown endpoint " + p}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=SITE, **kw)

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.address_string(), fmt % args))

    def _api(self, method):
        u = urlparse(self.path)
        if not u.path.startswith("/api/"):
            return False
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        status, payload = Api(method, u.path, parse_qs(u.query), raw, self.headers).run()
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)
        return True

    def do_GET(self):
        if self._api("GET"):
            return
        path = self.path.split("?")[0].lstrip("/")
        full = os.path.join(SITE, path)
        if path and not os.path.isfile(full) and not os.path.isdir(full):
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if self._api("POST"):
            return
        self.send_error(404)

    def do_PUT(self):
        if self._api("PUT"):
            return
        self.send_error(404)

    def do_DELETE(self):
        if self._api("DELETE"):
            return
        self.send_error(404)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    port = int(os.environ.get("PORT") or CFG.get("port") or 8080)
    host = os.environ.get("HOST") or "0.0.0.0"   # 0.0.0.0 = reachable from outside (hosting)
    srv = ThreadingHTTPServer((host, port), Handler)
    print("TO THE PRINCIPLE running at http://%s:%d" % ("localhost" if host == "0.0.0.0" else host, port))
    print("  Store:  http://localhost:%d/" % port)
    print("  Admin:  http://localhost:%d/admin  (password: %s)" % (port, CFG["admin_password"]))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
