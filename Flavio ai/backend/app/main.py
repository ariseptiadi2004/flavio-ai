"""FastAPI application with endpoints for restaurants and menus."""

import asyncio
import logging
from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from app.semantic import semantic_search

from app.database import engine, get_db, Base, SessionLocal
from app.models import Restaurant, Menu
from app.schemas import (
    RestaurantResponse,
    RestaurantSearchResponse,
    PopularMenuResponse,
    LocationRequest,
    LocationResponse,
    RecommendationRequest,
    PaginatedRestaurantResponse,
    IntentRequest,
    IntentResponse,
    ScrapeRequest,
    ScrapeResponse,
)
from app.services import GoFoodScraperService, GoFoodDatabaseService
from app.hermes_service import HermesService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Flavio AI — GoFood Backend",
    description="Backend API for Flavio AI culinary recommendation system with Ollama AI",
    version="2.1.0",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def run_startup_scrape():
    """Scrape 20 popular restaurants from first city on startup if database is empty."""
    db = SessionLocal()
    try:
        restaurant_count = db.query(Restaurant).count()
        if restaurant_count == 0:
            logger.info("Database is empty. Scraping 20 popular restaurants for dashboard in background...")
            scraper = GoFoodScraperService(db)
            first_city = GoFoodScraperService.TARGET_CITIES[0] if GoFoodScraperService.TARGET_CITIES else "purwokerto"
            await scraper.scrape(cities=[first_city], max_restaurants=20)
            logger.info("✅ Startup dashboard scrape of 20 popular restaurants complete!")
        else:
            logger.info(f"Database already contains {restaurant_count} restaurants. Skipping startup scrape.")
    except Exception as e:
        logger.error(f"❌ Error during startup dashboard scrape: {e}")
    finally:
        db.close()


@app.on_event("startup")
async def startup_event():
    """Initialize database tables on startup."""
    logger.info("Creating database tables...")
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("✅ Database tables created/verified")
        asyncio.create_task(run_startup_scrape())

        # Check Hermes availability
        hermes_ok = await HermesService.health_check()
        if hermes_ok:
            logger.info("✅ Hermes is reachable — AI intent extraction enabled")
        else:
            logger.warning("⚠️  Hermes not reachable — will use keyword fallback")
    except Exception as e:
        logger.error(f"❌ Error during startup: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Application shutting down...")


# ─────────────────────────────────────────────
# HEALTH
# ─────────────────────────────────────────────

@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    hermes_ok = await HermesService.health_check()
    return {
        "status": "ok",
        "version": "2.1.0",
        "hermes": "available" if hermes_ok else "unavailable",
        "hermes_model": "Hermes-3-Llama-3.1-8B",
    }


# ─────────────────────────────────────────────
# LEGACY ENDPOINTS (keep for backwards compat)
# ─────────────────────────────────────────────

