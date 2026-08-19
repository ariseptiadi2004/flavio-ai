"""Service layer for restaurant/menu scraping and database operations."""

import asyncio
import aiohttp
import hashlib
from typing import Dict, List, Optional, Tuple, Set
from datetime import datetime
from fake_useragent import UserAgent
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from sqlalchemy import case
import logging

from app.models import Restaurant, Menu
from app.schemas import RestaurantCreate, MenuCreate

logger = logging.getLogger(__name__)


class GoFoodDatabaseService:
    """Service for database operations."""

    def __init__(self, db: Session):
        self.db = db

    def restaurant_exists(self, restaurant_id: str) -> bool:
        """Check if restaurant exists in database."""
        return (
            self.db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
            is not None
        )

    def create_restaurant(self, restaurant: RestaurantCreate) -> Restaurant:
        """Create new restaurant with menus."""
        db_restaurant = Restaurant(
            id=restaurant.id,
            name=restaurant.name,
            city=restaurant.city,
            area=restaurant.area,
            category=restaurant.category,
            rating=restaurant.rating,
            total_ratings=restaurant.total_ratings,
            image=restaurant.image,
            latitude=restaurant.latitude,
            longitude=restaurant.longitude,
        )

        # Add menus
        if restaurant.menus:
            for menu_data in restaurant.menus:
                menu = Menu(
                    id=menu_data.id,
                    name=menu_data.name,
                    price=menu_data.price,
                    restaurant_id=restaurant.id,
                )
                db_restaurant.menus.append(menu)

        self.db.add(db_restaurant)
        self.db.commit()
        self.db.refresh(db_restaurant)
        return db_restaurant

    def search_restaurants(self, query: str, limit: int = 20) -> List[Restaurant]:
        """Search restaurants by name or city."""
        search_pattern = f"%{query}%"
        restaurants = (
            self.db.query(Restaurant)
            .filter(
                or_(
                    Restaurant.name.ilike(search_pattern),
                    Restaurant.city.ilike(search_pattern),
                    Restaurant.category.ilike(search_pattern),
                )
            )
            .limit(limit)
            .all()
        )
        return restaurants

    def search_menus(self, query: str, limit: int = 20) -> List[dict]:
            search_pattern = f"%{query}%"

            results = []
            seen_ids = set()

            # PRIORITAS 1: Cari menu dulu
            menu_matches = (
            self.db.query(Menu)
            .filter(Menu.name.ilike(search_pattern))
            .all()
            )
            print("MENU MATCHES =", len(menu_matches))

            for x in menu_matches[:10]:
                print("MENU:", x.name)
            scored_results = []

            for m in menu_matches:

                if not m.restaurant:
                    continue
                menu_name = m.name.lower()
                query_lower = query.lower()

                score = 0

                # Exact match
                if menu_name == query_lower:
                    score += 1000

                # Diawali keyword
                elif menu_name.startswith(query_lower):
                    score += 500

                # Kata pertama adalah keyword
                elif menu_name.split()[0] == query_lower:
                    score += 400

                # Mengandung keyword
                elif query_lower in menu_name:
                    score += 100

                # bonus rating
                if m.restaurant.rating:
                    score += m.restaurant.rating

                scored_results.append((score, m))    
                print(
                score,
                m.name,
                m.restaurant.name
                )   

            # SORTING BERDASARKAN SCORE
            scored_results.sort(
            key=lambda x: x[0],
            reverse=True
                )

            for score, m in scored_results:
                print(
                 "CHECK:",
                score,
                m.name,
                m.restaurant.name
            )
                if m.restaurant.id in seen_ids:
                        
                    continue

                seen_ids.add(m.restaurant.id)
                print(
                    "ADD:",
                     m.name,
                    m.restaurant.name
                 )
                results.append({
                    "restaurant_id": m.restaurant.id,
                    "restaurant_name": m.restaurant.name,
                    "menu_name": m.name,
                    "category": m.restaurant.category,
                    "price": m.price,
                    "rating": m.restaurant.rating,
                    "image_url": m.restaurant.image,
                    "city": m.restaurant.city,
                    "latitude": m.restaurant.latitude,
                    "longitude": m.restaurant.longitude,
                })

            # PRIORITAS 2: Kalau hasil masih sedikit, cari restoran
            if len(results) < limit:

                restaurants = (
                    self.db.query(Restaurant)
                    .filter(
                        or_(
                            Restaurant.name.ilike(search_pattern),
                            Restaurant.category.ilike(search_pattern),
                        )
                    )
                    .all()
                )

                for r in restaurants:

                    if r.id in seen_ids:
                        continue

                    seen_ids.add(r.id)

                    prices = sorted(
                        [m.price for m in r.menus if m.price and m.price > 0]
                    )

                    median_price = None

                    if prices:
                        n = len(prices)

                        if n % 2 == 0:
                            median_price = (
                                prices[n // 2 - 1] +
                                prices[n // 2]
                            ) / 2
                        else:
                            median_price = prices[n // 2]

                    results.append({
                        "restaurant_id": r.id,
                        "restaurant_name": r.name,
                        "menu_name": r.name,
                        "category": r.category,
                        "price": round(median_price) if median_price else None,
                        "rating": r.rating,
                        "image_url": r.image,
                        "city": r.city,
                        "latitude": r.latitude,
                        "longitude": r.longitude,
                    })

            return results[:limit]

    def get_restaurant_by_id(self, restaurant_id: str) -> Optional[Restaurant]:
        """Get restaurant with menus by ID."""
        return self.db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()

    def get_restaurants_by_city(self, city: str, limit: int = 50) -> List[Restaurant]:
        """Get all restaurants in a city."""
        return (
            self.db.query(Restaurant)
            .filter(Restaurant.city.ilike(f"%{city}%"))
            .limit(limit)
            .all()
        )

    def get_popular_restaurants(self, limit: int = 20, city: Optional[str] = None) -> List[dict]:
        """Get random popular restaurants from database, optionally filtered by city."""
        import random
        from sqlalchemy import func as sqlfunc
        query = self.db.query(Restaurant)
        if city:
            query = query.filter(Restaurant.city.ilike(f"%{city}%"))
        # Order randomly using SQLite RANDOM()
        restaurants = query.order_by(sqlfunc.random()).limit(limit * 2).all()
        # Shuffle for extra randomness and trim
        random.shuffle(restaurants)
        restaurants = restaurants[:limit]
        results = []
        for r in restaurants:
            cheapest = None
            if r.menus:
                valid_menus = [m for m in r.menus if m.price is not None]
                if valid_menus:
                    cheapest = min(valid_menus, key=lambda m: m.price)
                prices = sorted([m.price for m in valid_menus])
                n = len(prices)
                if n % 2 == 0:
                    median_price = (prices[n//2 - 1] + prices[n//2]) / 2
                else:
                    median_price = prices[n//2]

                results.append({
                    "restaurant_id": r.id,
                    "restaurant_name": r.name,
                    "menu_name": r.name,
                    "category": r.category,
                    "price": round(median_price),
                    "rating": r.rating,
                    "image_url": r.image,
                    "city": r.city,
                    "latitude": r.latitude,
                    "longitude": r.longitude,
                })
        return results

    def get_restaurants_by_rating(self, limit: int = 20, city: Optional[str] = None) -> List[dict]:
        """Get top-rated restaurants."""
        query = self.db.query(Restaurant).filter(Restaurant.rating.isnot(None))
        if city:
            query = query.filter(Restaurant.city.ilike(f"%{city}%"))
        restaurants = query.order_by(Restaurant.rating.desc()).limit(limit).all()
        results = []
        for r in restaurants:
            cheapest = None
            if r.menus:
                valid_menus = [m for m in r.menus if m.price is not None]
                if valid_menus:
                    cheapest = min(valid_menus, key=lambda m: m.price)
                prices = sorted([m.price for m in valid_menus])

                n = len(prices)

                if n % 2 == 0:
                    median_price = (prices[n//2 - 1] + prices[n//2]) / 2
                else:
                    median_price = prices[n//2]

                results.append({
                    "restaurant_id": r.id,
                    "restaurant_name": r.name,
                    "menu_name": r.name,
                    "category": r.category,
                    "price": round(median_price),
                    "rating": r.rating,
                    "image_url": r.image,
                    "city": r.city,
                    "latitude": r.latitude,
                    "longitude": r.longitude,
                })
        return results

    def get_cheapest_menus(self, limit: int = 20, city: Optional[str] = None) -> List[dict]:
        """Get restaurants with cheapest menu prices."""
        query = self.db.query(Restaurant)
        if city:
            query = query.filter(Restaurant.city.ilike(f"%{city}%"))
        restaurants = query.all()
        results = []
        for r in restaurants:
            if r.menus:
                valid_menus = [
                    m for m in r.menus
                    if m.price is not None and m.price > 0
        ]

            if valid_menus:

                cheapest = min(valid_menus, key=lambda m: m.price)
                prices = sorted([m.price for m in valid_menus])

                n = len(prices)

                if n % 2 == 0:
                    median_price = (prices[n//2 - 1] + prices[n//2]) / 2
                else:
                    median_price = prices[n//2]

                results.append({
                    "restaurant_id": r.id,
                    "restaurant_name": r.name,

                    # tampilkan nama restoran
                    "menu_name": r.name,

                    # tampilkan harga menu termahal
                    "price": round(median_price),

                    "category": r.category,
                    "rating": r.rating,
                    "image_url": r.image,
                    "city": r.city,
                    "latitude": r.latitude,
                    "longitude": r.longitude,

                    # tetap pakai harga termahal untuk sorting
                    "sort_price": round(median_price),
                })
        # Sort by cheapest price
        results.sort(key=lambda x: x["sort_price"])
        return results[:limit]

    def get_categories(self) -> List[str]:
        """Get distinct non-empty category list from database."""
        rows = self.db.query(Restaurant.category).distinct().all()
        return [r[0] for r in rows if r[0] and r[0].strip()]

    def get_cities(self) -> List[str]:
        """Get distinct city list from database."""
        rows = self.db.query(Restaurant.city).distinct().all()
        return [r[0] for r in rows if r[0] and r[0].strip()]

    def get_restaurants_paginated(
        self, city: Optional[str] = None, page: int = 1, limit: int = 20
    ) -> dict:
        """Get paginated restaurant list."""
        query = self.db.query(Restaurant)
        if city:
            query = query.filter(Restaurant.city.ilike(f"%{city}%"))
        total = query.count()
        offset = (page - 1) * limit
        items = query.offset(offset).limit(limit).all()
        return {
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit,
        }

    def get_nearest_city(self, lat: float, lon: float) -> Optional[dict]:
        """Find nearest city in DB using Haversine distance."""
        import math
        cities_rows = self.db.query(
            Restaurant.city, Restaurant.latitude, Restaurant.longitude
        ).filter(
            Restaurant.latitude.isnot(None),
            Restaurant.longitude.isnot(None),
        ).all()

        if not cities_rows:
            return None

        # Aggregate per city (average center)
        city_coords: Dict[str, List[float]] = {}
        for city, r_lat, r_lon in cities_rows:
            if city not in city_coords:
                city_coords[city] = [0.0, 0.0, 0]
            city_coords[city][0] += r_lat
            city_coords[city][1] += r_lon
            city_coords[city][2] += 1

        best_city = None
        best_dist = float("inf")

        def haversine(lat1, lon1, lat2, lon2):
            R = 6371
            dlat = math.radians(lat2 - lat1)
            dlon = math.radians(lon2 - lon1)
            a = (math.sin(dlat / 2) ** 2 +
                 math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
                 math.sin(dlon / 2) ** 2)
            return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        for city, (sum_lat, sum_lon, count) in city_coords.items():
            c_lat = sum_lat / count
            c_lon = sum_lon / count
            dist = haversine(lat, lon, c_lat, c_lon)
            if dist < best_dist:
                best_dist = dist
                best_city = {"city": city, "latitude": c_lat, "longitude": c_lon, "distance_km": round(dist, 2)}

        return best_city

class GoFoodScraperService:
    """Service for scraping GoFood data and saving to database."""

    TARGET_CITIES = [
        "purwokerto",
        "purbalingga",
        "cilacap",
        "banyumas",
        "banjarnegara",
        "baturaden",
    ]

    BASE_URL = "https://gofood.co.id"
    API_OUTLETS = "https://gofood.co.id/api/outlets"

    @classmethod
    def fetch_build_id(cls) -> str:
        """Fetch the current Next.js build ID from the GoFood website dynamically."""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        try:
            import requests
            import re
            res = requests.get(cls.BASE_URL, headers=headers, timeout=10)
            if res.status_code == 200:
                match = re.search(r'"buildId":"([^"]+)"', res.text)
                if match:
                    build_id = match.group(1)
                    logger.info(f"Dynamically detected GoFood Next.js build ID: {build_id}")
                    return build_id
                
                # Fallback manifest matching
                match = re.search(r'/_next/static/([^/]+)/_buildManifest.js', res.text)
                if match:
                    build_id = match.group(1)
                    logger.info(f"Dynamically detected GoFood Next.js build ID (manifest): {build_id}")
                    return build_id
        except Exception as e:
            logger.error(f"Failed to fetch dynamic GoFood build ID ({e}). Using fallback.")
        return "18.1.0"

    def __init__(self, db: Session, max_workers: int = 10, retry_limit: int = 3):
        """Initialize scraper service."""
        self.db = db
        self.db_service = GoFoodDatabaseService(db)
        self.max_workers = max_workers
        self.retry_limit = retry_limit
        self.ua = UserAgent()
        self.version = self.fetch_build_id()

        # Deduplication sets
        self.seen_restaurants: Set[str] = set()
        self.seen_menus: Set[str] = set()

        # Statistics
        self.stats = {
            "restaurants": 0,
            "menus": 0,
            "errors": 0,
            "skipped": 0,
            "duplicates": 0,
        }

        # Semaphore for rate limiting
        self.semaphore = asyncio.Semaphore(max_workers)

    def _generate_restaurant_key(self, name: str, lat: float, lon: float) -> str:
        """Generate unique key for restaurant deduplication."""
        key = f"{name}_{lat}_{lon}"
        return hashlib.md5(key.encode()).hexdigest()

    def _generate_menu_key(self, restaurant_id: str, menu_name: str) -> str:
        """Generate unique key for menu deduplication."""
        key = f"{restaurant_id}_{menu_name}"
        return hashlib.md5(key.encode()).hexdigest()

    async def _fetch_with_retry(
        self,
        session: aiohttp.ClientSession,
        url: str,
        method: str = "GET",
        json_data: dict = None,
    ) -> Optional[dict]:
        """Fetch URL with retry logic."""
        async with self.semaphore:
            for attempt in range(self.retry_limit):
                try:
                    headers = {"User-Agent": self.ua.random}

                    if method == "POST":
                        headers["Content-Type"] = "application/json"
                        headers["Accept"] = "application/json"
                        headers["Origin"] = self.BASE_URL
                        headers["Referer"] = f"{self.BASE_URL}/"
                        
                        # Add CSRF token from cookies
                        import urllib.parse
                        cookies = session.cookie_jar.filter_cookies(self.BASE_URL)
                        xsrf_token = cookies.get("XSRF-TOKEN")
                        if xsrf_token:
                            token_val = urllib.parse.unquote(xsrf_token.value)
                            headers["x-xsrf-token"] = token_val
                            headers["x-csrf-token"] = token_val

                    if method == "GET":
                        async with session.get(
                            url, headers=headers, timeout=30
                        ) as response:
                            if response.status == 200:
                                return await response.json()
                            elif response.status in [404, 403]:
                                logger.warning(f"Status {response.status} for {url}")
                                return None
                    else:  # POST
                        async with session.post(
                            url, json=json_data, headers=headers, timeout=30
                        ) as response:
                            if response.status == 200:
                                return await response.json()
                            elif response.status in [404, 403]:
                                logger.warning(f"Status {response.status} for {url}")
                                return None

                    await asyncio.sleep(2**attempt)

                except asyncio.TimeoutError:
                    logger.warning(f"Timeout on attempt {attempt + 1} for {url}")
                except Exception as e:
                    logger.error(f"Error on attempt {attempt + 1} for {url}: {e}")

                if attempt < self.retry_limit - 1:
                    await asyncio.sleep(2**attempt)

            self.stats["errors"] += 1
            return None

    async def _get_city_path(self, session: aiohttp.ClientSession, city_name: str) -> Optional[str]:
        """Get the GoFood path for a city name by searching the cities list."""
        url = f"{self.BASE_URL}/_next/data/{self.version}/id/cities.json"
        data = await self._fetch_with_retry(session, url)
        if data and "pageProps" in data and "contents" in data["pageProps"]:
            try:
                cities_list = data["pageProps"]["contents"][0]["data"]
                for city in cities_list:
                    if city.get("name", "").lower() == city_name.lower():
                        return city.get("path")
            except Exception as e:
                logger.error(f"Error parsing cities.json: {e}")
        return None

    async def _get_city_location(
        self, session: aiohttp.ClientSession, city_path: str
    ) -> Optional[Tuple[float, float]]:
        """Get latitude and longitude for a city path."""
        parts = city_path.strip("/").split("/")
        service_area = parts[0]
        
        # If the second part is 'restaurants', the locality query parameter is empty
        locality = ""
        if len(parts) > 1 and parts[1] != "restaurants":
            locality = parts[1]
        
        url = f"{self.BASE_URL}/_next/data/{self.version}/id{city_path}/near_me.json?service_area={service_area}&locality={locality}&category=near_me"

        data = await self._fetch_with_retry(session, url)
        if data and "pageProps" in data:
            try:
                location = data["pageProps"]["userLocation"]["chosenLocation"]
                return (location["latitude"], location["longitude"])
            except KeyError:
                logger.error(f"Could not extract location for path {city_path}")

        return None

    async def _fetch_restaurants_page(
        self,
        session: aiohttp.ClientSession,
        latitude: float,
        longitude: float,
        page_token: str,
    ) -> Optional[dict]:
        """Fetch a page of restaurants."""
        payload = {
            "code": "NEAR_ME",
            "country_code": "ID",
            "language": "id",
            "location": {"latitude": latitude, "longitude": longitude},
            "pageSize": 12,
            "pageToken": str(page_token),
            "timezone": "Asia/Jakarta",
        }

        return await self._fetch_with_retry(
            session, self.API_OUTLETS, method="POST", json_data=payload
        )

    async def _fetch_restaurant_details(
        self, session: aiohttp.ClientSession, restaurant_id: str, city: str
    ) -> Optional[dict]:
        """Fetch detailed restaurant information including menu."""
        url = f"{self.BASE_URL}/_next/data/{self.version}/id/{city}/restaurant/{restaurant_id}.json?id={restaurant_id}"
        data = await self._fetch_with_retry(session, url)
        
        # Follow Next.js redirects if present
        if data and "pageProps" in data and "__N_REDIRECT" in data["pageProps"]:
            redirect_path = data["pageProps"]["__N_REDIRECT"]
            logger.info(f"Following Next.js redirect to: {redirect_path}")
            redirect_url = f"{self.BASE_URL}/_next/data/{self.version}/id{redirect_path}.json?id={restaurant_id}"
            data = await self._fetch_with_retry(session, redirect_url)
            
        return data

    async def _process_restaurant(
        self, session: aiohttp.ClientSession, outlet: dict, city: str
    ):
        """Process a single restaurant and its menu."""
        try:
            # Extract basic info
            core = outlet.get("core", {})
            restaurant_name = core.get("displayName", "Unknown")
            restaurant_id = core.get("key", "").split("/")[-1]

            # Get location
            location = core.get("location", {})
            latitude = location.get("latitude", 0.0)
            longitude = location.get("longitude", 0.0)




            # Check for duplicate restaurant
            rest_key = self._generate_restaurant_key(
                restaurant_name, latitude, longitude
            )
            if rest_key in self.seen_restaurants:
                self.stats["duplicates"] += 1
                return

            # Check if already in database
            if self.db_service.restaurant_exists(restaurant_id):
                self.stats["skipped"] += 1
                return

            self.seen_restaurants.add(rest_key)

            # Get address and other info
            address = location.get("address", "")
            tags = core.get("tags", [])
            category = tags[0].get("displayName", "") if tags else ""

            # Handle ratings/ratings total across different schemas
            ratings_data = outlet.get("ratings")
            if isinstance(ratings_data, dict):
                rating = ratings_data.get("average")
                total_ratings = ratings_data.get("total", 0)
            else:
                rating = float(ratings_data) if ratings_data is not None else None
                total_ratings = outlet.get("review_count", 0)

            # Handle cover image across different schemas
            image_data = outlet.get("image")
            if isinstance(image_data, dict):
                image = image_data.get("imageUrl", "")
            else:
                image = outlet.get("media", {}).get("coverImgUrl", "")

            # Fetch detailed menu
            details = await self._fetch_restaurant_details(session, restaurant_id, city)

            menus = []
            if details and "pageProps" in details:
                try:
                    outlet = details["pageProps"].get("outlet", {})
                    menu_items = []
                    
                    if "catalog" in outlet and "sections" in outlet["catalog"]:
                        # New format (18.1.0+)
                        for section in outlet["catalog"]["sections"]:
                            for item in section.get("items", []):
                                menu_name = item.get("displayName", "Unknown")
                                menu_id = item.get("uid", item.get("key", ""))
                                # Price schema: {'currencyCode': 'IDR', 'units': 14000, 'nanos': 0}
                                price = item.get("price", {}).get("units", 0)
                                menu_items.append({
                                    "name": menu_name,
                                    "id": menu_id,
                                    "price": price
                                })
                    elif "menu" in outlet and "items" in outlet["menu"]:
                        # Old format
                        for item in outlet["menu"]["items"]:
                            menu_name = item.get("name", "Unknown")
                            menu_id = item.get("id", "")
                            price = item.get("price", {}).get("value", 0)
                            menu_items.append({
                                "name": menu_name,
                                "id": menu_id,
                                "price": price
                            })

                    # Process each menu item
                    for item in menu_items:
                        menu_name = item["name"]
                        menu_id = item["id"]
                        price = item["price"]

                        # Check for duplicate menu
                        menu_key = self._generate_menu_key(restaurant_id, menu_name)
                        if menu_key in self.seen_menus:
                            continue

                        self.seen_menus.add(menu_key)
                        menus.append(
                            MenuCreate(id=menu_id, name=menu_name, price=price)
                        )
                        self.stats["menus"] += 1

                except Exception as e:
                    logger.error(f"Error parsing menu for {restaurant_name}: {e}")

            # Save to database
            restaurant = RestaurantCreate(
                id=restaurant_id,
                name=restaurant_name,
                city=city,
                area=address,
                category=category,
                rating=rating,
                total_ratings=total_ratings,
                image=image,
                latitude=latitude,
                longitude=longitude,
                menus=menus,
            )

            self.db_service.create_restaurant(restaurant)
            self.stats["restaurants"] += 1

        except Exception as e:
            logger.error(f"Error processing restaurant: {e}")
            self.stats["errors"] += 1

    async def _scrape_city(self, session: aiohttp.ClientSession, city: str, city_path: str, max_restaurants: Optional[int] = None):
        """Scrape all restaurants and menus for a city."""
        logger.info(f"Starting scrape for {city} (path: {city_path})")

        # Get city location
        location = await self._get_city_location(session, city_path)
        if not location:
            logger.error(f"Could not get location for {city}")
            return

        latitude, longitude = location
        logger.info(f"{city} location: {latitude}, {longitude}")

        # Paginate through restaurants
        page_token = 1
        total_outlets = 0

        while True:
            data = await self._fetch_restaurants_page(
                session, latitude, longitude, page_token
            )

            if not data or "outlets" not in data:
                break

            outlets = data["outlets"]
            if not outlets:
                break

            if max_restaurants is not None:
                # Limit the number of outlets processed to prevent excessive fetching/scraping
                remaining = max_restaurants - (self.stats["restaurants"] + self.stats["skipped"])
                if remaining <= 0:
                    break
                outlets = outlets[:remaining]

            total_outlets += len(outlets)
            logger.info(
                f"{city}: Page {page_token}, {len(outlets)} outlets, Total: {total_outlets}"
            )

            # Process restaurants concurrently
            tasks = [
                self._process_restaurant(session, outlet, city) for outlet in outlets
            ]
            await asyncio.gather(*tasks)

            # Check if limit reached
            if max_restaurants is not None:
                current_total = self.stats["restaurants"] + self.stats["skipped"]
                if current_total >= max_restaurants:
                    logger.info(f"Reached limit of {max_restaurants} restaurants (added + skipped). Stopping scrape.")
                    break

            # Check for next page
            next_token = data.get("nextPageToken", "")
            if not next_token:
                break

            page_token = next_token

        logger.info(f"Completed {city}: {total_outlets} outlets processed")

    async def scrape(self, cities: Optional[List[str]] = None, max_restaurants: Optional[int] = None):
        """Main scraping method."""
        target_cities = cities or self.TARGET_CITIES
        logger.info("Starting GoFood scraper")
        logger.info(f"Target cities: {', '.join(target_cities)}")

        # Create aiohttp session
        connector = aiohttp.TCPConnector(limit=self.max_workers)
        timeout = aiohttp.ClientTimeout(total=60)

        async with aiohttp.ClientSession(
            connector=connector, timeout=timeout
        ) as session:
            # Initialize session cookies by loading GoFood homepage
            try:
                headers = {"User-Agent": self.ua.random}
                async with session.get(self.BASE_URL, headers=headers, timeout=15) as resp:
                    await resp.text()
                logger.info("Session cookies initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize session cookies: {e}")
            # Scrape each city
            for city in target_cities:
                city_path = await self._get_city_path(session, city)
                if not city_path:
                    logger.warning(f"Could not find GoFood path for city name: {city}. Skipping.")
                    continue
                
                if max_restaurants is not None:
                    remaining = max_restaurants - (self.stats["restaurants"] + self.stats["skipped"])
                    if remaining <= 0:
                        break
                    await self._scrape_city(session, city, city_path, max_restaurants=remaining)
                else:
                    await self._scrape_city(session, city, city_path)

        # Final statistics
        logger.info("=" * 60)
        logger.info("SCRAPING COMPLETED")
        logger.info(f"Restaurants: {self.stats['restaurants']}")
        logger.info(f"Menu items: {self.stats['menus']}")
        logger.info(f"Duplicates: {self.stats['duplicates']}")
        logger.info(f"Skipped (already in DB): {self.stats['skipped']}")
        logger.info(f"Errors: {self.stats['errors']}")
        logger.info("=" * 60)

        return self.stats
