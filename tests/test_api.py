from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
import jwt
from sqlmodel import Session, SQLModel, create_engine

from app.config import settings
from app.database import get_session
from app.main import app
from app.models import OrderItemDetail, OrderPublic, OrderStatus, ProductPublic
from app.store import store
from app.structures import OrderLinkedList, ProductBST


class DataStructuresTestCase(unittest.TestCase):
    """Verify BST, Linked List, and JSON serialization/deserialization behavior."""

    def test_product_bst_insert_search_and_json_roundtrip(self) -> None:
        bst = ProductBST()
        p2 = ProductPublic(id=2, name="Mouse", description="Wireless", price=25.0, stock=10)
        p1 = ProductPublic(id=1, name="Keyboard", description="Mechanical", price=80.0, stock=5)
        p3 = ProductPublic(id=3, name="Monitor", description="27 inch", price=250.0, stock=3)

        bst.insert(p2)
        bst.insert(p1)
        bst.insert(p3)

        self.assertEqual([p.id for p in bst.in_order()], [1, 2, 3])
        found = bst.search(1)
        self.assertIsNotNone(found)
        self.assertEqual(found.name, "Keyboard")
        self.assertIsNone(bst.search(99))

        raw_json = bst.to_json()
        restored = ProductBST.from_json(raw_json)
        self.assertEqual([p.id for p in restored.in_order()], [1, 2, 3])
        self.assertEqual(restored.search(3).price, 250.0)

    def _assert_avl_invariant(self, tree: ProductBST) -> None:
        def _check(node) -> int:
            if node is None:
                return 0
            left_h = _check(node.left)
            right_h = _check(node.right)
            self.assertLessEqual(abs(left_h - right_h), 1)
            expected_h = 1 + max(left_h, right_h)
            self.assertEqual(node.height, expected_h)
            return expected_h

        _check(tree.root)

    def test_product_bst_avl_balancing_on_sequential_and_double_rotations(self) -> None:
        # Sequential inserts (1..15) would have height 15 in a plain BST; AVL keeps height == 4.
        seq_tree = ProductBST()
        for idx in range(1, 16):
            seq_tree.insert(
                ProductPublic(id=idx, name=f"P{idx}", description="", price=10.0 * idx, stock=idx)
            )
            self._assert_avl_invariant(seq_tree)

        self.assertEqual(seq_tree.height(), 4)
        self.assertEqual([p.id for p in seq_tree.in_order()], list(range(1, 16)))

        # Update existing node stock without altering structure/balance
        seq_tree.insert(ProductPublic(id=8, name="P8", description="", price=80.0, stock=99))
        self._assert_avl_invariant(seq_tree)
        self.assertEqual(seq_tree.search(8).stock, 99)

        # Left-Right (LR) rotation case: 30 -> 10 -> 20
        lr_tree = ProductBST()
        for idx in (30, 10, 20):
            lr_tree.insert(ProductPublic(id=idx, name=f"P{idx}", description="", price=10.0, stock=1))
        self.assertEqual(lr_tree.root.product.id, 20)
        self._assert_avl_invariant(lr_tree)

        # Right-Left (RL) rotation case: 10 -> 30 -> 20
        rl_tree = ProductBST()
        for idx in (10, 30, 20):
            rl_tree.insert(ProductPublic(id=idx, name=f"P{idx}", description="", price=10.0, stock=1))
        self.assertEqual(rl_tree.root.product.id, 20)
        self._assert_avl_invariant(rl_tree)

    def test_order_linked_list_crud_and_json_roundtrip(self) -> None:
        linked_list = OrderLinkedList()
        o1 = OrderPublic(
            id=1,
            customer_name="Ana",
            status=OrderStatus.PENDING,
            items=[
                OrderItemDetail(
                    product_id=1,
                    quantity=2,
                    product_name="Keyboard",
                    unit_price=80.0,
                    subtotal=160.0,
                )
            ],
            total=160.0,
            created_at="2026-01-01T00:00:00+00:00",
            updated_at="2026-01-01T00:00:00+00:00",
        )
        o2 = o1.model_copy(update={"id": 2, "customer_name": "Luis"})

        linked_list.append(o1)
        linked_list.append(o2)
        self.assertEqual(len(linked_list), 2)
        self.assertEqual(linked_list.find_by_id(2).customer_name, "Luis")

        updated_o1 = o1.model_copy(update={"status": OrderStatus.CONFIRMED})
        self.assertTrue(linked_list.update(1, updated_o1))
        self.assertEqual(linked_list.find_by_id(1).status, OrderStatus.CONFIRMED)

        raw_json = linked_list.to_json()
        restored = OrderLinkedList.from_json(raw_json)
        self.assertEqual(len(restored), 2)
        self.assertEqual(restored.find_by_id(1).status, OrderStatus.CONFIRMED)

        deleted = linked_list.delete(1)
        self.assertIsNotNone(deleted)
        self.assertEqual(len(linked_list), 1)
        self.assertIsNone(linked_list.find_by_id(1))


