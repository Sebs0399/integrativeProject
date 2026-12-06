from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import Session

from app.database import create_db_and_tables, engine
from app.routers import orders, products
from app.store import store


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite tables and populate in-memory data structures on startup."""
    create_db_and_tables()
    with Session(engine) as session:
        store.load_from_db(session)
    yield


app = FastAPI(
    title="Integrative Project API",
    description=(
        "This API wants to simulate a ecommerce with products and orders using data structures"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(products.router)
app.include_router(orders.router)


@app.get("/", tags=["Health"])
def health_check() -> dict[str, object]:
    """Return service status and current item counts in the BST and Linked List."""
    with store.lock:
        return {
            "status": "ok",
            "products_in_bst": len(store.products.in_order()),
            "orders_in_linked_list": len(store.orders),
        }

