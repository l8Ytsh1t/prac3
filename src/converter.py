"""Parse variant 11 configurations and serialize their values to YAML."""

import math
from pathlib import Path

import yaml
from lark import Lark, UnexpectedInput, v_args
from lark.exceptions import VisitError
from lark.visitors import Transformer_NonRecursive


GRAMMAR = Path(__file__).with_name("grammar.lark")
SINGLE_VALUE = 1
PARSER = Lark(
    GRAMMAR.read_text(encoding="utf-8"), parser="lalr",
    maybe_placeholders=False,
)


class ConfigurationError(ValueError):
    """Report invalid syntax or an invalid constant or number."""


@v_args(inline=True)
class ConfigurationTransformer(Transformer_NonRecursive):
    """Evaluate statements in source order using a fresh constant table."""

    def __init__(self):
        """Create storage for declarations and output values."""
        super().__init__()
        self.constants = {}
        self.values = []

    def number(self, token):
        """Convert a decimal token to a finite floating-point number."""
        value = float(token)
        if not math.isfinite(value):
            raise ConfigurationError(
                f"Строка {token.line}, столбец {token.column}. "
                "Число выходит за пределы диапазона float."
            )
        return value

    def string(self, token):
        """Remove the surrounding single quotes."""
        return token[1:-1]

    def array(self, *values):
        """Collect array elements in source order."""
        return list(values)

    def reference(self, name):
        """Return a previously declared constant or report its location."""
        if name not in self.constants:
            raise ConfigurationError(
                f"Строка {name.line}, столбец {name.column}. "
                f"Неизвестная константа {name!s}."
            )
        return self.constants[name]

    def declaration(self, name, value):
        """Register a constant and reject duplicate declarations."""
        if name in self.constants:
            raise ConfigurationError(
                f"Строка {name.line}, столбец {name.column}. "
                f"Константа {name!s} уже объявлена."
            )
        self.constants[name] = value

    def output_value(self, value):
        """Keep a top-level value for YAML output."""
        self.values.append(value)

    def start(self, *_statements):
        """Return the configuration's top-level values."""
        return self.values


class ConfigurationDumper(yaml.SafeDumper):
    """Emit ordinary YAML values when a constant array is reused."""

    def ignore_aliases(self, _data):
        """Disable YAML anchors and aliases."""
        return True


def parse_configuration(source):
    """Parse input and return top-level values with constants substituted."""
    try:
        tree = PARSER.parse(source)
        return ConfigurationTransformer().transform(tree)
    except UnexpectedInput as error:
        context = error.get_context(source).rstrip()
        raise ConfigurationError(
            f"Синтаксическая ошибка. Строка {error.line}, "
            f"столбец {error.column}.\n{context}"
        ) from error
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigurationError):
            raise error.orig_exc from error
        raise


def convert_to_yaml(source):
    """Serialize a single value directly and multiple values as a list."""
    values = parse_configuration(source)
    value = values[0] if len(values) == SINGLE_VALUE else values
    try:
        return yaml.dump(
            value, Dumper=ConfigurationDumper, allow_unicode=True
        )
    except RecursionError as error:
        raise ConfigurationError(
            "Вложенность массивов превышает предел сериализации YAML."
        ) from error