@app.get("/search", response_model=List[RestaurantSearchResponse], tags=["Legacy"])
async def search_restaurants_legacy(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Legacy search endpoint."""
    db_service = GoFoodDatabaseService(db)
    return db_service.search_restaurants(q, limit)


@app.get("/restaurant/{restaurant_id}", response_model=RestaurantResponse, tags=["Legacy"])
async def get_restaurant_legacy(
    restaurant_id: str,
    city: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Legacy restaurant detail endpoint."""
    db_service = GoFoodDatabaseService(db)
    restaurant = db_service.get_restaurant_by_id(restaurant_id)
    if not restaurant:
        if city:
            scraper = GoFoodScraperService(db)
            await scraper.scrape(cities=[city.lower()])
            restaurant = db_service.get_restaurant_by_id(restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant


# ─────────────────────────────────────────────
# API v2 — AI INTENT
# ─────────────────────────────────────────────

@app.post("/api/ai/intent", tags=["AI"])
async def extract_intent(body: IntentRequest):
    """
    Extract search intent from natural language query using Hermes NLU.

    Hermes extracts: intent type, restaurant, menu, budget, location, search_tags.
    Falls back to keyword extraction if Hermes is unreachable.
    """
    try:
        hermes_available = await HermesService.health_check()
        intent = await HermesService.extract_intent(body.query)
        return {
            "status": "ok",
            "query": body.query,
            "intent": intent,
            "hermes_available": hermes_available,
            "model": "Hermes-3-Llama-3.1-8B",
        }
    except Exception as e:
        logger.error(f"Error at /api/ai/intent: {e}")
        return {
            "status": "error",
            "message": str(e),
            "intent": HermesService._fallback_intent(body.query),
            "hermes_available": False,
        }


@app.delete("/api/ai/cache", tags=["AI"])
async def clear_intent_cache():
    """Clear the Hermes AI intent cache."""
    count = HermesService.clear_cache()
    return {"status": "ok", "cleared": count}


# ─────────────────────────────────────────────
# API v2 — HOME
# ─────────────────────────────────────────────

@app.get("/api/home/popular", tags=["Home"])
async def get_popular_menus(
    limit: int = Query(20, ge=1, le=100),
    city: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Get popular random menu items for the homepage.

    Returns random restaurants with cheapest menu price.
    If database is empty, triggers scraping first.
    """
    try:
        db_service = GoFoodDatabaseService(db)
        restaurant_count = db.query(Restaurant).count()

        if restaurant_count == 0:
            logger.info("DB empty at /api/home/popular. Running startup scrape...")
            scraper = GoFoodScraperService(db)
            first_city = GoFoodScraperService.TARGET_CITIES[0]
            await scraper.scrape(cities=[first_city], max_restaurants=20)

        results = db_service.get_popular_restaurants(limit=limit, city=city)
        return {"status": "ok", "data": results, "count": len(results)}
    except Exception as e:
        logger.error(f"Error at /api/home/popular: {e}")
        return {"status": "error", "message": "Failed to fetch popular menus", "data": []}


# ─────────────────────────────────────────────
# API v2 — RESTAURANTS
# ─────────────────────────────────────────────

@app.get("/api/restaurants", tags=["Restaurants"])
async def get_restaurants(
    city: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Get paginated restaurant list, optionally filtered by city."""
    try:
        db_service = GoFoodDatabaseService(db)

        if city:
            city_lower = city.lower()
            existing = db_service.get_restaurants_by_city(city_lower, limit=1)
            if not existing and city_lower in [c.lower() for c in GoFoodScraperService.TARGET_CITIES]:
                logger.info(f"No data for city '{city}'. Triggering scrape...")
                scraper = GoFoodScraperService(db)
                await scraper.scrape(cities=[city_lower])

        result = db_service.get_restaurants_paginated(city=city, page=page, limit=limit)
        items = [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "category": r.category,
                "rating": r.rating,
                "image": r.image,
            }
            for r in result["items"]
        ]
        return {
            "status": "ok",
            "data": items,
            "total": result["total"],
            "page": result["page"],
            "limit": result["limit"],
            "pages": result["pages"],
        }
    except Exception as e:
        logger.error(f"Error at /api/restaurants: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch restaurants")


@app.get("/api/restaurant/{restaurant_id}", response_model=RestaurantResponse, tags=["Restaurants"])
async def get_restaurant(
    restaurant_id: str,
    city: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Get restaurant details with all menus. Triggers on-demand scraping if city provided."""
    try:
        db_service = GoFoodDatabaseService(db)
        restaurant = db_service.get_restaurant_by_id(restaurant_id)

        if not restaurant:
            if city:
                logger.info(f"Restaurant '{restaurant_id}' not found. Scraping city '{city}'...")
                scraper = GoFoodScraperService(db)
                await scraper.scrape(cities=[city.lower()])
                restaurant = db_service.get_restaurant_by_id(restaurant_id)

            if not restaurant:
                raise HTTPException(status_code=404, detail="Restaurant not found")

        return restaurant
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching restaurant: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch restaurant")


# ─────────────────────────────────────────────
# API v2 — SEARCH (with AI intent)
# ─────────────────────────────────────────────

@app.get("/api/menu/search", tags=["Search"])
async def search_menus(
    q: str = Query(..., min_length=1, description="Search keyword"),
    limit: int = Query(20, ge=1, le=100),
    ai: bool = Query(True, description="Use AI intent extraction"),
    db: Session = Depends(get_db),
):
    """
    Search menus and restaurants by keyword.

    Flow:
    1. If ai=True, sends query to Hermes for NLU intent extraction.
    2. Uses extracted parameters to search PostgreSQL.
    3. If no results, triggers GoFood scraper automatically.
    4. Returns enriched results with menu name, price, rating, image, city.
    """
    try:
        db_service = GoFoodDatabaseService(db)
        search_query = q
        intent_data = None

        # ── Step 1: Hermes NLU Intent Extraction ──────────────
        if ai:
            try:
                intent_data = await HermesService.extract_intent(q)
                logger.info(f"[Search] Hermes intent for '{q}': {intent_data}")

                intent_type = intent_data.get("intent", "menu_search")

                if intent_type == "restaurant_search" and intent_data.get("restaurant"):
                    # User is looking for a specific restaurant
                    search_query = intent_data["restaurant"]
                elif intent_data.get("menu"):
                    # User wants a specific food/drink
                    search_query = intent_data["menu"]
                elif intent_data.get("search_tags"):
                    # Mood/weather/feeling — use first tag as primary search
                    search_query = intent_data["search_tags"][0]
            except Exception as ai_err:
                logger.warning(f"[Search] Hermes failed, using raw query: {ai_err}")

        # ── Step 2: Search PostgreSQL ──────────────────────────
        results = db_service.search_menus(search_query, limit)

        # Supplement with additional search_tags if results are sparse
        if intent_data and len(results) < 3:
            tags = intent_data.get("search_tags", [])
            seen = {r["restaurant_id"] for r in results}
            for tag in tags[1:5]:   # skip first tag (already searched above)
                if len(results) >= limit:
                    break
                extra = db_service.search_menus(tag, limit - len(results))
                for item in extra:
                    if item["restaurant_id"] not in seen:
                        results.append(item)
                        seen.add(item["restaurant_id"])

        # Also try original query if different and results still sparse
        if search_query != q and len(results) < 3:
            extra = db_service.search_menus(q, limit - len(results))
            seen = {r["restaurant_id"] for r in results}
            for item in extra:
                if item["restaurant_id"] not in seen:
                    results.append(item)
                    seen.add(item["restaurant_id"])

        # ── Step 3: Scraper Fallback (only when DB has no relevant data) ──
        if not results:
            logger.info(f"[Search] No results for '{search_query}'. Triggering scraper...")
            scraper = GoFoodScraperService(db)
            city_hint = intent_data.get("location") if intent_data else None
            if city_hint and city_hint.lower() in [
                c.lower() for c in GoFoodScraperService.TARGET_CITIES
            ]:
                await scraper.scrape(cities=[city_hint.lower()], max_restaurants=20)
            else:
                await scraper.scrape(
                    cities=[GoFoodScraperService.TARGET_CITIES[0]],
                    max_restaurants=20,
                )
            # Re-run search after scrape
            results = db_service.search_menus(search_query, limit)

        return {
            "status": "ok",
            "data": results,
            "count": len(results),
            "query": q,
            "search_query": search_query,
            "intent": intent_data,
        }
    except Exception as e:
        logger.error(f"Error at /api/menu/search: {e}")
        return {"status": "error", "message": str(e), "data": [], "query": q}


# ─────────────────────────────────────────────
# API v2 — LOCATION
# ─────────────────────────────────────────────

@app.post("/api/location", tags=["Location"])
async def resolve_location(
    body: LocationRequest,
    db: Session = Depends(get_db),
):
    """Accept user GPS coordinates and return the nearest city."""
    try:
        db_service = GoFoodDatabaseService(db)
        result = db_service.get_nearest_city(body.latitude, body.longitude)

        if result:
            return {"status": "ok", "city": result["city"], "distance_km": result["distance_km"]}
        return {"status": "ok", "city": "purwokerto", "distance_km": None}
    except Exception as e:
        logger.error(f"Error at /api/location: {e}")
        return {"status": "error", "message": "Location resolution failed", "city": "purwokerto"}


# ─────────────────────────────────────────────
# API v2 — RECOMMENDATION (with AI)
# ─────────────────────────────────────────────

@app.post("/api/recommendation", tags=["Recommendation"])
async def get_recommendations(
    body: RecommendationRequest,
    db: Session = Depends(get_db),
):
    """
    Get food recommendations based on natural language query, location, and sort preference.

    Hermes NLU Flow (when query is provided):
    1. Sends query to Hermes for intent extraction → structured JSON.
    2. Routes by intent type:
       - restaurant_search → search by restaurant name
       - menu_search       → search by menu name + search_tags expansion
       - recommendation    → semantic_search on search_tags, then popular fallback
    3. Searches PostgreSQL with extracted parameters.
    4. If no results, triggers GoFood scraper automatically (no user interaction needed).
    5. Re-runs search and returns results.

    PostgreSQL is the single source of truth.
    Hermes never invents restaurants or menus.
    """
    try:
        db_service = GoFoodDatabaseService(db)
        city = body.city
        sort = body.sort or "popular"
        limit = body.limit or 20
        intent_data = None

        # ── Step 1: Hermes NLU Intent Extraction ──────────────
        if body.query:
            try:
                intent_data = await HermesService.extract_intent(body.query)
                logger.info(f"[Recommendation] Hermes intent: {intent_data}")
                print("\n===== HERMES INTENT =====")
                print(intent_data)
                print("========================\n")

                # Derive city from intent location if not explicitly provided
                if not city and intent_data.get("location"):
                    city = intent_data["location"]

                # Derive sort from budget (cheap → price_asc)
                if not body.sort and intent_data.get("budget") == "cheap":
                    sort = "price_asc"

            except Exception as ai_err:
                logger.warning(f"[Recommendation] Hermes failed: {ai_err}")

        # ── Step 2: Resolve city from GPS coordinates ──────────
        if not city and body.latitude and body.longitude:
            nearest = db_service.get_nearest_city(body.latitude, body.longitude)
            if nearest:
                city = nearest["city"]

        # ── Step 3: PostgreSQL Search by Intent Type ───────────
        results = []
        intent_type = intent_data.get("intent", "recommendation") if intent_data else "recommendation"
        search_tags = intent_data.get("search_tags", []) if intent_data else []

        if intent_type == "restaurant_search" and intent_data and intent_data.get("restaurant"):
            # ── 3a: Specific restaurant search ────────────────
            restaurant_name = intent_data["restaurant"]
            results = db_service.search_menus(restaurant_name, limit)
            logger.info(f"[Recommendation] restaurant_search: '{restaurant_name}' → {len(results)} results")

        elif intent_type == "menu_search" and intent_data and intent_data.get("menu"):
            # ── 3b: Specific menu search ───────────────────────
            menu_name = intent_data["menu"]

            # Try semantic expansion first, then direct menu match
            semantic_keywords = semantic_search(menu_name)
            print("SEMANTIC =", semantic_keywords)

            if semantic_keywords:
                seen = set()
                for keyword in semantic_keywords:
                    for item in db_service.search_menus(keyword, limit=10):
                        if item["restaurant_id"] not in seen:
                            results.append(item)
                            seen.add(item["restaurant_id"])
            else:
                results = db_service.search_menus(menu_name, limit)

            # Supplement with additional search_tags if sparse
            if len(results) < 5 and search_tags:
                seen = {r["restaurant_id"] for r in results}
                for tag in search_tags[:5]:
                    if len(results) >= limit:
                        break
                    for item in db_service.search_menus(tag, limit - len(results)):
                        if item["restaurant_id"] not in seen:
                            results.append(item)
                            seen.add(item["restaurant_id"])

            logger.info(f"[Recommendation] menu_search: '{menu_name}' → {len(results)} results")

        elif intent_type == "recommendation" and search_tags:
            # ── 3c: Mood/weather/feeling → expand via search_tags ──
            print("SEARCH_TAGS =", search_tags)
            seen = set()
            for tag in search_tags:
                if len(results) >= limit:
                    break
                for item in db_service.search_menus(tag, limit=10):
                    if item["restaurant_id"] not in seen:
                        results.append(item)
                        seen.add(item["restaurant_id"])

            # Also try semantic_search on each tag
            if len(results) < 5:
                for tag in search_tags[:3]:
                    semantic_keywords = semantic_search(tag)
                    for keyword in semantic_keywords:
                        if len(results) >= limit:
                            break
                        for item in db_service.search_menus(keyword, limit=5):
                            if item["restaurant_id"] not in {r["restaurant_id"] for r in results}:
                                results.append(item)

            logger.info(f"[Recommendation] recommendation (tags) → {len(results)} results")

        else:
            # ── 3d: No intent / generic → top-rated or popular ─
            if sort == "rating":
                results = db_service.get_restaurants_by_rating(limit=limit, city=city)
            else:
                results = db_service.get_popular_restaurants(limit=limit, city=city)

        # ── Step 4: Scraper Fallback (only when PostgreSQL has no relevant data) ──
        if not results:
            logger.info(f"[Recommendation] No results. Auto-triggering scraper for city: {city or 'default'}...")
            scraper = GoFoodScraperService(db)
            target = [city] if city and city.lower() in [
                c.lower() for c in GoFoodScraperService.TARGET_CITIES
            ] else None
            await scraper.scrape(cities=target, max_restaurants=20)

            # Re-run search after scrape
            if intent_type == "restaurant_search" and intent_data and intent_data.get("restaurant"):
                results = db_service.search_menus(intent_data["restaurant"], limit)
            elif intent_type == "menu_search" and intent_data and intent_data.get("menu"):
                results = db_service.search_menus(intent_data["menu"], limit)
            elif sort == "rating":
                results = db_service.get_restaurants_by_rating(limit=limit, city=city)
            elif sort == "price_asc":
                results = db_service.get_cheapest_menus(limit=limit, city=city)
            else:
                results = db_service.get_popular_restaurants(limit=limit, city=city)

        print("\n===== FINAL API RESULTS =====")
        for r in results[:10]:
            print(r["restaurant_name"], "|", r["menu_name"])

        return {
            "status": "ok",
            "data": results,
            "count": len(results),
            "city": city,
            "sort": sort,
            "intent": intent_data,
        }
    except Exception as e:
        logger.error(f"Error at /api/recommendation: {e}")
        return {"status": "error", "message": "Recommendation failed", "data": []}


# ─────────────────────────────────────────────
# API v2 — SCRAPE
# ─────────────────────────────────────────────

@app.post("/api/scrape", response_model=ScrapeResponse, tags=["Scraping"])
async def trigger_scrape(
    request: Optional[ScrapeRequest] = None,
    db: Session = Depends(get_db),
):
    """Trigger on-demand scraping for specified cities."""
    try:
        cities = request.cities if request and request.cities else None
        logger.info(f"Manual scrape triggered for cities: {cities or 'default'}")
        scraper = GoFoodScraperService(db)
        stats = await scraper.scrape(cities)
        return ScrapeResponse(
            status="success",
            message="Scraping completed successfully",
            restaurants_added=stats.get("restaurants", 0),
            menus_added=stats.get("menus", 0),
            errors=stats.get("errors", 0),
        )
    except Exception as e:
        logger.error(f"Error during scraping: {e}")
        raise HTTPException(status_code=500, detail=f"Scraping failed: {str(e)}")


@app.post("/scrape", response_model=ScrapeResponse, tags=["Legacy"])
async def trigger_scrape_legacy(
    request: Optional[ScrapeRequest] = None,
    db: Session = Depends(get_db),
):
    """Legacy scrape endpoint."""
    return await trigger_scrape(request, db)


# ─────────────────────────────────────────────
# API v2 — CATEGORIES & CITIES
# ─────────────────────────────────────────────

@app.get("/api/categories", tags=["Metadata"])
async def get_categories(db: Session = Depends(get_db)):
    """Get all distinct food categories in the database."""
    try:
        db_service = GoFoodDatabaseService(db)
        categories = db_service.get_categories()
        return {"status": "ok", "data": categories}
    except Exception as e:
        logger.error(f"Error at /api/categories: {e}")
        return {"status": "error", "data": []}


@app.get("/api/cities", tags=["Metadata"])
async def get_cities(db: Session = Depends(get_db)):
    """Get all distinct cities available in the database."""
    try:
        db_service = GoFoodDatabaseService(db)
        cities = db_service.get_cities()
        all_cities = list(set(cities + GoFoodScraperService.TARGET_CITIES))
        all_cities.sort()
        return {"status": "ok", "data": all_cities}
    except Exception as e:
        logger.error(f"Error at /api/cities: {e}")
        return {"status": "error", "data": GoFoodScraperService.TARGET_CITIES}


# ─────────────────────────────────────────────
# API v2 — STATS
# ─────────────────────────────────────────────

@app.get("/api/stats", tags=["Statistics"])
@app.get("/stats", tags=["Legacy"])
async def get_statistics(db: Session = Depends(get_db)):
    """Get database statistics."""
    try:
        restaurant_count = db.query(Restaurant).count()
        menu_count = db.query(Menu).count()
        cities = db.query(Restaurant.city).distinct().all()
        cities_list = [c[0] for c in cities]
        hermes_ok = await HermesService.health_check()
        return {
            "restaurants": restaurant_count,
            "menus": menu_count,
            "cities": cities_list,
            "city_count": len(cities_list),
            "hermes": "available" if hermes_ok else "unavailable",
        }
    except Exception as e:
        logger.error(f"Error getting statistics: {e}")
        raise HTTPException(status_code=500, detail="Failed to get statistics")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
