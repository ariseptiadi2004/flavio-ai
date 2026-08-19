"""SQLAlchemy models for restaurants and menus."""

from sqlalchemy import Column, String, Float, Integer, ForeignKey, DateTime, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Restaurant(Base):
    """Restaurant model."""

    __tablename__ = "restaurants"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    city = Column(String, nullable=False, index=True)
    area = Column(String, nullable=True)
    category = Column(String, nullable=True)
    rating = Column(Float, nullable=True)
    total_ratings = Column(Integer, nullable=True, default=0)
    image = Column(String, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    menus = relationship(
        "Menu", back_populates="restaurant", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_restaurant_city_name", "city", "name"),
        Index("idx_restaurant_coordinates", "latitude", "longitude"),
    )


class Menu(Base):
    """Menu model."""

    __tablename__ = "menus"

    id = Column(String, primary_key=True, index=True)
    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(String, nullable=False, index=True)
    price = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    restaurant = relationship("Restaurant", back_populates="menus")

    __table_args__ = (Index("idx_menu_restaurant_name", "restaurant_id", "name"),)
