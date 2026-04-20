"""Jinja2 extensions."""

from __future__ import annotations

import json
import string
import uuid
from collections.abc import Iterable
from secrets import choice
from typing import TYPE_CHECKING, Any

import arrow
from jinja2 import Environment, nodes
from jinja2.ext import Extension
from slugify import slugify as pyslugify
from slugify.slugify import DEFAULT_SEPARATOR

if TYPE_CHECKING:
    import re

    from jinja2.parser import Parser


DATETIME_FORMAT_PRESETS: dict[str, str] = {
    'date': '%Y-%m-%d',
    'datetime': '%Y-%m-%d %H:%M:%S',
    'time': '%H:%M:%S',
    'iso': '%Y-%m-%dT%H:%M:%S%z',
    'year': '%Y',
    'month': '%Y-%m',
}
"""Mapping of human-friendly preset names to ``strftime`` format strings.

Template authors can reference these by name in ``_extensions_config``::

    {
        "_extensions_config": {
            "time": {"preset": "datetime"}
        }
    }
"""

DEFAULT_DATETIME_PRESET = 'datetime'
"""The preset applied when no explicit ``datetime_format`` is configured."""


def _get_extension_config(
    environment: Environment, extension_name: str
) -> dict[str, Any]:
    """Retrieve per-extension configuration from the template context.

    Template authors can place an ``_extensions_config`` mapping inside
    ``cookiecutter.json`` to customise extension behaviour on a per-template
    basis.  For example::

        {
            "_extensions_config": {
                "jsonify": {"indent": 2},
                "slugify": {"separator": "_"},
                "time":    {"preset": "datetime"}
            }
        }

    :param environment: The current Jinja2 environment.
    :param extension_name: Short name of the extension (e.g. ``"jsonify"``).
    :returns: Configuration dict for the extension, or ``{}`` if none.
    """
    ctx: dict[str, Any] = getattr(environment, '_cookiecutter_context', {})
    cookiecutter_ctx = ctx.get('cookiecutter', {})
    extensions_config = cookiecutter_ctx.get('_extensions_config', {})
    return extensions_config.get(extension_name, {})


class JsonifyExtension(Extension):
    """Jinja2 extension to convert a Python object to JSON.

    Supports per-template configuration via ``_extensions_config.jsonify``:

    * ``indent`` – number of spaces for indentation (default: ``4``).
    * ``sort_keys`` – whether to sort dictionary keys (default: ``True``).
    * ``ensure_ascii`` – escape non-ASCII characters (default: ``False``).
    """

    def __init__(self, environment: Environment) -> None:
        """Initialize the extension with the given environment."""
        super().__init__(environment)

        config = _get_extension_config(environment, 'jsonify')
        default_indent: int = config.get('indent', 2)
        default_sort_keys: bool = config.get('sort_keys', True)
        default_ensure_ascii: bool = config.get('ensure_ascii', False)

        def jsonify(
            obj: Any,
            indent: int | None = default_indent,
            sort_keys: bool = default_sort_keys,
            ensure_ascii: bool = default_ensure_ascii,
        ) -> str:
            return json.dumps(
                obj,
                sort_keys=sort_keys,
                indent=indent,
                ensure_ascii=ensure_ascii,
            )

        environment.filters['jsonify'] = jsonify


class RandomStringExtension(Extension):
    """Jinja2 extension to create a random string."""

    def __init__(self, environment: Environment) -> None:
        """Jinja2 Extension Constructor."""
        super().__init__(environment)

        def random_ascii_string(length: int, punctuation: bool = False) -> str:
            if punctuation:
                corpus = f'{string.ascii_letters}{string.punctuation}'
            else:
                corpus = string.ascii_letters
            return "".join(choice(corpus) for _ in range(length))

        environment.globals.update(random_ascii_string=random_ascii_string)


