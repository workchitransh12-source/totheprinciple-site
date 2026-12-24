# TO THE PRINCIPLE — complete site + admin panel + API

One folder, one command: the whole thing runs again.

    python server.py

Then open:

- Store:  http://localhost:8080/
- Admin:  http://localhost:8080/admin
- Admin password: **TTP-admin-2026**  (change it in `config.json` → `admin_password`)

Only Python 3 is needed — no packages to install.

## What is inside

    server.py          the API + web server (Python standard library only)
    config.json        admin password + port
    data/db.json       all the data (products, orders, settings, ...) — saved here
    site/              the website + admin panel (same layout/UI as the original)
      index.html
      assets/          the app's JS + CSS
      images/          product photos, hero slides, lookbook media (placeholders)
      local-api.js     NOT used here — the site talks to server.py instead

## How the API works

Every call the website makes to `/api/...` is answered by `server.py` and saved to
`data/db.json`. The endpoints:

| Method | Endpoint | What it does |
|---|---|---|
| POST | `/api/auth` | checks the admin password, returns `{token}` |
| GET/PUT | `/api/settings` | store info, shipping, COD, marquee, editorial, socials |
| GET/POST/PUT/DELETE | `/api/products` | product list (`?all=1` for admin), create, edit, delete |
| GET/POST/PUT/DELETE | `/api/categories` | categories |
| GET/POST/PUT/DELETE | `/api/announcements` | top offer bar (`?active=1`) |
| GET/POST/PUT/DELETE | `/api/hero-slides` | homepage hero carousel (`?activeOnly=1`) |
| GET/POST/PUT/DELETE | `/api/lookbook` | lookbook images + reels |
| GET | `/api/reviews` | all reviews (admin only) |
| GET | `/api/reviews/<product_id>` | approved reviews for a product |
| POST | `/api/reviews` | customer submits a review (needs approval) |
| PUT | `/api/reviews/<id>/approve` | toggle approved |
| PUT | `/api/reviews/<id>/edit` | edit a review |
| DELETE | `/api/reviews/<id>` | delete a review |
| GET | `/api/reviews-latest?limit=3` | homepage reviews + rating stats |
| GET | `/api/reviews-summary/<product_id>` | count + average rating |
| GET/POST/PUT | `/api/orders` | list orders (admin), checkout creates an order, change status |
| GET | `/api/images-list` | images available on the server |
| POST | `/api/upload` | upload an image / reel, returns `{url}` |

Admin-only calls must send `Authorization: Bearer <token>` (the token comes from
`/api/auth`). The admin panel does this automatically.

## Data

- Everything is stored in `data/db.json`. Back that file up — it is your database.
- To reset to the starting data, delete `data/db.json` and restore the original
  (the shipped file is the seed: 8 products, 3 hero slides, 5 lookbook items,
  sample orders and reviews).
- The orders / customers / reviews are sample data so the dashboard is not empty.
- Images in `site/images/` are placeholders — replace them with the real files
  (same names), or upload new ones from the admin panel.

## Changing the password

Edit `config.json`:

    {
      "admin_password": "your-new-password",
      "port": 8080
    }

Restart `python server.py`. Old tokens become invalid after restart if you
delete `data/tokens.json`.

## Notes

- `server.py` listens on 127.0.0.1 (your own computer only) by default.
- If port 8080 is busy, run `PORT=9000 python server.py` or change `"port"`.
- The site folder also contains `serve.py` (the earlier offline-only server) —
  it is not needed now; `server.py` does everything.

## Hosting (online daalna)

`server.py` ab `0.0.0.0` par sunta hai aur `PORT` env variable maanta hai, to kisi bhi
Python host par seedha chal jayega.

1. Koi host lo jo Python chala sake — Render.com (free web service), Railway, Replit,
   ya apni VPS / shared hosting (jahan totheprinciple.shop abhi hai).
2. Is poore folder ko upload / git push karo.
3. Start command: `python server.py`   (host `PORT` env khud dega)
4. Hosting panel me environment variable `PORT` (aur chaho to `HOST=0.0.0.0`) set karo.
5. `config.json` me `admin_password` badal do — public site par default password mat rakho.
6. Domain (totheprinciple.shop) ko us host par point kar do.

Dhyan: `data/db.json` hi database hai. Render free / Replit jaise hosts ka disk
ephemeral hota hai (restart par data reset ho jata hai) — wahan persistent disk
(paid) lo, ya `db.json` ko regularly backup karo. VPS / shared hosting par disk
permanent hota hai.

## Flat layout (for phone upload)

Is version me saari files ek hi folder me hain (koi sub-folder nahi) —
`server.py`, `index.html`, `app.js`, `app.css`, `db.json`, `config.json`,
`render.yaml`, `requirements.txt` aur image files.

Isliye phone se GitHub par ek hi baar me "Upload files" karke saari files
select kar sakte ho. Start command wahi: `python server.py`.
