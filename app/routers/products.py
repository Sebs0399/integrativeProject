from typing import Union

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlmodel import Session

from app.database import get_session
from app.models import ProductCreate, ProductDB, ProductPublic
from app.store import store

router = APIRouter(prefix="/products", tags=["Products"])


@router.post(
    "",
    response_model=ProductPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new product",
)
def create_product(
    payload: ProductCreate,
    session: Session = Depends(get_session),
) -> ProductPublic:
    """Create a product in SQLite and insert it into the product BST."""
    with store.lock:
        db_product = ProductDB.model_validate(payload)
        session.add(db_product)
        session.commit()
        session.refresh(db_product)

        public_product = ProductPublic.model_validate(db_product)
        store.products.insert(public_product)
        return public_product


@router.get(
    "",
    response_model=list[ProductPublic],
    summary="List all products",
    responses={status.HTTP_204_NO_CONTENT: {"description": "No products available"}},
)
def list_products() -> Union[list[ProductPublic], Response]:
    """List all products sorted by ID via BST in-order traversal."""
    with store.lock:
        products = store.products.in_order()
        if not products:
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        return products


@router.get(
    "/{product_id}",
    response_model=ProductPublic,
    summary="Get product by ID",
)
def get_product_by_id(product_id: int) -> ProductPublic:
    """Retrieve a single product by ID from the Binary Search Tree."""
    with store.lock:
        product = store.products.search(product_id)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with id {product_id} not found",
            )
        return product

