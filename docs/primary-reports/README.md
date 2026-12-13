# Первичные отчёты

Запуск от 13 декабря 2026 года выполнен в Windows с Python 3.12.10 и pytest 8.3.3. Для каждого сервиса подготовлено отдельное окружение. Проверялся код [efa2e4c](https://github.com/insukuro/aiesec_match/commit/efa2e4c95f7996b0ea42b5698014c4712e5fb2ae). Сводная таблица сформирована по элементам `testcase` в трёх отчётах JUnit. Четыре внешние проверки Parser исключены до запуска, в JUnit их нет.

| Набор | Прошло | Журнал | Результаты отдельных тестов | Зависимости |
| --- | --- | --- | --- | --- |
| Matcher | 250 | [matcher.log](matcher.log) | [matcher.xml](matcher.xml) | [matcher-freeze.txt](matcher-freeze.txt) |
| Parser | 78 | [parser.log](parser.log) | [parser.xml](parser.xml) | [parser-freeze.txt](parser-freeze.txt) |
| Backend | 49 | [backend.log](backend.log) | [backend.xml](backend.xml) | [backend-freeze.txt](backend-freeze.txt) |
| Контрольные примеры | 16 из 17 | [Сценарии](../extended-tests/README.md) | [check_examples.json](check_examples.json) | Среда Matcher |

[Разбивка по 28 модулям](by-module.csv) содержит только запуски pytest. [Контрольные суммы SHA-256](SHA256SUMS) относятся к передаваемым копиям журналов, файлов окружения, выгрузки и таблицы. В журналах путь к рабочему каталогу заменён на `[WORK]`, в XML имя компьютера заменено на `local-test`. Нормализованы окончания строк. Имена проверок, время, статусы и сообщения о предупреждениях сохранены.

## Как воспроизвести

В корне репозитория подготовить три виртуальных окружения. В каждом установить соответствующий набор через `python -m pip install -r infra/requirements/matcher-dev.txt`, заменяя matcher на parser или backend. Для точного восстановления версий использовать соответствующий файл `-freeze.txt` в чистом окружении. Для сравнения сохранить новые отчёты в отдельной папке `results` в корне проекта. Команды ниже выполняют из каталога соответствующего сервиса, активировав его окружение.

### Matcher

```bash
python -m pytest -p no:cacheprovider -q --tb=short --junitxml=../results/matcher.xml
```

### Parser

```bash
python -m pytest -p no:cacheprovider -q --tb=short -o addopts="" -m "not live" --strict-markers --junitxml=../results/parser.xml
```

### Backend

```bash
python -m pytest -p no:cacheprovider -q --tb=short -o addopts="" tests/test_age.py tests/test_completeness.py tests/test_errors.py tests/test_auth_unit.py tests/test_schemas_unit.py tests/test_matcher_client.py --junitxml=../results/backend.xml
```

### Дополнительный набор

Выполнить из корня проекта в среде Matcher. После запуска проверить код завершения и имя каждой несовпавшей проверки. Для этой версии ожидается код 1 из-за AGE-31.

```bash
python docs/extended-tests/check_examples.py > results/check_examples.json
```

Параметр `-o addopts=""` отменяет заданные в файле конфигурации дополнительные аргументы для Parser и Backend. Выводы о покрытии строк кода по этим результатам не делались. Протокол с границами применимости находится [в отдельном документе](../test-protocol.md).

## Ранее опубликованные материалы

[Системный отчёт от 27.11.2026](../system-test-report.md) содержит 146 проверок и восемь неуспешных результатов. [Отчёт Playwright от 28.11.2026](https://github.com/insukuro/aiesec_match/blob/efa2e4c95f7996b0ea42b5698014c4712e5fb2ae/web/specs/recommendations-favorites-fault-validation.md) описывает проверку сохранения избранного при контролируемом изменении поведения сервера. Эти документы относятся к более ранним версиям продукта и учитываются отдельно.
