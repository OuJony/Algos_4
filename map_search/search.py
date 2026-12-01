"""Поиск ближайшего объекта OpenStreetMap."""

import json
from functools import lru_cache
from math import cos, radians
from typing import Any, Dict, List, Tuple
from urllib.request import Request, urlopen

from map_search.tree import Entry, KDTree, Point


LABELS = ("Кафе", "Супермаркет", "Аптека")


FILTERS = (("amenity", "cafe"), ("shop", "supermarket"), ("amenity", "pharmacy"))
Bounds = Tuple[float, float, float, float]
Element = Dict[str, Any]


@lru_cache(maxsize=1)
def _load_area(bounds: Bounds) -> List[Element]:
    """Получить узлы и контуры OpenStreetMap для видимой области."""
    south, west, north, east = bounds
    bbox = f"{west:.7f},{south:.7f},{east:.7f},{north:.7f}"
    url = f"https://api.openstreetmap.org/api/0.6/map.json?bbox={bbox}"
    request = Request(url, headers={"User-Agent": "Algos4-StudentMap/1.0"})
    with urlopen(request, timeout=20) as response:
        return json.load(response)["elements"]


def _position(element: Element, nodes: Dict[int, Point]) -> Point:
    """Вернуть координаты узла или центр границ контура."""
    if element["type"] == "node":
        return nodes[element["id"]]
    points = [nodes[node_id] for node_id in element.get("nodes", ()) if node_id in nodes]
    if not points:
        return float("nan"), float("nan")
    latitudes, longitudes = zip(*points)
    return (min(latitudes) + max(latitudes)) / 2, (min(longitudes) + max(longitudes)) / 2


def _address(tags: Dict[str, str]) -> str:
    """Собрать адрес из тегов объекта."""
    street = tags.get("addr:street") or tags.get("addr:place")
    address = " ".join(filter(None, (street, tags.get("addr:housenumber"))))
    return tags.get("addr:full") or address or "Адрес не указан в OpenStreetMap"


def _load_places(category: int, bounds: Bounds) -> List[Element]:
    """Отобрать реальные объекты нужного типа и прочитать их адреса."""
    elements = _load_area(bounds)
    nodes = {item["id"]: (item["lat"], item["lon"])
             for item in elements if item["type"] == "node"}
    tag, value = FILTERS[category]
    south, west, north, east = bounds
    places = []
    for item in elements:
        tags = item.get("tags", {})
        if tags.get(tag) != value:
            continue
        lat, lon = _position(item, nodes)
        if not (south <= lat <= north and west <= lon <= east):
            continue
        places.append({
            "key": f"{item['type']}/{item['id']}", "lat": lat, "lon": lon,
            "name": tags.get("name:ru") or tags.get("name") or LABELS[category],
            "address": _address(tags),
        })
    return places


def search(data: Dict[str, Any]) -> Dict[str, Any]:
    """Найти ближайший объект выбранного типа."""
    south, west, north, east = map(float, data["bounds"])
    lat, lon = map(float, data["point"])
    category = data["category"]
    if not (south <= lat <= north and west <= lon <= east):
        raise ValueError("Отметьте исходную точку внутри района.")

    scale_x = 111195 * cos(radians(lat))

    def project(latitude: float, longitude: float) -> Point:
        """Перевести координаты в локальные метры относительно точки поиска."""
        return (longitude - lon) * scale_x, (latitude - lat) * 111195

    places = _load_places(category, (south, west, north, east))
    tree = KDTree(Entry(project(place["lat"], place["lon"]), place["key"]) for place in places)
    nearest = tree.nearest((0.0, 0.0))
    return {
        "places": places,
        "nearest": nearest[0].key if nearest else None,
        "distance": round(nearest[1]) if nearest else None,
    }
