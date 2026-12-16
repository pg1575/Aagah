"""Aagah's risk engine: findings with reasons and sources, rolled up without hiding the worst one.

Risk = f(hazard, exposure, vulnerability, time). In practice each *finding* records:
  hazard        what could happen (heavy rain, dense fog, an official avalanche warning ...)
  exposure      where and when the traveller meets it (a route segment at an arrival time, the destination
                on trip days)
  vulnerability who is travelling (children, seniors) and how (road, hills, after dark), which can raise a finding
  time          whether the hazard is valid when the traveller is there

Severity is an ordinal scale, not a probability: info < low < moderate < high < severe. Thresholds are written
next to the rules that use them (journey.py, planner.py) and in docs/RISK_METHODOLOGY.md.

Rules that never change:
- The overall level is the WORST finding's severity. Findings are never averaged, so one severe hazard cannot be
  hidden by many mild ones.
- Official warnings keep the issuing authority's own severity (`official_severity`), shown as issued. Aagah only
  adds how relevant it is to this trip (`severity`), mapped from the official severity and the time overlap.
- Missing or stale data is itself a finding (kind 'data'), so "nothing found" is never shown as "all clear".
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

LEVELS = ['info', 'low', 'moderate', 'high', 'severe']
RANK = {k: i for i, k in enumerate(LEVELS)}

# CAP severity (as issued) -> Aagah relevance when the warning is valid where and when the traveller is there
CAP_TO_LEVEL = {'Extreme': 'severe', 'Severe': 'high', 'Moderate': 'moderate', 'Minor': 'low', 'Unknown': 'moderate'}

SOURCE_KINDS = ('official', 'forecast', 'climatology', 'terrain', 'route', 'data')


@dataclass
class Finding:
    kind: str                 # weather, warning, climate, terrain, darkness, duration, data
    severity: str             # one of LEVELS (Aagah's relevance to this trip)
    title: str                # short, plain
    detail: str               # why it was flagged, with numbers
    source: str               # where the fact comes from, e.g. 'Open-Meteo forecast', 'IMD via NDMA SACHET'
    source_kind: str          # official, forecast, climatology, terrain, route, data
    confidence: str = 'medium'   # high, medium, low: how much the underlying data can be trusted for this use
    where: str | None = None
    when: str | None = None
    segment: int | None = None
    official_severity: str | None = None
    alert_id: str | None = None
    advice: str | None = None
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        d = asdict(self)
        return {k: v for k, v in d.items() if v not in (None, {}, '')}


def worst(findings: list[Finding] | list[dict]) -> str:
    sev = [f.severity if isinstance(f, Finding) else f['severity'] for f in findings]
    return max(sev, key=lambda s: RANK.get(s, 0), default='info')


def raise_level(level: str, steps: int = 1, cap: str = 'high') -> str:
    """Vulnerability can raise a finding by a step, but never above `cap` (severe stays for official extremes)."""
    i = min(RANK[level] + steps, RANK[cap])
    return LEVELS[max(i, RANK[level])]


def summarise(findings: list[Finding]) -> dict:
    """Overall = worst finding. Counts per level and the top findings are returned so nothing is hidden."""
    ordered = sorted(findings, key=lambda f: (-RANK[f.severity], f.kind))
    counts = {k: 0 for k in LEVELS}
    for f in findings:
        counts[f.severity] += 1
    overall = worst(findings)
    return {'overall': overall, 'trip_level': to_trip_level(overall), 'counts': counts,
            'findings': [f.as_dict() for f in ordered],
            'limitations': [f.as_dict() for f in ordered if f.kind == 'data']}


def to_trip_level(level: str) -> str:
    """The older three-step label used across the app (low / medium / high)."""
    return 'high' if RANK[level] >= RANK['high'] else 'medium' if RANK[level] >= RANK['moderate'] else 'low'


def official_warning_finding(alert: dict, *, valid_when_there: bool, where: str | None = None,
                             when: str | None = None, segment: int | None = None) -> Finding:
    sev = alert.get('severity') or 'Unknown'
    level = CAP_TO_LEVEL.get(sev, 'moderate') if valid_when_there else 'info'
    timing = '' if valid_when_there else ' It is due to expire before you get there, so check again before you go.'
    return Finding(kind='warning', severity=level, title=alert.get('event') or 'Official warning',
                   detail=(alert.get('headline') or alert.get('description') or '')[:400] + timing,
                   source=f"{alert.get('sender') or 'Issuing authority'} via NDMA SACHET",
                   source_kind='official', confidence='high', where=where or alert.get('area'), when=when,
                   segment=segment, official_severity=sev, alert_id=alert.get('id'),
                   advice=alert.get('instruction') or 'Follow the instructions of local authorities.')
