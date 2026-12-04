"""Проверки грамматики, вычисления и контракта CLI."""

import subprocess
import sys
import unittest
from pathlib import Path

import yaml

from src.main import ConfigError, evaluate


ROOT = Path(__file__).resolve().parents[1]


def run_cli(source):
    """Выполнить транслятор с указанным stdin."""
    return subprocess.run(
        [sys.executable, "-m", "src.main"], cwd=ROOT, input=source,
        capture_output=True, check=False,
    )


class TranslatorTests(unittest.TestCase):
    """Проверить синтаксис и преобразование значений."""

    def test_nested_constants(self):
        """Подстановки работают для чисел, строк и массивов."""
        source = '''var _port 0O20;
        var note "строка || с комментарием внутри";
        var data << ${_port}, ${note}, << >> >>;
        << ${data}, << 0o7, ${_port} >> >> || комментарий
        '''
        self.assertEqual(evaluate(source), [
            [16, "строка || с комментарием внутри", []], [7, 16],
        ])

    def test_document_values(self):
        """Сохраняются скаляры, порядок значений и экранирование."""
        self.assertEqual(evaluate('0o12'), 10)
        self.assertEqual(evaluate(r'"a\"b" 0o1'), ['a"b', 1])
        self.assertEqual(evaluate('|| только комментарий'), [])

    def test_invalid_syntax(self):
        """Ошибки синтаксиса содержат строку и столбец."""
        for source in ('0o8', '42', '<< 0o1 0o2 >>', '<< 0o1',
                       'var Upper 0o1;', 'var name 0o1', '"без конца'):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, 'Строка .*столбец'):
                    evaluate(source)

    def test_invalid_constant(self):
        """Запрещены ссылки вперёд и повторное объявление."""
        with self.assertRaisesRegex(ConfigError, 'не объявлена'):
            evaluate('${port} var port 0o1;')
        with self.assertRaisesRegex(ConfigError, 'уже объявлена'):
            evaluate('var port 0o1; var port 0o2;')

    def test_examples(self):
        """Оба предметных примера дают ожидаемый YAML."""
        examples = {
            'server': ['localhost', 8080, ['/health', '/api']],
            'greenhouse': ['Северная зона', 24, [8, 18]],
        }
        for name, expected in examples.items():
            with self.subTest(example=name):
                source = (ROOT / 'examples' / f'{name}.cfg').read_bytes()
                result = run_cli(source)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(yaml.safe_load(result.stdout), expected)
                self.assertEqual(result.stderr, b'')

    def test_cli_error(self):
        """При ошибке YAML не печатается, код завершения ненулевой."""
        result = run_cli(b'<< 0o9 >>')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b'')
        self.assertTrue(result.stderr)
