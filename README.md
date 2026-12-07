# integrativeProject

API RESTful con **FastAPI**, **SQLModel (SQLite)**, estructuras de datos avanzadas (**Árbol Binario de Búsqueda** y **Lista Enlazada**) y serialización/deserialización **JSON**.

## Arquitectura

- `app/database.py`: conexión a SQLite (`db.sqlite3`) y sesiones de SQLModel.
- `app/models.py`: modelos SQLModel/Pydantic para productos (`ProductDB`, `ProductCreate`, `ProductPublic`) y pedidos (`OrderDB`, `OrderCreate`, `OrderUpdate`, `OrderPublic`).
- `app/structures/bst.py`: `ProductBST` (Árbol Binario de Búsqueda auto-balanceado AVL indexado por `id` de producto, con `to_json` / `from_json`).
- `app/structures/linked_list.py`: `OrderLinkedList` (Lista Enlazada para gestionar pedidos, con `to_json` / `from_json`).
- `app/store.py`: sincronización en memoria entre las estructuras y SQLite + utilidades `json.dumps` / `json.loads`.
- `app/config.py` y `app/security.py`: configuración desde `.env`, generación y validación de JWT Bearer Token para rol único.
- `app/routers/auth.py`: `POST /auth/token` para generar el Bearer Token.
- `app/routers/products.py` y `app/routers/orders.py`: endpoints RESTful protegidos con Bearer Token (devuelven `204 No Content` al listar sin datos).
- `tests/test_api.py`: pruebas unitarias y de integración.

## Autenticación (Bearer Token)

1. Copia `.env.example` a `.env` y personaliza `JWT_SECRET_KEY`, `AUTH_USERNAME` y `AUTH_PASSWORD` (por defecto en desarrollo: `admin` / `admin123`, rol `admin`).
2. Obtén tu token en `POST /auth/token`.
3. En Swagger (`/docs`), haz clic en **Authorize** y pega el `access_token` (o envía el header `Authorization: Bearer <token>`).
   - Sin token o token inválido/expirado: `401 Unauthorized`.
   - Token con un rol distinto al configurado: `403 Forbidden`.

## Instalación y ejecución

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
fastapi dev app/main.py
```

Documentación interactiva (Swagger UI): `http://127.0.0.1:8000/docs`

## Endpoints principales

### Productos (Árbol Binario de Búsqueda)
- `POST /products` — Crear un producto.
- `GET /products/{product_id}` — Consultar un producto por ID.
- `GET /products` — Listar productos ordenados por ID (recorrido in-order).

### Pedidos (Lista Enlazada)
- `POST /orders` — Crear nuevo pedido.
- `GET /orders` — Listar todos los pedidos.
- `GET /orders/{order_id}` — Consultar pedido por ID.
- `PUT /orders/{order_id}` — Actualizar pedido existente.
- `DELETE /orders/{order_id}` — Eliminar pedido.

## Pruebas

```powershell
python -m unittest discover -s tests -v
```
