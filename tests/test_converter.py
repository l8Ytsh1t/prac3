"""Verify syntax, evaluation and the YAML command-line interface."""

import subprocess
import sys
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
EXAMPLES = ROOT / "examples"
SUCCESS = 0
INPUT_ERROR = 1
USAGE_ERROR = 2
sys.path.insert(0, str(SRC))

from converter import ConfigurationError, convert_to_yaml  # noqa: E402


def run_cli(*arguments):
    """Run the CLI as a separate UTF-8 process."""
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(SRC / "main.py"), *arguments],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


class ConverterTests(unittest.TestCase):
    """Exercise all value types, nesting and invalid input."""

    def test_decimals(self):
        """Parse unsigned and signed decimals as YAML numbers."""
        self.assertEqual(yaml.safe_load(convert_to_yaml("({1.0,+2.5,-3.0})")),
                         [1.0, 2.5, -3.0])

    def test_strings(self):
        """Preserve text, including YAML keywords and comment markers."""
        source = "({'Слово', 'null', '', '#| текст |#', '1.0'})"
        self.assertEqual(
            yaml.safe_load(convert_to_yaml(source)),
            ["Слово", "null", "", "#| текст |#", "1.0"],
        )

    def test_comments_and_nested_arrays(self):
        """Ignore multiline comments and keep nested and empty arrays."""
        source = "({ 1.0, #| ignore\n 2.0 |# ({ ({}) }), 'end' })"
        self.assertEqual(
            yaml.safe_load(convert_to_yaml(source)),
            [1.0, [[]], "end"],
        )

    def test_constant_types(self):
        """Resolve scalar, array and chained references in nested arrays."""
        source = (
            "(def N_2 -2.0); (def Label 'режим'); "
            "(def Data ({[N_2], ({[Label]})})); (def Alias [Data]); "
            "({[Alias], [Data], [N_2], [Label]})"
        )
        self.assertEqual(
            yaml.safe_load(convert_to_yaml(source)),
            [[-2.0, ["режим"]], [-2.0, ["режим"]], -2.0, "режим"],
        )

    def test_document_shapes(self):
        """Handle scalar, multiple and absent output values."""
        cases = {
            "'слово'": "слово",
            "(def N 1.0); [N] 'x'": [1.0, "x"],
            "(def N 1.0);": [],
            "#| comment |#": [],
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(yaml.safe_load(convert_to_yaml(source)),
                                 expected)

    def test_syntax_errors(self):
        """Reject bad tokens, separators and unfinished constructs."""
        sources = (
            "42", ".5", "1.", "1.0e2", '"text"', "'a\nb'", "({1.0,})",
            "({1.0 2.0})", "({1.0)", "#| unfinished", "'unfinished",
            "[_name]", "(def 9name 1.0);", "(defName 1.0);",
            "(def name 1.0)", "[name", "@",
        )
        for source in sources:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigurationError,
                                            r"Синтаксическая ошибка"):
                    convert_to_yaml(source)

    def test_constant_errors(self):
        """Reject unknown, forward, self and duplicate references."""
        cases = {
            "[missing]": "Неизвестная константа",
            "[a] (def a 1.0);": "Неизвестная константа",
            "(def a [a]);": "Неизвестная константа",
            "(def a 1.0); (def a 2.0);": "уже объявлена",
        }
        for source, message in cases.items():
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigurationError, message):
                    convert_to_yaml(source)

    def test_constants_are_local(self):
        """Use a separate constant table for each input file."""
        convert_to_yaml("(def Local 1.0);")
        with self.assertRaises(ConfigurationError):
            convert_to_yaml("[Local]")


class CliTests(unittest.TestCase):
    """Check all examples and the public CLI error behavior."""

    def test_examples(self):
        """Convert each example and check its YAML data."""
        cases = {
            "greenhouse.cfg": [
                ["температура", [18.5, 24.0]], ["ночь", 16.0]
            ],
            "audio.cfg": [["мастер", -3.0], ["эквалайзер", [0.0, 2.5, -1.0]]],
            "logistics.cfg": [
                ["склад А", [55.75, 37.62]], ["склад Б", [59.93, 30.31]]
            ],
        }
        for filename, expected in cases.items():
            with self.subTest(filename=filename):
                result = run_cli("--input", str(EXAMPLES / filename))
                self.assertEqual(result.returncode, SUCCESS, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(yaml.safe_load(result.stdout), expected)

    def test_missing_file(self):
        """Report a missing file on stderr without writing YAML."""
        result = run_cli("-i", str(EXAMPLES / "missing.cfg"))
        self.assertEqual(result.returncode, INPUT_ERROR)
        self.assertEqual(result.stdout, "")
        self.assertIn("Ошибка", result.stderr)

    def test_required_input_flag(self):
        """Require the input flag and keep usage errors off stdout."""
        result = run_cli()
        self.assertEqual(result.returncode, USAGE_ERROR)
        self.assertEqual(result.stdout, "")
        self.assertIn("--input", result.stderr)