class ApiIntegrationTestCase(unittest.TestCase):
    """Verify all REST endpoints and SQLite + BST + Linked List synchronization."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "test.db"
        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )
        SQLModel.metadata.create_all(self.engine)
        with Session(self.engine) as session:
            store.load_from_db(session)

        def override_get_session():
            with Session(self.engine) as session:
                yield session

        app.dependency_overrides[get_session] = override_get_session
        self.client = TestClient(app)
        token_resp = self.client.post(
            "/auth/token",
            json={"username": settings.auth_username, "password": settings.auth_password},
        )
        self.assertEqual(token_resp.status_code, 200)
        self.auth_headers = {"Authorization": f"Bearer {token_resp.json()['access_token']}"}

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.temp_dir.cleanup()

    def test_authentication_and_no_content_responses(self) -> None:
        # Health check remains public
        self.assertEqual(self.client.get("/").status_code, 200)

        # Missing Bearer token -> 401
        r_no_auth = self.client.get("/products")
        self.assertEqual(r_no_auth.status_code, 401)
        self.assertEqual(self.client.get("/orders").status_code, 401)
        self.assertEqual(
            self.client.post("/products", json={"name": "X", "price": 10.0, "stock": 1}).status_code,
            401,
        )

        # Invalid credentials on /auth/token -> 401
        self.assertEqual(
            self.client.post(
                "/auth/token",
                json={"username": "admin", "password": "wrong"},
            ).status_code,
            401,
        )

        # Malformed/invalid signature token -> 401
        self.assertEqual(
            self.client.get(
                "/products",
                headers={"Authorization": "Bearer invalid.jwt.token"},
            ).status_code,
            401,
        )

        # Expired token -> 401
        expired_token = jwt.encode(
            {
                "sub": "admin",
                "role": settings.api_role,
                "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
            },
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        self.assertEqual(
            self.client.get(
                "/products",
                headers={"Authorization": f"Bearer {expired_token}"},
            ).status_code,
            401,
        )

        # Valid signature but wrong role -> 403 Forbidden
        wrong_role_token = jwt.encode(
            {
                "sub": "guest",
                "role": "guest",
                "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
            },
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        self.assertEqual(
            self.client.get(
                "/products",
                headers={"Authorization": f"Bearer {wrong_role_token}"},
            ).status_code,
            403,
        )

        # Empty collections with valid token -> 204 No Content
        r_empty_products = self.client.get("/products", headers=self.auth_headers)
        self.assertEqual(r_empty_products.status_code, 204)
        self.assertEqual(r_empty_products.content, b"")

        r_empty_orders = self.client.get("/orders", headers=self.auth_headers)
        self.assertEqual(r_empty_orders.status_code, 204)
        self.assertEqual(r_empty_orders.content, b"")

    def test_full_product_and_order_lifecycle(self) -> None:
        # 1. Create products
        r1 = self.client.post(
            "/products",
            headers=self.auth_headers,
            json={"name": "Laptop", "description": "14 inch", "price": 1000.0, "stock": 5},
        )
        self.assertEqual(r1.status_code, 201)
        prod1 = r1.json()

        r2 = self.client.post(
            "/products",
            headers=self.auth_headers,
            json={"name": "Mouse", "description": "USB-C", "price": 25.0, "stock": 10},
        )
        self.assertEqual(r2.status_code, 201)
        prod2 = r2.json()

        # 2. Get product by ID (via BST)
        r_get_prod = self.client.get(f"/products/{prod1['id']}", headers=self.auth_headers)
        self.assertEqual(r_get_prod.status_code, 200)
        self.assertEqual(r_get_prod.json()["name"], "Laptop")

        # 3. Create order (via BST validation + Linked List + JSON items)
        r_order = self.client.post(
            "/orders",
            headers=self.auth_headers,
            json={
                "customer_name": "Sebastian",
                "items": [
                    {"product_id": prod1["id"], "quantity": 2},
                    {"product_id": prod2["id"], "quantity": 2},
                ],
            },
        )
        self.assertEqual(r_order.status_code, 201)
        order = r_order.json()
        self.assertEqual(order["total"], 2050.0)
        self.assertEqual(
            self.client.get(f"/products/{prod1['id']}", headers=self.auth_headers).json()["stock"],
            3,
        )

        # 4. Get order by ID and list all orders
        self.assertEqual(
            self.client.get(f"/orders/{order['id']}", headers=self.auth_headers).status_code,
            200,
        )
        orders_list = self.client.get("/orders", headers=self.auth_headers).json()
        self.assertEqual(len(orders_list), 1)

        # 5. Update order items and status
        r_update = self.client.put(
            f"/orders/{order['id']}",
            headers=self.auth_headers,
            json={
                "status": "confirmed",
                "items": [{"product_id": prod1["id"], "quantity": 1}],
            },
        )
        self.assertEqual(r_update.status_code, 200)
        self.assertEqual(r_update.json()["total"], 1000.0)
        self.assertEqual(r_update.json()["status"], "confirmed")
        self.assertEqual(
            self.client.get(f"/products/{prod1['id']}", headers=self.auth_headers).json()["stock"],
            4,
        )
        self.assertEqual(
            self.client.get(f"/products/{prod2['id']}", headers=self.auth_headers).json()["stock"],
            10,
        )

        # 6. Reload in-memory structures from SQLite to verify persistence + JSON deserialization
        with Session(self.engine) as session:
            store.load_from_db(session)
        self.assertEqual(len(store.orders), 1)
        self.assertEqual(store.orders.find_by_id(order["id"]).total, 1000.0)

        # 7. Delete order and confirm stock restoration + 204 when empty
        r_delete = self.client.delete(f"/orders/{order['id']}", headers=self.auth_headers)
        self.assertEqual(r_delete.status_code, 200)
        self.assertEqual(self.client.get("/orders", headers=self.auth_headers).status_code, 204)
        self.assertEqual(
            self.client.get(f"/products/{prod1['id']}", headers=self.auth_headers).json()["stock"],
            5,
        )

    def test_order_validation_and_cancellation_stock_restoration(self) -> None:
        r_prod = self.client.post(
            "/products",
            headers=self.auth_headers,
            json={"name": "Monitor", "description": "4K", "price": 300.0, "stock": 4},
        )
        self.assertEqual(r_prod.status_code, 201)
        prod_id = r_prod.json()["id"]

        # Unknown product -> 404
        r_missing_prod = self.client.post(
            "/orders",
            headers=self.auth_headers,
            json={"customer_name": "Ana", "items": [{"product_id": 999, "quantity": 1}]},
        )
        self.assertEqual(r_missing_prod.status_code, 404)

        # Insufficient stock (duplicate items merged: 3 + 2 = 5 > 4) -> 400
        r_no_stock = self.client.post(
            "/orders",
            headers=self.auth_headers,
            json={
                "customer_name": "Ana",
                "items": [
                    {"product_id": prod_id, "quantity": 3},
                    {"product_id": prod_id, "quantity": 2},
                ],
            },
        )
        self.assertEqual(r_no_stock.status_code, 400)
        self.assertEqual(
            self.client.get(f"/products/{prod_id}", headers=self.auth_headers).json()["stock"],
            4,
        )

        # Valid order with duplicate product entries merged (2 + 1 = 3)
        r_ok = self.client.post(
            "/orders",
            headers=self.auth_headers,
            json={
                "customer_name": "Ana",
                "items": [
                    {"product_id": prod_id, "quantity": 2},
                    {"product_id": prod_id, "quantity": 1},
                ],
            },
        )
        self.assertEqual(r_ok.status_code, 201)
        order_id = r_ok.json()["id"]
        self.assertEqual(len(r_ok.json()["items"]), 1)
        self.assertEqual(r_ok.json()["items"][0]["quantity"], 3)
        self.assertEqual(
            self.client.get(f"/products/{prod_id}", headers=self.auth_headers).json()["stock"],
            1,
        )

        # Cancelling restores stock, and deleting cancelled order doesn't double-restore
        r_cancel = self.client.put(
            f"/orders/{order_id}",
            headers=self.auth_headers,
            json={"status": "cancelled"},
        )
        self.assertEqual(r_cancel.status_code, 200)
        self.assertEqual(
            self.client.get(f"/products/{prod_id}", headers=self.auth_headers).json()["stock"],
            4,
        )

        r_del = self.client.delete(f"/orders/{order_id}", headers=self.auth_headers)
        self.assertEqual(r_del.status_code, 200)
        self.assertEqual(
            self.client.get(f"/products/{prod_id}", headers=self.auth_headers).json()["stock"],
            4,
        )
        self.assertEqual(
            self.client.get(f"/orders/{order_id}", headers=self.auth_headers).status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
