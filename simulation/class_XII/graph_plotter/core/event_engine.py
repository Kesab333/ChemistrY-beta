from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class EventSpec:
    label: str
    expression: object
    terminal: bool
    direction: float = 0.0


@dataclass(slots=True)
class EventSummary:
    label: str
    times: list[float] = field(default_factory=list)


class EventEngine:
    def summarize(self, labels: list[str], t_events: list[object] | None) -> list[EventSummary]:
        if not t_events:
            return []
        summaries: list[EventSummary] = []
        for label, hits in zip(labels, t_events):
            times = [float(value) for value in hits]
            summaries.append(EventSummary(label=label, times=times))
        return summaries


__all__ = ["EventEngine", "EventSpec", "EventSummary"]
