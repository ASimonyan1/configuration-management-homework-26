"""Трансляция учебного языка (вариант 26) из stdin в YAML."""

import argparse
import json
import sys

import yaml
from lark import Discard, Lark, Transformer, UnexpectedInput, v_args
from lark.exceptions import VisitError

PARSER = Lark.open(
    "language.lark", rel_to=__file__, parser="lalr", maybe_placeholders=False
)
OCTAL_BASE = 8


class ConfigError(ValueError):
    """Ошибка исходного документа."""


def located(token, message):
    """Добавить координаты к диагностике."""
    location = f"Строка {token.line}, столбец {token.column}"
    return ConfigError(f"{location}: {message}")


@v_args(inline=True)
class Evaluate(Transformer):
    """Вычислить значения и константы в порядке записи."""

    def __init__(self):
        """Завести таблицу констант для одного документа."""
        super().__init__()
        self.constants = {}

    def octal(self, token):
        """Преобразовать восьмеричное целое."""
        return int(token, OCTAL_BASE)

    def string(self, token):
        """Раскодировать строку и проверить Unicode."""
        try:
            value = json.loads(token)
            value.encode("utf-8")
        except ValueError as error:
            raise located(token, "некорректная строка") from error
        return value

    def array(self, *values):
        """Собрать массив, включая вложенные значения."""
        return list(values)

    def declaration(self, name, value):
        """Сохранить константу без вывода объявления в YAML."""
        if name in self.constants:
            raise located(name, f"константа «{name}» уже объявлена")
        self.constants[name] = value
        return Discard

    def reference(self, name):
        """Подставить значение ранее объявленной константы."""
        if name not in self.constants:
            raise located(name, f"константа «{name}» не объявлена")
        return self.constants[name]

    def start(self, *values):
        """Вернуть корневое значение или список значений."""
        return values[0] if len(values) == 1 else list(values)


def evaluate(text):
    """Разобрать документ и вычислить результат."""
    try:
        return Evaluate().transform(PARSER.parse(text))
    except UnexpectedInput as error:
        location = f"Строка {error.line}, столбец {error.column}"
        context = error.get_context(text).rstrip()
        message = f"{location}: ошибка синтаксиса\n{context}"
        raise ConfigError(message) from error
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigError):
            raise error.orig_exc from error
        raise


def main(argv=None):
    """Прочитать UTF-8 из stdin и записать YAML в stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    try:
        source = sys.stdin.buffer.read().decode("utf-8-sig")
        result = yaml.safe_dump(evaluate(source), allow_unicode=True)
    except (ConfigError, UnicodeError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(result.encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
