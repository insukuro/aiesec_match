# Вклад участников

Состав команды и роли сверены с технологической картой ВКР. Соответствие имён учётным записям подтвердил участник проекта. Для проверки технического вклада приведены изменения из истории [AIESEC Match](https://github.com/insukuro/aiesec_match/commit/efa2e4c95f7996b0ea42b5698014c4712e5fb2ae) по состоянию на 13 декабря 2026 года. Даты указаны по дате автора в Git.

## Илхом Тухтаров · insukuro

Илхом работал над загрузкой каталога, серверной частью, веб-интерфейсом и их совместной работой. В декабре он изменил расчёт соответствия и объяснения рекомендаций.

| Дата | Изменение в Git | Что можно проверить |
| --- | --- | --- |
| 18.10 | [847abd1](https://github.com/insukuro/aiesec_match/commit/847abd1155a3c689aa744eb6796f2663022a9cec) | Перестройка Parser. Изменились код синхронизации, маршруты и конфигурация сервиса. |
| 11.11 | [56c1c2c](https://github.com/insukuro/aiesec_match/commit/56c1c2c63106b76ddd293032ce3799c40b39db55) | Демонстрационные версии Backend и Web, интеграция через инфраструктуру проекта. |
| 11.11 | [59558bc](https://github.com/insukuro/aiesec_match/commit/59558bcf8df25501770f69e88edbde93c07aa470) | В миграции `0002_catalog_v1.py` определены представления вакансий, требований и состояния синхронизации. |
| 16.11 | [60d9b4e](https://github.com/insukuro/aiesec_match/commit/60d9b4ec3835ef8ebdb7c5845ac7a2ad94342e0e) | Объединение тестов, изменения инфраструктуры и команд Makefile. |
| 04.12 | [bf39424](https://github.com/insukuro/aiesec_match/commit/bf39424f6194159dfc54ae33b03df5d74b56c57c) | Введён набор коэффициентов `weights.v2.yaml` для трёх программ. |
| 11.12 | [efa2e4c](https://github.com/insukuro/aiesec_match/commit/efa2e4c95f7996b0ea42b5698014c4712e5fb2ae) | Изменены сравнение признаков, объяснения совпадений, обработка профиля и сохранение веб-анкеты. |

## Эдуард Мингазиев · renko-deb

Эдуард реализовал исходную версию сервиса Matcher от чтения вакансий до формирования ответа. Отдельными изменениями он внёс тесты и настройки контейнера.

| Дата | Изменение в Git | Что можно проверить |
| --- | --- | --- |
| 11.11 | [82e9878](https://github.com/insukuro/aiesec_match/commit/82e98780266f9124b388d92f8efb05729400d478) | Модели данных Matcher и чтение записей из каталога. |
| 11.11 | [c4b765b](https://github.com/insukuro/aiesec_match/commit/c4b765bddb5f84d108036688d5633b6c02b79db2) | Подготовка признаков профиля и фильтрация вакансий по ограничениям. |
| 11.11 | [adaf148](https://github.com/insukuro/aiesec_match/commit/adaf14877edf8f8f24f005e71417a6be9df9d93e) | Частные оценки, первоначальные веса и расчёт результата в `features.py`, `weights.yaml`, `scoring.py` и схемах данных. |
| 11.11 | [48697ca](https://github.com/insukuro/aiesec_match/commit/48697cab7062903baf0f0d8d9a512c5f18b08876) | Обработчик запроса на подбор в `matcher/app/routers/match.py`. |
| 11.11 | [5bad9f1](https://github.com/insukuro/aiesec_match/commit/5bad9f1326ce7617419227d64316d25d95f3b513) | Тестовые данные и проверки фильтрации, признаков, расчёта оценки и программного интерфейса Matcher. |
| 12.11 | [812dc73](https://github.com/insukuro/aiesec_match/commit/812dc738635234e05f11f1bd28e227794c902eb6) | Доработка контейнеризации Matcher. |

## Как проверить авторство

В каждом коммите доступны имя автора, дата и изменения файлов. В локальной копии команда `git show --stat 59558bc` показывает список файлов, а `git show adaf148 -- matcher` — изменения в Matcher. Для проверки развития алгоритма нужно сопоставить ноябрьскую версию с коммитами [bf39424](https://github.com/insukuro/aiesec_match/commit/bf39424f6194159dfc54ae33b03df5d74b56c57c) и [efa2e4c](https://github.com/insukuro/aiesec_match/commit/efa2e4c95f7996b0ea42b5698014c4712e5fb2ae). Текущий метод опирается на работу обоих участников.

Количество коммитов и изменённых строк не измеряет трудоёмкость. Для обсуждения требований и совместной отладки нужны отдельные свидетельства. Номера коммитов в таблицах ведут к полным изменениям.

## Снимки страниц GitHub

### Илхом Тухтаров. Представления каталога

[![Миграция каталога в коммите 59558bc](contribution-evidence/git-59558bc.jpg)](https://github.com/insukuro/aiesec_match/commit/59558bcf8df25501770f69e88edbde93c07aa470)

### Эдуард Мингазиев. Оценки и ранжирование

[![Первые веса и расчёт оценок в adaf148](contribution-evidence/git-adaf148.jpg)](https://github.com/insukuro/aiesec_match/commit/adaf14877edf8f8f24f005e71417a6be9df9d93e)

### Эдуард Мингазиев. Автоматические тесты Matcher

[![Тесты для Matcher в 5bad9f1](contribution-evidence/git-5bad9f1.jpg)](https://github.com/insukuro/aiesec_match/commit/5bad9f1326ce7617419227d64316d25d95f3b513)

### Илхом Тухтаров. Анкета и объяснения

[![Уточнения сопоставления и анкеты в efa2e4c](contribution-evidence/git-efa2e4c.jpg)](https://github.com/insukuro/aiesec_match/commit/efa2e4c95f7996b0ea42b5698014c4712e5fb2ae)
