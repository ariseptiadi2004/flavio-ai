# GoFood Scraper API

FastAPI backend that scrapes restaurant and menu data from GoFood Indonesia and serves it via a REST API.

---

## Quick Start (Windows)

```
double-click run.bat
```

That's it. The script will:
1. Create `.env` from the template if missing
2. Install all Python dependencies
3. Start the server at **http://localhost:8000**

---

## Manual Start

```bash
# Install once
pip install -r requirements.txt

# Run
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Database

The backend **auto-detects** which database to use:

| Priority | Database   | When used                              |
|----------|------------|----------------------------------------|
| 1st      | PostgreSQL | `DATABASE_URL` in `.env` is reachable  |
| 2nd      | SQLite     | PostgreSQL unavailable (zero setup)    |

SQLite file (`gofood.db`) is created automatically — no configuration needed for local dev.

### Configure PostgreSQL (optional)

Edit `.env`:
```
DATABASE_URL=postgresql://user:password@localhost:5432/gofood_db
```

---

## API Endpoints

| Method | Endpoint                     | Description                          |
|--------|------------------------------|--------------------------------------|
| GET    | `/health`                    | Health check                         |
| GET    | `/stats`                     | DB counts (restaurants, menus, cities)|
| GET    | `/search?q=<query>&limit=20` | Search restaurants by name/city/category |
| GET    | `/restaurant/{id}`           | Full restaurant details + all menus  |
| GET    | `/restaurants/city/{city}`   | All restaurants in a city            |
| POST   | `/scrape`                    | Trigger scraping (body optional)     |

**Interactive docs:** http://localhost:8000/docs

### Scrape example

```bash
# Scrape all 6 default cities
curl -X POST http://localhost:8000/scrape

# Scrape specific cities
curl -X POST http://localhost:8000/scrape \
  -H "Content-Type: application/json" \
  -d '{"cities": ["purwokerto", "cilacap"]}'
```

Default target cities: `purwokerto`, `purbalingga`, `cilacap`, `banyumas`, `banjarnegara`, `baturaden`

---

## Project Structure

```
.
├── app/
│   ├── main.py       # FastAPI routes & startup logic
│   ├── services.py   # Scraper + DB service classes
│   ├── models.py     # SQLAlchemy ORM models
│   ├── schemas.py    # Pydantic request/response schemas
│   └── database.py   # DB engine (PostgreSQL / SQLite fallback)
├── .env              # Your local config (git-ignored)
├── .env.example      # Config template
├── requirements.txt  # Python dependencies
└── run.bat           # One-click launcher (Windows)
```

---

## Environment Variables

| Variable             | Default                                        | Description             |
|----------------------|------------------------------------------------|-------------------------|
| `DATABASE_URL`       | `postgresql://postgres:postgres@localhost:5432/gofood_db` | DB connection string |
| `API_HOST`           | `0.0.0.0`                                      | Bind host               |
| `API_PORT`           | `8000`                                         | Bind port               |
| `SCRAPER_MAX_WORKERS`| `10`                                           | Concurrent HTTP workers |
| `SCRAPER_RETRY_LIMIT`| `3`                                            | Retry attempts per request |
