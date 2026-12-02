from __future__ import annotations

from typing import TYPE_CHECKING, Any, LiteralString, cast, overload

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from contextlib import AbstractContextManager
    from types import TracebackType

    from logfire import LogfireSpan

import functools
import inspect

from mtflow.config import get_config


class _Trace:
    """What mtflow.trace(...) returns: a decorator (-> logfire.instrument) and a context manager (-> logfire.span).

    When tracing is off, both are plain: the function is called as is and the block just runs, Logfire is never touched.
    NOTE: internally a trace of one call or block is a Logfire span; users only see "trace".
    """

    def __init__(self, name: LiteralString | None = None, /, *, record_return: bool = False, **attributes: Any):
        self._name = name
        self._record_return = record_return
        self._attributes = attributes
        # Logfire's span of the current with-block, None when tracing is off
        self._span_cm: AbstractContextManager[LogfireSpan] | None = None
        self._span: LogfireSpan | None = None

    def __call__[**P, R](self, func: Callable[P, R]) -> Callable[P, R]:
        if self._attributes:
            # a function's trace gets its attributes from the function's arguments
            raise TypeError(
                f'mtflow.trace() as a decorator takes no attributes, got {sorted(self._attributes)}; '
                + "they're only for a with-block, e.g. with mtflow.trace('check risk', qty=qty)"
            )
        import logfire

        # Logfire's version of func, called instead of func when tracing is on
        traced = logfire.instrument(self._name, record_return=self._record_return)(func)

        if inspect.iscoroutinefunction(func):
            # NOTE: an async wrapper, so the decorated function still looks async to inspect, e.g. to Litestar
            async_func = cast("Callable[P, Awaitable[Any]]", func)
            async_traced = cast("Callable[P, Awaitable[Any]]", traced)

            @functools.wraps(func)
            async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> Any:
                if get_config().is_tracing():
                    return await async_traced(*args, **kwargs)
                return await async_func(*args, **kwargs)

            return cast("Callable[P, R]", async_wrapper)

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            if get_config().is_tracing():
                return traced(*args, **kwargs)
            return func(*args, **kwargs)

        return wrapper

    def __enter__(self) -> _Trace:
        if self._name is None:
            raise TypeError("mtflow.trace() as a with-block needs a name, e.g. with mtflow.trace('check risk'):")
        if get_config().is_tracing():
            import logfire

            self._span_cm = logfire.span(self._name, **self._attributes)
            self._span = self._span_cm.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._span_cm is not None:
            span_cm, self._span_cm, self._span = self._span_cm, None, None
            span_cm.__exit__(exc_type, exc_value, traceback)

    def set_attribute(self, key: str, value: Any) -> None:
        """Sets an attribute on the with-block's trace, a no-op when tracing is off."""
        if self._span is not None:
            self._span.set_attribute(key, value)


@overload
def trace[**P, R](func: Callable[P, R], /) -> Callable[P, R]: ...
@overload
def trace(name: LiteralString | None = None, /, *, record_return: bool = False, **attributes: Any) -> _Trace: ...
def trace(
    func_or_name: Callable[..., Any] | LiteralString | None = None,
    /,
    *,
    record_return: bool = False,
    **attributes: Any,
) -> Callable[..., Any] | _Trace:
    """Traces a function call or a block of code, nested under the current trace.
    Off until mtflow.enable_tracing(); while off, traced functions and blocks run as plain code.

    @mtflow.trace                                       # named after the function
    @mtflow.trace('trade {symbol}', record_return=True)  # {symbol} is filled from the function's arguments
    with mtflow.trace('check risk', qty=qty) as t:      # a block, with explicit attributes
        t.set_attribute('approved', True)

    Args:
        func_or_name: the function, for the bare @mtflow.trace; otherwise the trace's name (a template),
            required for a with-block, defaults to the function's name for a decorator.
        record_return: records the function's return value in the trace's 'return' attribute, decorator only.
        attributes: the trace's attributes, with-block only; a decorated function's come from its arguments.
    """
    if callable(func_or_name):
        return _Trace(record_return=record_return)(func_or_name)
    return _Trace(func_or_name, record_return=record_return, **attributes)
