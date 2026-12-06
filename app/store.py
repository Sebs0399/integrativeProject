from datetime import datetime, timezone
import json
from threading import RLock

from sqlmodel import Session, select

from app.models import (
    OrderDB,
    OrderItem,
    OrderItemDetail,
    OrderPublic,
    OrderStatus,
    ProductDB,
    ProductPublic,
)
from app.structures import OrderLinkedList, ProductBST


class InventoryStore:
    """Thread-safe container holding the in-memory BST and Linked List."""

    def __init__(self) -> None:
        self.lock = RLock()
        self.products = ProductBST()
        self.orders = OrderLinkedList()

    def load_from_db(self, session: Session) -> None:
        """Rebuild the BST and Linked List from SQLite records."""
        with self.lock:
            self.products.clear()
            self.orders.clear()

            db_products = session.exec(select(ProductDB)).all()
            for db_product in db_products:
                self.products.insert(ProductPublic.model_validate(db_product))

            db_orders = session.exec(select(OrderDB).order_by(OrderDB.id)).all()
            for db_order in db_orders:
                self.orders.append(order_db_to_public(db_order))


store = InventoryStore()


def utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def serialize_order_items(items: list[OrderItemDetail]) -> str:
    """Serialize order item details into a JSON string."""
    return json.dumps([item.model_dump() for item in items], ensure_ascii=False)


def deserialize_order_items(items_json: str) -> list[OrderItemDetail]:
    """Deserialize a JSON string into OrderItemDetail models."""
    raw_items = json.loads(items_json)
    return [OrderItemDetail.model_validate(item) for item in raw_items]


def order_db_to_public(db_order: OrderDB) -> OrderPublic:
    """Convert an OrderDB row into an OrderPublic model using JSON deserialization."""
    assert db_order.id is not None
    return OrderPublic(
        id=db_order.id,
        customer_name=db_order.customer_name,
        status=OrderStatus(db_order.status),
        items=deserialize_order_items(db_order.items_json),
        total=db_order.total,
        created_at=db_order.created_at,
        updated_at=db_order.updated_at,
    )


def merge_order_items(items: list[OrderItem]) -> dict[int, int]:
    """Consolidate duplicate product IDs by summing their requested quantities."""
    merged: dict[int, int] = {}
    for item in items:
        merged[item.product_id] = merged.get(item.product_id, 0) + item.quantity
    return merged

