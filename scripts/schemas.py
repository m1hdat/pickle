"""Validated application dataset contracts. Unknown collected facts are nullable."""
from datetime import date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, field_validator

Category = Literal['paddle', 'ball', 'shoe', 'sportswear', 'bag', 'backpack', 'accessory', 'training_equipment']
Availability = Literal['in_stock', 'out_of_stock', 'preorder', 'backorder', 'discontinued']


class Product(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    product_id: str = Field(pattern=r'^P[a-f0-9]{20}$')
    source_product_id: str | None
    source_sku: str | None
    name: str = Field(min_length=3)
    brand: str | None
    category: Category
    subcategory: str | None
    original_price: int | None = Field(ge=0)
    sale_price: int | None = Field(ge=0)
    currency: Literal['VND'] | None
    source_url: HttpUrl
    availability_status: Availability | None
    image_urls: list[HttpUrl]
    collected_at: AwareDatetime
    specifications: dict
    source_specifications: dict
    provenance: dict
    quality_flags: list[str]

    @field_validator('name')
    @classmethod
    def meaningful_name(cls, value):
        if not value.strip() or not any(c.isalpha() for c in value):
            raise ValueError('Product name must contain letters')
        return value


class Variant(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    sku: str = Field(pattern=r'^SKU[a-f0-9]{20}$')
    product_id: str = Field(pattern=r'^P[a-f0-9]{20}$')
    source_variant_id: str | None
    variant_name: str | None
    color: str | None
    size: str | None
    thickness_mm: float | None = Field(gt=0)
    price: int | None = Field(ge=0)
    source_availability: Availability | None
    source_options: dict


class Inventory(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    sku: str = Field(pattern=r'^SKU[a-f0-9]{20}$')
    quantity: int = Field(ge=0)
    updated_at: AwareDatetime


class Customer(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    customer_id: str = Field(pattern=r'^C\d{3,}$')
    full_name: str = Field(min_length=3)
    phone: str = Field(pattern=r'^000\d{7}$')
    created_at: AwareDatetime

    @field_validator('full_name')
    @classmethod
    def meaningful_full_name(cls, value):
        if len(value.split()) < 2 or not all(part.isalpha() for part in value.split()):
            raise ValueError('Fictional Vietnamese name must contain at least two alphabetic parts')
        return value


class OrderItem(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    sku: str = Field(pattern=r'^SKU[a-f0-9]{20}$')
    quantity: int = Field(gt=0)
    unit_price: int = Field(ge=0)
    price_source: Literal['variant.price', 'product.sale_price']
    price_collected_at: AwareDatetime


class Order(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    order_id: str = Field(pattern=r'^PH[1-9]\d{3,}$')
    customer_id: str = Field(pattern=r'^C\d{3,}$')
    status: Literal['pending', 'confirmed', 'shipping', 'delivered', 'cancelled']
    order_date: date
    expected_delivery: date | None
    delivered_at: date | None
    items: list[OrderItem] = Field(min_length=1, max_length=4)
    total_amount: int = Field(ge=0)


def validate_model(model, row):
    # JSON mode supports ISO timestamps and URLs while keeping strict numeric types.
    import json
    return model.model_validate_json(json.dumps(row, ensure_ascii=False))
