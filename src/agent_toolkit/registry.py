"""Tool registry and @tool decorator. Wraps every tool with security + audit."""
from __future__ import annotations
import functools
import inspect
import typing
from dataclasses import dataclass
from typing import Any, Callable, get_type_hints

from .security import audit, killswitch
from .security.permissions import check_tool_allowed


@dataclass
class ToolSpec:
    name: str
    func: Callable[..., Any]
    description: str
    schema: dict[str, Any]
    rate_category: str | None = None


REGISTRY: dict[str, ToolSpec] = {}

# Maps MCP-safe name (dots replaced with underscores) → internal dotted name.
# Built automatically by the @tool decorator.
_MCP_TO_INTERNAL: dict[str, str] = {}


_PY_TO_JSON = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    list: "array",
    dict: "object",
    type(None): "null",
}


def _build_schema(func: Callable[..., Any]) -> dict[str, Any]:
    sig = inspect.signature(func)
    try:
        hints = get_type_hints(func)
    except Exception:
        hints = {}
    props: dict[str, Any] = {}
    required: list[str] = []
    for name, param in sig.parameters.items():
        if name in ("self", "cls"):
            continue
        ann = hints.get(name, str)
        origin = getattr(ann, "__origin__", None)
        # Unwrap Optional[X] / Union[X, None] (happens when a param defaults to None)
        if origin is typing.Union:
            non_none = [a for a in getattr(ann, "__args__", ()) if a is not type(None)]
            if len(non_none) == 1:
                ann = non_none[0]
                origin = getattr(ann, "__origin__", None)
        if ann is list or origin is list:
            schema = {"type": "array", "items": {}}
        elif ann is dict or origin is dict:
            schema = {"type": "object"}
        else:
            schema = {"type": _PY_TO_JSON.get(ann, "string")}
        props[name] = schema
        if param.default is inspect.Parameter.empty:
            required.append(name)
        else:
            schema["default"] = param.default
    return {
        "type": "object",
        "properties": props,
        "required": required,
        "additionalProperties": False,
    }


def tool(name: str, description: str = "", rate_category: str | None = None):
    """Decorator: registers a function as a tool."""

    def deco(func: Callable[..., Any]) -> Callable[..., Any]:
        schema = _build_schema(func)
        desc_str = description or (inspect.getdoc(func) or "").strip()

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            killswitch.check()
            check_tool_allowed(name)
            if rate_category:
                from .security import ratelimit
                ratelimit.check(rate_category)
            try:
                result = func(*args, **kwargs)
                audit.log(name, kwargs, result=result)
                return result
            except Exception as e:
                audit.log(name, kwargs, error=str(e))
                raise

        REGISTRY[name] = ToolSpec(
            name=name, func=wrapper, description=desc_str, schema=schema,
            rate_category=rate_category,
        )
        wrapper._tool_name = name  # type: ignore[attr-defined]
        # Register MCP-safe alias (dots are not allowed by MCP spec [a-z0-9_-])
        mcp_name = name.replace(".", "_")
        _MCP_TO_INTERNAL[mcp_name] = name
        return wrapper

    return deco


def call(tool_name: str, **kwargs: Any) -> Any:
    if tool_name not in REGISTRY:
        raise KeyError(f"Unknown tool: {tool_name}")
    return REGISTRY[tool_name].func(**kwargs)


def call_mcp(mcp_name: str, **kwargs: Any) -> Any:
    """Call a tool by its MCP-safe name (underscores instead of dots).
    Also accepts legacy dotted names for backward compatibility with cached sessions.
    """
    # Try underscore → dotted mapping first (new format)
    internal = _MCP_TO_INTERNAL.get(mcp_name)
    if internal is not None:
        return call(internal, **kwargs)
    # Fallback: dotted name used directly (legacy / cached client)
    if mcp_name in REGISTRY:
        return call(mcp_name, **kwargs)
    raise KeyError(f"Unknown MCP tool: {mcp_name}")


def list_tools() -> list[dict[str, Any]]:
    """Return tool list with MCP-safe names (dots replaced by underscores)."""
    return [
        {
            "name": s.name.replace(".", "_"),
            "description": s.description,
            "inputSchema": s.schema,
        }
        for s in REGISTRY.values()
    ]
