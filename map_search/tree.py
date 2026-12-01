"""Двумерное k-d дерево с евклидовым расстоянием."""

from typing import Iterable, List, NamedTuple, Optional, Tuple


Point = Tuple[float, float]


class Entry(NamedTuple):
    """Точка и уникальный идентификатор объекта."""

    point: Point
    key: str


class Node:  # pylint: disable=too-few-public-methods
    """Узел дерева и две его ветви."""

    def __init__(self, entry: Entry) -> None:
        """Создать лист с одной точкой."""
        self.entry = entry
        self.left = None  # type: Optional[Node]
        self.right = None  # type: Optional[Node]


def _build(entries: List[Entry], depth: int) -> Optional[Node]:
    """Построить сбалансированное дерево делением по медиане."""
    if not entries:
        return None
    axis = depth % 2
    entries.sort(key=lambda entry: entry.point[axis])
    middle = len(entries) // 2
    node = Node(entries[middle])
    node.left = _build(entries[:middle], depth + 1)
    node.right = _build(entries[middle + 1:], depth + 1)
    return node


def _insert(node: Optional[Node], entry: Entry, depth: int) -> Node:
    """Выбрать ветвь по текущей оси, как в двоичном дереве поиска."""
    if node is None:
        return Node(entry)
    axis = depth % 2
    if entry.point[axis] < node.entry.point[axis]:
        node.left = _insert(node.left, entry, depth + 1)
    else:
        node.right = _insert(node.right, entry, depth + 1)
    return node


class KDTree:
    """Индекс объектов на плоскости."""

    def __init__(self, entries: Iterable[Entry] = ()) -> None:
        """Построить дерево из исходного набора объектов."""
        self._entries = {entry.key: entry for entry in entries}
        self._root = _build(list(self._entries.values()), 0)

    @property
    def size(self) -> int:
        """Возврат количества объектов."""
        return len(self._entries)

    def insert(self, entry: Entry) -> None:
        """Спускаться по осям и вставить новый лист."""
        if entry.key in self._entries:
            raise ValueError("Такой идентификатор уже есть")
        self._entries[entry.key] = entry
        self._root = _insert(self._root, entry, 0)

    def remove(self, key: str) -> bool:
        """Удаление объектов по идентификатору и восстановлеине баланса."""
        if key not in self._entries:
            return False
        del self._entries[key]
        self._root = _build(list(self._entries.values()), 0)
        return True

    def range_search(self, lower: Point, upper: Point) -> List[Entry]:
        """Наъождение точки внутри прямоугольника, включая границы."""
        result = []

        def visit(node: Optional[Node], depth: int) -> None:
            """Проверка узел и ветви, пересекающие прямоугольник."""
            if node is None:
                return
            point_x, point_y = node.entry.point
            if lower[0] <= point_x <= upper[0] and lower[1] <= point_y <= upper[1]:
                result.append(node.entry)
            axis = depth % 2
            split = node.entry.point[axis]
            if lower[axis] <= split:
                visit(node.left, depth + 1)
            if split <= upper[axis]:
                visit(node.right, depth + 1)

        visit(self._root, 0)
        return result

    def nearest(self, target: Point) -> Optional[Tuple[Entry, float]]:
        """Нахождение ближайшей точки и возращение расстояния до неё."""
        best = None  # type: Optional[Entry]
        best_squared = float("inf")

        def visit(node: Optional[Node], depth: int) -> None:
            """Проверка ближней ветви, затем оценка дальней."""
            nonlocal best, best_squared
            if node is None:
                return
            point_x, point_y = node.entry.point
            squared = (target[0] - point_x) ** 2 + (target[1] - point_y) ** 2
            if squared < best_squared:
                best, best_squared = node.entry, squared
            axis = depth % 2
            delta = target[axis] - node.entry.point[axis]
            near, far = node.left, node.right
            if delta > 0:
                near, far = far, near
            visit(near, depth + 1)
            if delta ** 2 < best_squared:
                visit(far, depth + 1)

        visit(self._root, 0)
        if best is None:
            return None
        return best, best_squared ** 0.5
