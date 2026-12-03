from typing import TYPE_CHECKING, TypeVar, cast

from hamcrest import has_item, not_

if TYPE_CHECKING:
    from collections.abc import Collection

    from hamcrest.core.matcher import Matcher

T = TypeVar("T")


def negated(matcher: "Matcher[T]") -> "Matcher[T]":
    """:func:`hamcrest.not_` with a type signature that type checkers accept for any matcher."""
    return not_(matcher)


def has_member(item: T) -> "Matcher[Collection[T]]":
    """:func:`hamcrest.has_item` for any collection, such as a set (hamcrest types it for sequences only)."""
    return cast("Matcher[Collection[T]]", has_item(item))
