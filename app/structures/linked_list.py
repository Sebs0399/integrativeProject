import json
from typing import Optional

from app.models import OrderPublic


class OrderNode:
    """Node in the singly linked list storing a single order."""

    def __init__(self, order: OrderPublic) -> None:
        self.order = order
        self.next: Optional["OrderNode"] = None


class OrderLinkedList:
    """Singly linked list managing orders in memory."""

    def __init__(self) -> None:
        self.head: Optional[OrderNode] = None
        self.tail: Optional[OrderNode] = None
        self._size: int = 0

    def __len__(self) -> int:
        return self._size

    def append(self, order: OrderPublic) -> None:
        """Append a new order node to the end of the linked list."""
        node = OrderNode(order)
        if self.head is None:
            self.head = node
            self.tail = node
        else:
            assert self.tail is not None
            self.tail.next = node
            self.tail = node
        self._size += 1

    def find_by_id(self, order_id: int) -> Optional[OrderPublic]:
        """Traverse the linked list and return the matching order, if any."""
        current = self.head
        while current is not None:
            if current.order.id == order_id:
                return current.order
            current = current.next
        return None

    def update(self, order_id: int, updated_order: OrderPublic) -> bool:
        """Replace the order stored in the node matching order_id."""
        current = self.head
        while current is not None:
            if current.order.id == order_id:
                current.order = updated_order
                return True
            current = current.next
        return False

    def delete(self, order_id: int) -> Optional[OrderPublic]:
        """Unlink and return the order matching order_id, or None if missing."""
        previous: Optional[OrderNode] = None
        current = self.head

        while current is not None:
            if current.order.id == order_id:
                if previous is None:
                    self.head = current.next
                else:
                    previous.next = current.next

                if current is self.tail:
                    self.tail = previous

                self._size -= 1
                return current.order
            previous = current
            current = current.next

        return None

    def to_list(self) -> list[OrderPublic]:
        """Collect all orders by traversing from head to tail."""
        orders: list[OrderPublic] = []
        current = self.head
        while current is not None:
            orders.append(current.order)
            current = current.next
        return orders

    def clear(self) -> None:
        """Remove all nodes from the linked list."""
        self.head = None
        self.tail = None
        self._size = 0

    def to_json(self) -> str:
        """Serialize all orders in the linked list to a JSON string."""
        payload = [order.model_dump(mode="json") for order in self.to_list()]
        return json.dumps(payload, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw_json: str) -> "OrderLinkedList":
        """Deserialize a JSON string into a populated OrderLinkedList."""
        linked_list = cls()
        data = json.loads(raw_json)
        for item in data:
            linked_list.append(OrderPublic.model_validate(item))
        return linked_list

