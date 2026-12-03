from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import _types as _t
    from .models import Response

HOOKS: list[str] = ["response"]


def default_hooks() -> dict[str, list[_t.HookType]]:
    return {event: [] for event in HOOKS}


def dispatch_hook(
    key: str,
    hooks: _t.HooksInputType | None,
    hook_data: Response,
    **kwargs: Any,
) -> Response:
    registered = (hooks or {}).get(key)
    if registered:
        for hook in [registered] if callable(registered) else registered:
            result = hook(hook_data, **kwargs)
            if result is not None:
                hook_data = result
    return hook_data
