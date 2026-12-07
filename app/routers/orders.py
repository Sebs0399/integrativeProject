from typing import Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlmodel import Session

from app.database import get_session
from app.models import (
    OrderCreate,
    OrderDB,
    OrderItemDetail,
    OrderPublic,
    OrderStatus,
    OrderUpdate,
    ProductDB,
    ProductPublic,
)
from app.store import (
    merge_order_items,
    order_db_to_public,
    serialize_order_items,
    store,
    utc_now_iso,
)

router = APIRouter(prefix="/orders", tags=["Orders"])


def _apply_stock_updates(
    session: Session,
    stock_by_product: dict[int, int],
) -> None:
    """Persist new stock levels to both SQLite and the in-memory BST."""
    for product_id, new_stock in stock_by_product.items():
        bst_product = store.products.search(product_id)
        if bst_product is None:
            continue

        db_product = session.get(ProductDB, product_id)
        if db_product is not None:
            db_product.stock = new_stock
            session.add(db_product)

        updated_bst_product = bst_product.model_copy(update={"stock": new_stock})
        store.products.insert(updated_bst_product)


def _build_item_details(merged_items: dict[int, int]) -> tuple[list[OrderItemDetail], float]:
    """Resolve product snapshots from the BST and compute line subtotals and total."""
    details: list[OrderItemDetail] = []
    total = 0.0

    for product_id, quantity in merged_items.items():
        product = store.products.search(product_id)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with id {product_id} not found",
            )
        subtotal = round(product.price * quantity, 2)
        total += subtotal
        details.append(
            OrderItemDetail(
                product_id=product.id,
                quantity=quantity,
                product_name=product.name,
                unit_price=product.price,
                subtotal=subtotal,
            )
        )

    return details, round(total, 2)


@router.post(
    "",
    response_model=OrderPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new order",
)
def create_order(
    payload: OrderCreate,
    session: Session = Depends(get_session),
) -> OrderPublic:
    """Create a new order, validate/update BST stock, serialize items, and append to the linked list."""
    with store.lock:
        merged_items = merge_order_items(payload.items)
        item_details, total = _build_item_details(merged_items)

        stock_updates: dict[int, int] = {}
        if payload.status != OrderStatus.CANCELLED:
            for product_id, quantity in merged_items.items():
                product: Optional[ProductPublic] = store.products.search(product_id)
                assert product is not None
                if product.stock < quantity:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Insufficient stock for product {product.id} "
                            f"('{product.name}'): available {product.stock}, requested {quantity}"
                        ),
                    )
                stock_updates[product_id] = product.stock - quantity

        now = utc_now_iso()
        db_order = OrderDB(
            customer_name=payload.customer_name,
            status=payload.status.value,
            items_json=serialize_order_items(item_details),
            total=total,
            created_at=now,
            updated_at=now,
        )
        session.add(db_order)
        if stock_updates:
            _apply_stock_updates(session, stock_updates)
        session.commit()
        session.refresh(db_order)

        public_order = order_db_to_public(db_order)
        store.orders.append(public_order)
        return public_order


@router.get(
    "",
    response_model=list[OrderPublic],
    summary="List all orders",
    responses={status.HTTP_204_NO_CONTENT: {"description": "No orders available"}},
)
def list_orders() -> Union[list[OrderPublic], Response]:
    """List all orders by traversing the linked list."""
    with store.lock:
        orders = store.orders.to_list()
        if not orders:
            return Response(status_code=status.HTTP_204_NO_CONTENT)
        return orders


@router.get(
    "/{order_id}",
    response_model=OrderPublic,
    summary="Get order by ID",
)
def get_order_by_id(order_id: int) -> OrderPublic:
    """Retrieve an order by ID from the linked list."""
    with store.lock:
        order = store.orders.find_by_id(order_id)
        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Order with id {order_id} not found",
            )
        return order


@router.put(
    "/{order_id}",
    response_model=OrderPublic,
    summary="Update an existing order",
)
def update_order(
    order_id: int,
    payload: OrderUpdate,
    session: Session = Depends(get_session),
) -> OrderPublic:
    """Update an existing order in SQLite and in the linked list."""
    with store.lock:
        existing_order = store.orders.find_by_id(order_id)
        db_order = session.get(OrderDB, order_id)
        if existing_order is None or db_order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Order with id {order_id} not found",
            )

        new_status = payload.status if payload.status is not None else existing_order.status
        was_active = existing_order.status != OrderStatus.CANCELLED
        will_be_active = new_status != OrderStatus.CANCELLED

        # Compute simulated stock levels atomically before mutating BST or DB.
        simulated_stock: dict[int, int] = {}
        if was_active:
            for item in existing_order.items:
                product = store.products.search(item.product_id)
                if product is not None:
                    simulated_stock[item.product_id] = (
                        simulated_stock.get(item.product_id, product.stock) + item.quantity
                    )

        if payload.items is not None:
            target_items = merge_order_items(payload.items)
            resolved_items, new_total = _build_item_details(target_items)
        else:
            target_items = {item.product_id: item.quantity for item in existing_order.items}
            resolved_items = existing_order.items
            new_total = existing_order.total

        if will_be_active:
            for product_id, quantity in target_items.items():
                if product_id not in simulated_stock:
                    product = store.products.search(product_id)
                    if product is None:
                        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND,
                            detail=f"Product with id {product_id} not found",
                        )
                    simulated_stock[product_id] = product.stock

                if simulated_stock[product_id] < quantity:
                    product = store.products.search(product_id)
                    product_name = product.name if product is not None else str(product_id)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Insufficient stock for product {product_id} "
                            f"('{product_name}'): available {simulated_stock[product_id]}, "
                            f"requested {quantity}"
                        ),
                    )
                simulated_stock[product_id] -= quantity

        db_order.customer_name = (
            payload.customer_name
            if payload.customer_name is not None
            else existing_order.customer_name
        )
        db_order.status = new_status.value
        db_order.items_json = serialize_order_items(resolved_items)
        db_order.total = new_total
        db_order.updated_at = utc_now_iso()

        session.add(db_order)
        if simulated_stock:
            _apply_stock_updates(session, simulated_stock)
        session.commit()
        session.refresh(db_order)

        updated_order = order_db_to_public(db_order)
        store.orders.update(order_id, updated_order)
        return updated_order


@router.delete(
    "/{order_id}",
    summary="Delete an order",
)
def delete_order(
    order_id: int,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    """Delete an order from SQLite and unlink it from the linked list."""
    with store.lock:
        existing_order = store.orders.find_by_id(order_id)
        db_order = session.get(OrderDB, order_id)
        if existing_order is None or db_order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Order with id {order_id} not found",
            )

        if existing_order.status != OrderStatus.CANCELLED:
            restored_stock: dict[int, int] = {}
            for item in existing_order.items:
                product = store.products.search(item.product_id)
                if product is not None:
                    restored_stock[item.product_id] = (
                        restored_stock.get(item.product_id, product.stock) + item.quantity
                    )
            if restored_stock:
                _apply_stock_updates(session, restored_stock)

        session.delete(db_order)
        session.commit()
        store.orders.delete(order_id)

        return {"message": f"Order {order_id} deleted successfully", "id": order_id}
