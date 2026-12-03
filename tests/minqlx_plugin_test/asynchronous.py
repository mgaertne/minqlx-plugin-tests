from collections.abc import Awaitable, Callable


def resolving(value: object = None) -> Callable[..., Awaitable[object]]:
    """An answer for mockito's ``thenAnswer`` that makes a stubbed method awaitable.

    Every call hands out a fresh coroutine, so the method can be awaited any number of times.

    Args:
        value: what awaiting the stubbed method returns.

    Returns:
        the answer to pass to ``thenAnswer``.
    """

    async def answer(*_args: object, **_kwargs: object) -> object:
        return value

    return answer
