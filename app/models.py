from enum import Enum
from typing import Optional
from sqlmodel import Field, SQLModel


class OrderStatus(str, Enum):
    """Allowed lifecycle states for an order."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class ProductBase(SQLModel):
    """Shared validation fields for products."""

    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    price: float = Field(gt=0)
    stock: int = Field(default=0, ge=0)


class ProductDB(ProductBase, table=True):
    """SQLite table representation for products."""

    __tablename__ = "products"

    id: Optional[int] = Field(default=None, primary_key=True)


class ProductCreate(ProductBase):
    """Request payload for creating a product."""

    pass


class ProductPublic(ProductBase):
    """Response payload and in-memory BST representation for a product."""

    id: int


class OrderItem(SQLModel):
    """Requested product quantity inside an order."""

    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class OrderItemDetail(OrderItem):
    """Resolved product snapshot stored inside an order."""

    product_name: str
    unit_price: float
    subtotal: float


class OrderCreate(SQLModel):
    """Request payload for creating a new order."""

    customer_name: str = Field(min_length=1, max_length=120)
    items: list[OrderItem] = Field(min_length=1)
    status: OrderStatus = Field(default=OrderStatus.PENDING)


class OrderUpdate(SQLModel):
    """Request payload for updating an existing order."""

    customer_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    items: Optional[list[OrderItem]] = Field(default=None, min_length=1)
    status: Optional[OrderStatus] = None


class OrderPublic(SQLModel):
    """Response payload and in-memory linked list representation for an order."""

    id: int
    customer_name: str
    status: OrderStatus
    items: list[OrderItemDetail]
    total: float
    created_at: str
    updated_at: str


class OrderDB(SQLModel, table=True):
    """SQLite table representation for orders with JSON-serialized items."""

    __tablename__ = "orders"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_name: str = Field(min_length=1, max_length=120)
    status: str = Field(default=OrderStatus.PENDING.value)
    items_json: str
    total: float = Field(ge=0)
    created_at: str
    updated_at: str

