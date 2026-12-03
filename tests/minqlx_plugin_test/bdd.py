from collections.abc import Sequence

import parse


@parse.with_pattern("Alice|Bob|Carol|Dave|Eve")
def _player_name(text: str) -> str:
    return text


PLAYER_NAME = {"Player": _player_name}
"""Extra type for ``parsers.parse``: ``{name:Player}`` matches only the players of the scenarios, not ``everybody``."""


def table_rows(datatable: Sequence[Sequence[str]]) -> list[dict[str, str]]:
    """Turns a Gherkin data table with a header row into one dict per row.

    Args:
        datatable: The raw table pytest-bdd passes to a step, header row first.

    Returns:
        The rows below the header, keyed by the column names.
    """
    header, *rows = datatable
    return [dict(zip(header, row)) for row in rows]
