# AUCTRA — Discover. Bid. Win.

Premium 3D online auction marketplace built with **Python + Django** (backend),
**HTML / CSS / vanilla JavaScript + Three.js + GSAP** (frontend, no React/Vue),
**Django Channels WebSockets** for live bidding, and **Django REST Framework** APIs.

Dark navy / electric-blue design system, fully responsive, prices in PKR (Rs),
system font stacks only — Avenir Next / Segoe UI headings, humanist body text,
no Google Fonts. Scroll-driven 3D card entrances and hero parallax throughout.

---

## Quick start (Mac)

You need **Python 3.10 or newer** (`python3 --version`). On older Macs the
system Python is 3.9, which is too old for Django 5.1 — install a current
Python from <https://www.python.org/downloads/> first, then use that version
(e.g. `python3.13 -m venv .venv`).

First unzip `AUCTRA.zip` (it creates an `AUCTRA` folder, usually in Downloads),
then in Terminal:

```bash
cd AUCTRA
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open <http://127.0.0.1:8000/> in your browser.

### Quick start (Windows)

```bat
cd AUCTRA
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd backend
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Then open <http://127.0.0.1:8000/>.

> Full documentation — research, architecture, database design, every feature,
> admin login, troubleshooting — is in **`AUCTRA-Project-Documentation.pdf`**
> in this folder.

> `runserver` uses Daphne (ASGI), so WebSocket live bidding works out of the box.

### Demo accounts (seed data)

Password for every demo account: **`AuctraDemo123!`**

| Username | Role |
|---|---|
| `admin` | Staff / superuser (custom admin panel + Django admin) |
| `demo` | Buyer & seller |
| `ahmed_collects`, `sara_luxury`, `omar_motors`, `zoya_gallery` | Sellers |
| `bilal_bids`, `fatima_finds`, `hassan_hunts` | Buyers |

Change or delete these before any public deployment.

### Useful commands

```bash
python manage.py test auctions          # run the test suite (22 tests)
python manage.py check                  # Django system checks
python manage.py seed_demo              # (re)create demo data — safe to run twice
python manage.py close_expired_auctions # close expired lots & pick winners (cron in production)
python manage.py createsuperuser        # create your own admin
```

Password-reset emails print to the terminal in development (console email backend).

---

## What's inside

**Public:** Home (Three.js 3D gavel hero, particles, mouse parallax, scroll-driven 3D
reveals via GSAP ScrollTrigger, reduced-motion & no-WebGL fallbacks), About, All Auctions (search, category/price filters, sorting,
live/upcoming/featured/completed), Categories, Auction Detail (gallery, live countdown,
bid history, place bid, watchlist, report, seller review, related lots), How It Works,
Contact (saved to DB), FAQ, Privacy, Terms, newsletter signup (saved to DB).

**Auth:** Register (buyer/seller/both), login, logout, forgot/reset password, profiles,
role-based permissions, suspended-account enforcement.

**Buyer dashboard:** Overview stats, My Bids (leading/outbid), Watchlist, Won Auctions,
Bid History, Notifications, Profile, Account Settings.

**Seller dashboard:** Overview, Create Auction (multi-image upload with type/size validation),
My Listings, Edit (blocked once live bids exist), Cancel (only before first bid),
Performance (bids/views chart), public Seller Profile with reviews.

**Admin:** Custom staff panel — dashboard, user management (suspend/reinstate),
auction management (approve/reject/feature/cancel), category CRUD, bid monitoring,
reports & analytics — plus full Django admin at `/django-admin/`.

**Bidding engine (server-side, never trusts the browser):** authenticated-only,
no bidding on your own listing, minimum increment enforced, bids rejected before start /
after close, `select_for_update` row locking inside a DB transaction for simultaneous bids,
every bid stored, outbid + seller notifications, automatic closing with winner calculation
(including reserve-price and no-bid cases), idempotent closing.

**Real-time:** Channels WebSocket consumer at `ws/auctions/<id>/` broadcasts new bids and
auction closing; the bid form still works via normal POST if WebSockets are unavailable.

**API:** `GET /api/auctions/`, `GET /api/auctions/<slug>/`, `GET /api/auctions/<slug>/bids/`,
`POST /api/auctions/<slug>/bid/` (authenticated), `GET /api/categories/`.

**Models:** UserProfile, Category, AuctionListing, AuctionImage, Bid, Watchlist,
Notification, AuctionResult, SellerReview, Report, ContactMessage, NewsletterSubscriber —
with foreign keys, constraints, indexes and timestamps.

## Project structure

```
AUCTRA/
  backend/
    manage.py
    config/          settings, urls, asgi (HTTP + WebSockets), wsgi
    core/            home/public pages, contact, newsletter
    accounts/        profiles, registration, seller public page
    auctions/        models, bidding engine (services.py), views, API,
                     websocket consumer, seed + close commands, tests
    dashboard/       buyer/seller dashboards + custom admin panel
    notifications/   notification model
    templates/       HTML templates (base, core, auctions, dashboard, registration…)
    static/          css/auctra.css, js/auctra.js, js/hero3d.js
    media/           uploaded + seeded images (generated locally)
  requirements.txt
  .env.example
  README.md
  AUCTRA-Project-Documentation.pdf
```

Frontend templates/static live inside the Django project so every page is wired to real
backend data — no dead buttons, no fake forms.

## Configuration

Copy `.env.example` to `.env` (project root) and set values. Key variables:
`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_TIME_ZONE`.
Settings read `.env` automatically; real environment variables win.

## Production notes

1. Set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, and real `DJANGO_ALLOWED_HOSTS`.
   HTTPS hardening (SSL redirect, secure cookies, HSTS) turns on automatically when DEBUG is off.
2. **PostgreSQL:** uncomment `psycopg` in `requirements.txt`, install it, set `POSTGRES_*`
   env vars, run `python manage.py migrate`.
3. **Redis channel layer:** uncomment `channels-redis`, set `REDIS_URL`.
4. Serve with Daphne behind Nginx/Caddy, e.g.
   `daphne -b 0.0.0.0 -p 8000 config.asgi:application`, and run
   `python manage.py collectstatic` (add WhiteNoise or serve `/static/` from the proxy).
5. Schedule `python manage.py close_expired_auctions` every minute (cron) so lots close
   even when nobody is viewing them. (Pages also close expired lots lazily on access.)
6. Configure a real SMTP `EMAIL_BACKEND` for password resets.
7. Delete demo accounts and change all passwords.

## Security

CSRF protection on every form, server-side validation for bids and uploads
(image type + 5 MB limit), role/ownership permission checks, suspended-account blocking,
environment-based secrets, and Django's password hashing/session handling throughout.
