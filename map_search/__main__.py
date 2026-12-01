"""Окно карты на Pygame."""

from concurrent.futures import Future, ThreadPoolExecutor
from io import BytesIO
from math import asinh, atan, degrees, pi, radians, sinh, tan
from typing import Dict, Optional, Tuple, Union
from urllib.request import Request, urlopen

import pygame

from map_search.search import LABELS, search

ZOOM = 15
WORLD = 256 * 2 ** ZOOM
WIDTH, HEIGHT = 768, 512
Pixel = Tuple[float, float]


def to_pixel(latitude: float, longitude: float) -> Pixel:
    """Перевести координаты в пиксели карты OpenStreetMap."""
    return ((longitude + 180) * WORLD / 360,
            (1 - asinh(tan(radians(latitude))) / pi) * WORLD / 2)


def to_coords(x: float, y: float) -> Pixel:
    """Получить широту и долготу по пикселям карты."""
    return degrees(atan(sinh(pi * (1 - 2 * y / WORLD)))), x * 360 / WORLD - 180


def load_tile(x: int, y: int) -> bytes:
    """Загрузить один фрагмент карты."""
    url = f"https://tile.openstreetmap.org/{ZOOM}/{x}/{y}.png"
    request = Request(url, headers={"User-Agent": "Algos4-StudentMap/1.0"})
    with urlopen(request, timeout=5) as response:
        return response.read()


