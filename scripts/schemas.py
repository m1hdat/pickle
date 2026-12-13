"""Validated application dataset contracts. Unknown collected facts are nullable."""
from datetime import date
import re
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, PrivateAttr, field_validator, model_validator

Category = Literal['paddle', 'ball', 'shoe', 'sportswear', 'bag', 'backpack', 'accessory', 'training_equipment']
Availability = Literal['in_stock', 'out_of_stock', 'preorder', 'backorder', 'discontinued']


class CustomerRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    intent: Literal['order_tracking', 'inventory_check', 'product_consultation',
                    'return_request', 'warranty_request', 'unknown']
    order_id: str | None = Field(pattern=r'^PH[0-9]{4,}$')
    phone: str | None = Field(pattern=r'^(?:0[0-9]{9}|\+84[0-9]{9})$')
    _original_message: str | None = PrivateAttr(default=None)

    @field_validator('order_id', mode='before')
    @classmethod
    def normalize_order_id(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator('phone', mode='before')
    @classmethod
    def normalize_phone(cls, value):
        return re.sub(r'[ .-]', '', value.strip()) if isinstance(value, str) else value

    @property
    def original_message(self) -> str | None:
        """Local context for later tools; excluded from model JSON/schema."""
        return self._original_message


class LookupOrderArgs(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    order_id: str
    phone: str

    @model_validator(mode='after')
    def validate_identifiers(self):
        request = CustomerRequest(intent='order_tracking', order_id=self.order_id, phone=self.phone)
        self.order_id, self.phone = request.order_id, request.phone
        return self


class CheckInventoryArgs(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    sku: str | None = Field(default=None, pattern=r'^SKU[a-f0-9]{20}$')
    product_name: str | None = Field(default=None, min_length=3, max_length=160)
    color: str | None = Field(default=None, min_length=1, max_length=80)
    size: str | None = Field(default=None, min_length=1, max_length=40)
    thickness_mm: float | None = Field(default=None, gt=0, allow_inf_nan=False)

    @field_validator('sku', mode='before')
    @classmethod
    def normalize_sku(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value[:3].upper() + value[3:].lower()
        return value

    @field_validator('product_name', 'color', 'size', mode='before')
    @classmethod
    def strip_filter(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode='after')
    def require_identifier(self):
        if not self.sku and not self.product_name:
            raise ValueError('Provide sku or product_name')
        if self.product_name and sum(char.isalnum() for char in self.product_name) < 3:
            raise ValueError('Product name must contain at least three letters/digits')
        return self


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
