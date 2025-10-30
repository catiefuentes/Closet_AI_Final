from sqlalchemy import Table, Column, Integer, Text, DateTime, ForeignKey, MetaData
from sqlalchemy.sql import func

metadata = MetaData()

item = Table(
    "item", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", Text, nullable=False),
    Column("category", Text, nullable=False),
    Column("color", Text),
    Column("season", Text),
    Column("warmth", Integer),
    Column("style", Text),
    Column("fit", Text),
    Column("tags", Text),
    Column("created_at", DateTime(timezone=True), server_default=func.now())
)

item_image = Table(
    "item_image", metadata,
    Column("id", Integer, primary_key=True),
    Column("item_id", Integer, ForeignKey("item.id", ondelete="CASCADE")),
    Column("file_path", Text, nullable=False)
)

outfit = Table(
    "outfit", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", Text),
    Column("occasion", Text),
    Column("weather_note", Text),
    Column("created_at", DateTime(timezone=True), server_default=func.now())
)

outfit_item = Table(
    "outfit_item", metadata,
    Column("outfit_id", Integer, ForeignKey("outfit.id", ondelete="CASCADE"), primary_key=True),
    Column("item_id", Integer, ForeignKey("item.id", ondelete="CASCADE"), primary_key=True),
    Column("role", Text)
)

wish_item = Table(
    "wish_item", metadata,
    Column("id", Integer, primary_key=True),
    Column("title", Text, nullable=False),
    Column("attrs", Text),
    Column("best_url", Text),
    Column("vendor", Text),
    Column("image_url", Text),
    Column("created_at", DateTime(timezone=True), server_default=func.now())
)

weather_cache = Table(
    "weather_cache", metadata,
    Column("id", Integer, primary_key=True),
    Column("the_date", Text),
    Column("location_key", Text),
    Column("t_min", Integer),
    Column("t_max", Integer),
    Column("precip_prob", Integer)
)
