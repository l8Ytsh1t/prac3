"""Command-line entry point for converting a UTF-8 configuration file."""

import argparse
import sys
from pathlib import Path

from converter import ConfigurationError, convert_to_yaml


def main(argv=None):
    """Write YAML to stdout or report an input error and return status 1."""
    parser = argparse.ArgumentParser(description="Convert variant 11 to YAML.")
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="UTF-8 input file"
    )
    args = parser.parse_args(argv)
    try:
        source = args.input.read_text(encoding="utf-8-sig")
        output = convert_to_yaml(source)
    except (OSError, UnicodeError, ConfigurationError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
