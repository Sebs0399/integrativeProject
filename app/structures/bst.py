import json
from typing import Optional

from app.models import ProductPublic


class BSTNode:
    """Node in the Binary Search Tree storing a single product."""

    def __init__(self, product: ProductPublic) -> None:
        self.product = product
        self.left: Optional["BSTNode"] = None
        self.right: Optional["BSTNode"] = None


class ProductBST:
    """Binary Search Tree ordered by product ID for efficient lookups."""

    def __init__(self) -> None:
        self.root: Optional[BSTNode] = None

    def insert(self, product: ProductPublic) -> None:
        """Insert a product or update it if its ID already exists in the tree."""
        if self.root is None:
            self.root = BSTNode(product)
            return

        current = self.root
        while current is not None:
            if product.id == current.product.id:
                current.product = product
                return
            if product.id < current.product.id:
                if current.left is None:
                    current.left = BSTNode(product)
                    return
                current = current.left
            else:
                if current.right is None:
                    current.right = BSTNode(product)
                    return
                current = current.right

    def search(self, product_id: int) -> Optional[ProductPublic]:
        """Search for a product by ID using binary search."""
        current = self.root
        while current is not None:
            if product_id == current.product.id:
                return current.product
            if product_id < current.product.id:
                current = current.left
            else:
                current = current.right
        return None

    def in_order(self) -> list[ProductPublic]:
        """Return all products sorted in ascending order by ID."""
        result: list[ProductPublic] = []

        def _traverse(node: Optional[BSTNode]) -> None:
            if node is None:
                return
            _traverse(node.left)
            result.append(node.product)
            _traverse(node.right)

        _traverse(self.root)
        return result

    def clear(self) -> None:
        """Remove all nodes from the tree."""
        self.root = None

    def to_json(self) -> str:
        """Serialize all products in the BST to a JSON string."""
        payload = [product.model_dump() for product in self.in_order()]
        return json.dumps(payload, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw_json: str) -> "ProductBST":
        """Deserialize a JSON string into a populated ProductBST."""
        tree = cls()
        data = json.loads(raw_json)
        for item in data:
            tree.insert(ProductPublic.model_validate(item))
        return tree

