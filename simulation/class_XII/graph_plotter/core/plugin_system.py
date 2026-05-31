from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(slots=True)
class FunctionPlugin:
    name: str
    implementation: Callable[..., Any]
    aliases: tuple[str, ...] = ()
    description: str = ""


@dataclass(slots=True)
class SolverPlugin:
    name: str
    can_handle: Callable[[Any], bool]
    solve: Callable[..., Any]
    description: str = ""


@dataclass(slots=True)
class PhysicsModulePlugin:
    name: str
    factory: Callable[..., Any]
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class PluginSystem:
    def __init__(self) -> None:
        self._functions: dict[str, FunctionPlugin] = {}
        self._solvers: list[SolverPlugin] = []
        self._physics_modules: dict[str, PhysicsModulePlugin] = {}

    def register_function(
        self,
        name: str,
        implementation: Callable[..., Any],
        *,
        aliases: tuple[str, ...] = (),
        description: str = "",
    ) -> None:
        plugin = FunctionPlugin(name=name, implementation=implementation, aliases=aliases, description=description)
        self._functions[name] = plugin
        for alias in aliases:
            self._functions[alias] = plugin

    def register_solver(
        self,
        name: str,
        can_handle: Callable[[Any], bool],
        solve: Callable[..., Any],
        *,
        description: str = "",
    ) -> None:
        self._solvers.append(
            SolverPlugin(name=name, can_handle=can_handle, solve=solve, description=description)
        )

    def register_physics_module(
        self,
        name: str,
        factory: Callable[..., Any],
        *,
        description: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._physics_modules[name] = PhysicsModulePlugin(
            name=name,
            factory=factory,
            description=description,
            metadata=metadata or {},
        )

    def function_map(self) -> dict[str, Callable[..., Any]]:
        return {name: plugin.implementation for name, plugin in self._functions.items()}

    def solver_plugins(self) -> tuple[SolverPlugin, ...]:
        return tuple(self._solvers)

    def physics_modules(self) -> dict[str, PhysicsModulePlugin]:
        return self._physics_modules.copy()


plugin_system = PluginSystem()


__all__ = [
    "FunctionPlugin",
    "PhysicsModulePlugin",
    "PluginSystem",
    "SolverPlugin",
    "plugin_system",
]
