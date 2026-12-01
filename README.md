# Практическая №4. Поиск ближайшего объекта на карте

## Запуск в Bash

Открой терминал Bash в папке проекта. Нужен Python 3.10 или новее.
Установи зависимость один раз и запусти программу:

```bash
python -m pip install -r requirements.txt
python -m map_search
```

Стрелки перемещают карту, щелчок ставит синюю точку, 1–3 выбирают тип объекта, Enter запускает поиск. Красным отмечен ближайший объект, зелёным — остальные. Для загрузки фона и объектов из OpenStreetMap нужен интернет.

Фон карты © OpenStreetMap contributors.

## Проверка в Bash

```bash
python -m pip install pylint
python -m pylint --rcfile=.pylintrc --source-roots=. --extension-pkg-allow-list=pygame map_search
```
