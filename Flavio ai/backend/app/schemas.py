"""Pydantic schemas for request/response validation."""

from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime


class MenuBase(BaseModel):
    """Base menu schema."""

    name: str
    price: Optional[float] = None


class MenuCreate(MenuBase):
    """Menu creation schema."""

    id: str


class MenuResponse(MenuBase):
    """Menu response schema."""

    id: str
    restaurant_id: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RestaurantBase(BaseModel):
    """Base restaurant schema."""

    name: str
    city: str
    area: Optional[str] = None
    category: Optional[str] = None
    rating: Optional[float] = None
    total_ratings: Optional[int] = None
    image: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class RestaurantCreate(RestaurantBase):
    """Restaurant creation schema."""

    id: str
    menus: Optional[List[MenuCreate]] = []


class RestaurantResponse(RestaurantBase):
    """Restaurant response schema."""

    id: str
    menus: List[MenuResponse] = []
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RestaurantSearchResponse(BaseModel):
    """Restaurant search response with minimal info."""

    id: str
    name: str
    city: str
    category: Optional[str] = None
    rating: Optional[float] = None
    image: Optional[str] = None

    class Config:
        from_attributes = True


class PopularMenuResponse(BaseModel):
    """Response for popular menu items on homepage."""

    restaurant_id: str
    restaurant_name: str
    menu_name: str
    category: Optional[str] = None
    price: Optional[float] = None
    rating: Optional[float] = None
    image_url: Optional[str] = None
    city: str

    class Config:
        from_attributes = True


class LocationRequest(BaseModel):
    """Request body with user coordinates."""

    latitude: float
    longitude: float


class LocationResponse(BaseModel):
    """Response with nearest city info."""

    city: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    distance_km: Optional[float] = None


class RecommendationRequest(BaseModel):
    """Request body for recommendations."""

    query: Optional[str] = None  # Natural language query for AI intent extraction
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    city: Optional[str] = None
    category: Optional[str] = None
    sort: Optional[str] = "rating"  # 'rating', 'price_asc', 'popular', 'nearest'
    limit: Optional[int] = 20
    page: Optional[int] = 1


class IntentRequest(BaseModel):
    """Request body for AI intent extraction."""

    query: str


class IntentResponse(BaseModel):
    """Response from Hermes AI intent extraction."""

    intent: str
    restaurant: Optional[str] = None
    menu: Optional[str] = None
    budget: Optional[str] = None          # "cheap" | "medium" | "expensive" | null
    location: Optional[str] = None
    search_tags: List[str] = []
    source: Optional[str] = None


class PaginatedRestaurantResponse(BaseModel):
    """Paginated restaurant list response."""

    items: List[RestaurantSearchResponse]
    total: int
    page: int
    limit: int
    pages: int


class ScrapeRequest(BaseModel):
    """Request to trigger scraping."""

    cities: Optional[List[str]] = None
    keyword: Optional[str] = None


class ScrapeResponse(BaseModel):
    """Response from scraping."""

    status: str
    message: str
    restaurants_added: int
    menus_added: int
    errors: int
