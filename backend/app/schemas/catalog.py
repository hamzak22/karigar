from pydantic import BaseModel


class Category(BaseModel):
    category_id: int
    name_en: str
    name_roman_urdu: str
    icon_key: str


class City(BaseModel):
    city_id: int
    name: str
