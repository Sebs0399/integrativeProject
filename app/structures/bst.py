import json
from typing import Optional

from app.models import ProductPublic


class BSTNode:
    """Node in the AVL Binary Search Tree storing a single product."""

    def __init__(self, product: ProductPublic) -> None:
        self.product = product
        self.left: Optional["BSTNode"] = None
        self.right: Optional["BSTNode"] = None
        self.height: int = 1


class ProductBST:
    """Self-balancing AVL Binary Search Tree ordered by product ID."""

    def __init__(self) -> None:
        self.root: Optional[BSTNode] = None

    @staticmethod
    def _height(node: Optional[BSTNode]) -> int:
        return node.height if node is not None else 0

    @classmethod
    def _balance_factor(cls, node: Optional[BSTNode]) -> int:
        if node is None:
            return 0
        return cls._height(node.left) - cls._height(node.right)

    @classmethod
    def _update_height(cls, node: BSTNode) -> None:
        node.height = 1 + max(cls._height(node.left), cls._height(node.right))

    @classmethod
    def _rotate_right(cls, y: BSTNode) -> BSTNode:
        x = y.left
        assert x is not None
        t2 = x.right

        x.right = y
        y.left = t2

        cls._update_height(y)
        cls._update_height(x)
        return x

    @classmethod
    def _rotate_left(cls, x: BSTNode) -> BSTNode:
        y = x.right
        assert y is not None
        t2 = y.left

        y.left = x
        x.right = t2

        cls._update_height(x)
        cls._update_height(y)
        return y

    @classmethod
    def _rebalance(cls, node: BSTNode) -> BSTNode:
        cls._update_height(node)
        balance = cls._balance_factor(node)

        # Left-heavy cases (LL and LR)
        if balance > 1:
            if cls._balance_factor(node.left) < 0:
                assert node.left is not None
                node.left = cls._rotate_left(node.left)
            return cls._rotate_right(node)

        # Right-heavy cases (RR and RL)
        if balance < -1:
            if cls._balance_factor(node.right) > 0:
                assert node.right is not None
                node.right = cls._rotate_right(node.right)
            return cls._rotate_left(node)

        return node

    def height(self) -> int:
        """Return the current height of the AVL tree."""
        return self._height(self.root)

    def insert(self, product: ProductPublic) -> None:
        """Insert a product or update it in place, keeping the tree AVL-balanced."""

        def _insert(node: Optional[BSTNode], item: ProductPublic) -> BSTNode:
            if node is None:
                return BSTNode(item)

            if item.id == node.product.id:
                node.product = item
                return node
            if item.id < node.product.id:
                node.left = _insert(node.left, item)
            else:
                node.right = _insert(node.right, item)

            return self._rebalance(node)

        self.root = _insert(self.root, product)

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
        """Deserialize a JSON string into a populated AVL ProductBST."""
        tree = cls()
        data = json.loads(raw_json)
        for item in data:
            tree.insert(ProductPublic.model_validate(item))
        return tree