class SlugifyExtension(Extension):
    """Jinja2 Extension to slugify string.

    Supports per-template configuration via ``_extensions_config.slugify``:

    * ``separator`` – character(s) between slug words (default: ``"-"``).
    * ``lowercase`` – force lower-case output (default: ``True``).
    """

    def __init__(self, environment: Environment) -> None:
        """Jinja2 Extension constructor."""
        super().__init__(environment)

        config = _get_extension_config(environment, 'slugify')
        default_separator: str = config.get('separator', DEFAULT_SEPARATOR)
        default_lowercase: bool = config.get('lowercase', True)

        def slugify(
            value: str,
            entities: bool = True,
            decimal: bool = True,
            hexadecimal: bool = True,
            max_length: int = 0,
            word_boundary: bool = False,
            separator: str = default_separator,
            save_order: bool = False,
            stopwords: Iterable[str] = (),
            regex_pattern: re.Pattern[str] | str | None = None,
            lowercase: bool = default_lowercase,
            replacements: Iterable[Iterable[str]] = (),
            allow_unicode: bool = False,
        ) -> str:
            """Slugifies the value."""
            return pyslugify(
                value,
                entities,
                decimal,
                hexadecimal,
                max_length,
                word_boundary,
                separator,
                save_order,
                stopwords,
                regex_pattern,
                lowercase,
                replacements,
                allow_unicode,
            )

        environment.filters['slugify'] = slugify


class UUIDExtension(Extension):
    """Jinja2 Extension to generate uuid4 string."""

    def __init__(self, environment: Environment) -> None:
        """Jinja2 Extension constructor."""
        super().__init__(environment)

        def uuid4() -> str:
            """Generate UUID4."""
            return str(uuid.uuid4())

        environment.globals.update(uuid4=uuid4)


class TimeExtension(Extension):
    """Jinja2 Extension for dates and times.

    Supports per-template configuration via ``_extensions_config.time``:

    * ``preset`` – a named preset from :data:`DATETIME_FORMAT_PRESETS`
      (default: :data:`DEFAULT_DATETIME_PRESET`).
    * ``datetime_format`` – explicit ``strftime`` format string; takes
      precedence over ``preset`` when both are given.
    """

    tags = {'now'}

    def __init__(self, environment: Environment) -> None:
        """Jinja2 Extension constructor."""
        super().__init__(environment)

        config = _get_extension_config(environment, 'time')

        # Explicit format takes precedence; otherwise resolve preset name.
        if 'datetime_format' in config:
            default_format = config['datetime_format']
        else:
            preset = config.get('preset', DEFAULT_DATETIME_PRESET)
            default_format = DATETIME_FORMAT_PRESETS.get(preset, '%Y-%m-%d')

        environment.extend(datetime_format=default_format)

        # Expose presets as a template global for introspection.
        environment.globals['datetime_format_presets'] = DATETIME_FORMAT_PRESETS

    def _format_output(
        self, d: arrow.Arrow, datetime_format: str | None
    ) -> str:
        """Format an Arrow datetime using the given or default format."""
        if datetime_format is None:
            datetime_format = self.environment.datetime_format  # type: ignore[attr-defined]
        return d.strftime(datetime_format)

    def _datetime(
        self,
        timezone: str,
        operator: str,
        offset: str,
        datetime_format: str | None,
    ) -> str:
        d = arrow.now(timezone)

        # parse shift params from offset and include operator
        shift_params: dict[str, float] = {}
        for param in offset.split(','):
            interval, value = param.split('=')
            shift_params[interval.strip()] = float(operator + value.strip())
        d = d.shift(**shift_params)

        return self._format_output(d, datetime_format)

    def _now(self, timezone: str, datetime_format: str | None) -> str:
        return self._format_output(arrow.now(timezone), datetime_format)

    def parse(self, parser: Parser) -> nodes.Output:
        """Parse datetime template and add datetime value."""
        lineno = next(parser.stream).lineno

        node = parser.parse_expression()

        if parser.stream.skip_if('comma'):
            datetime_format = parser.parse_expression()
        else:
            datetime_format = nodes.Const(None)

        if isinstance(node, nodes.Add):
            call_method = self.call_method(
                '_datetime',
                [node.left, nodes.Const('+'), node.right, datetime_format],
                lineno=lineno,
            )
        elif isinstance(node, nodes.Sub):
            call_method = self.call_method(
                '_datetime',
                [node.left, nodes.Const('-'), node.right, datetime_format],
                lineno=lineno,
            )
        else:
            call_method = self.call_method(
                '_now',
                [node, datetime_format],
                lineno=lineno,
            )
        return nodes.Output([call_method], lineno=lineno)