class MapWindow:  # pylint: disable=too-many-instance-attributes,too-few-public-methods
    """Отрисовка карты и обработка действий пользователя."""

    def __init__(self) -> None:
        """Подготовить окно с картой Красноярска."""
        pygame.init()
        pygame.display.set_caption("Практическая 4 — поиск ближайшего объекта")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT + 112))
        self.font = pygame.font.SysFont("arial", 17)
        x, y = to_pixel(56.012, 92.866)
        self.left, self.top = int(x) - WIDTH // 2, int(y) - HEIGHT // 2
        self.point = None  # type: Optional[Pixel]
        self.result = {}
        self.category = 0
        self.message = "Щёлкните на карте, чтобы выбрать точку."
        self.pool = ThreadPoolExecutor(max_workers=5)
        self.pending: Optional[Future] = None
        self.tiles = {}  # type: Dict[Tuple[int, int], Union[Future, pygame.Surface, None]]

    def _tile_map(self) -> None:
        """Нарисовать видимые фрагменты карты."""
        self.screen.fill((231, 236, 240))
        failed = False
        self.screen.set_clip((0, 0, WIDTH, HEIGHT))
        for x in range(self.left // 256, (self.left + WIDTH - 1) // 256 + 1):
            for y in range(self.top // 256, (self.top + HEIGHT - 1) // 256 + 1):
                key = (x, y)
                if key not in self.tiles:
                    self.tiles[key] = self.pool.submit(load_tile, x, y)
                tile = self.tiles[key]
                if isinstance(tile, Future):
                    if not tile.done():
                        continue
                    try:
                        tile = pygame.image.load(BytesIO(tile.result()), "tile.png").convert()
                    except (OSError, pygame.error):
                        tile = None
                    self.tiles[key] = tile
                if tile is None:
                    failed = True
                else:
                    self.screen.blit(tile, (x * 256 - self.left, y * 256 - self.top))
        self.screen.set_clip(None)
        if failed:
            self._text("Часть карты недоступна", 7, HEIGHT - 24)

    def _text(self, value: str, x: int, y: int) -> None:
        """Вывести подпись на светлом фоне."""
        self.screen.blit(self.font.render(value, True, (28, 38, 48), (245, 247, 249)), (x, y))

    def _screen_point(self, point: Pixel) -> Tuple[int, int]:
        """Найти координаты метки в окне."""
        x, y = to_pixel(*point)
        return round(x - self.left), round(y - self.top)

    def _draw(self) -> None:
        """Нарисовать карту, исходную точку и объекты."""
        self._tile_map()
        self.screen.set_clip((0, 0, WIDTH, HEIGHT))
        for place in self.result.get("places", []):
            nearest = place["key"] == self.result["nearest"]
            position = self._screen_point((place["lat"], place["lon"]))
            if nearest and self.point:
                pygame.draw.line(self.screen, (183, 54, 32),
                                 self._screen_point(self.point), position, 2)
            pygame.draw.circle(self.screen, (183, 54, 32) if nearest else (34, 116, 79),
                               position, 9 if nearest else 5)
        if self.point:
            pygame.draw.circle(self.screen, (25, 73, 161), self._screen_point(self.point), 7)
        self.screen.set_clip(None)
        self._text("© OpenStreetMap contributors · openstreetmap.org/copyright", 344, HEIGHT - 24)
        self._text("Стрелки — район | ЛКМ — точка | Enter — поиск", 10, 518)
        category = LABELS[self.category].lower()
        self._text(f"1 — кафе, 2 — магазин, 3 — аптека | {category}", 10, 545)
        for index, line in enumerate(self.message.splitlines()[:2]):
            self._text(line, 10, 572 + index * 23)
        pygame.display.flip()

    def _start_search(self) -> None:
        """Запустить поиск объектов в видимой области."""
        self.result = {}
        if self.point is None:
            self.message = "Сначала щёлкните на карте."
            return
        north, west = to_coords(self.left, self.top)
        south, east = to_coords(self.left + WIDTH, self.top + HEIGHT)
        data = {"category": self.category, "bounds": (south, west, north, east),
                "point": self.point}
        self.message = "Загружаем объекты OpenStreetMap…"
        self.pending = self.pool.submit(search, data)

    def _finish_search(self) -> None:
        """Показать ответ API и результат поиска."""
        if self.pending is None or not self.pending.done():
            return
        try:
            self.result = self.pending.result()
        except OSError:
            self.message = "API OpenStreetMap не ответил. Нажмите Enter, чтобы повторить."
        except ValueError as error:
            self.message = str(error)
        else:
            nearest_key = self.result["nearest"]
            if nearest_key is None:
                self.message = "В выбранной области объектов этого типа нет."
            else:
                nearest = next(place for place in self.result["places"]
                               if place["key"] == nearest_key)
                self.message = (
                    f"{nearest['name']} — {self.result['distance']} м по прямой\n"
                    f"{nearest['address']}"
                )
        finally:
            self.pending = None

    def _key(self, key: int) -> None:
        """Сменить район или тип объекта."""
        moves = {pygame.K_LEFT: (-192, 0), pygame.K_RIGHT: (192, 0),
                 pygame.K_UP: (0, -128), pygame.K_DOWN: (0, 128)}
        keys = (pygame.K_1, pygame.K_2, pygame.K_3)
        if key == pygame.K_RETURN:
            self._start_search()
            return
        if key in moves:
            dx, dy = moves[key]
            self.left = max(0, min(self.left + dx, WORLD - WIDTH))
            self.top = max(0, min(self.top + dy, WORLD - HEIGHT))
        elif key in keys:
            self.category = keys.index(key)
        else:
            return
        self.result = {}
        self.message = "Для поиска нажмите Enter."

    def run(self) -> None:
        """Обрабатывать события, пока окно открыто."""
        clock = pygame.time.Clock()
        try:
            while True:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        return
                    if self.pending is not None:
                        continue
                    if event.type == pygame.KEYDOWN:
                        self._key(event.key)
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        x, y = event.pos
                        if y < HEIGHT:
                            self.point = to_coords(self.left + x, self.top + y)
                            self.result = {}
                            self.message = "Точка выбрана. Для поиска нажмите Enter."
                self._finish_search()
                self._draw()
                clock.tick(30)
        finally:
            self.pool.shutdown(wait=False, cancel_futures=True)
            pygame.quit()


if __name__ == "__main__":
    MapWindow().run()
