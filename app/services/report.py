"""report.py - a text summary of a competition so far.

    text = summary_text(competition_summary(competition, results, class_names), cyphers=...)

The summary gives the number of race days, races and finishes, how many different sailors have
taken part (in each class), each race day's figures, how many boats have sailed enough races
for Best of N Races, and the leading boats on Average Points. The leaders' classes are shown by
their cyphers (cyphers: full name -> cypher, from the club's classes file), "(65 / Va)" for
"(DF65 / Victoria)"; a class without one keeps its full name.
"""

from __future__ import annotations

import datetime

from ..model.competition import Competition
from ..model.results import AVERAGE_POINTS, Results, best_of
from ..model.summary import CompetitionSummary, DaySummary, Leader
from .scoring import CLASS_SEPARATOR, current_results, final_results

LEADERS = 3                 # how many of the leading places the report lists
NOT_A_CLUB_SAILOR = "not a club sailor"


def competition_summary(competition: Competition, results: Results,
                        class_names: list[str] | None = None) -> CompetitionSummary:
    """results are every boat's (scoring.competition_results). class_names are the
    competition's classes by their full names (default: as stored)."""
    summary = CompetitionSummary(competition.title, competition.year,
                                 list(class_names or competition.classes),
                                 competition.race_count)
    for d, day in enumerate(competition.race_days):
        finishes = [len(list(race.places())) for race in day.races]
        summary.days.append(DaySummary(
            day.label, len(day.races), sum(1 for f in finishes if f), sum(finishes),
            sum(1 for r in results.competitors if r.day_points[d] is not None)))
    summary.competitors = len(results.competitors)
    for r in results.competitors:
        summary.by_class[r.boat_class] = summary.by_class.get(r.boat_class, 0) + 1
    current = current_results(results)
    summary.leaders = [Leader(place, r.sail_numbers, r.boat_class, r.name, float(r.average), r.races)
                       for place, r in zip(current.places(), current.competitors)
                       if place <= LEADERS]
    if competition.race_count:
        summary.qualified = len(final_results(results).competitors)
    return summary


def summary_text(summary: CompetitionSummary, generated: datetime.datetime | None = None,
                 cyphers: dict[str, str] | None = None) -> str:
    generated = generated or datetime.datetime.now()
    counted = (f"best {summary.race_count} races count" if summary.race_count
               else "every race counts")
    lines = [f"{summary.name} - competition report",
             f"{summary.year} · {', '.join(summary.classes)} · {counted}",
             f"Produced {generated:%d %B %Y %H:%M}",
             "",
             f"Race days:    {len(summary.days)}",
             f"Races sailed: {summary.races_sailed} (of {summary.races} in the tables)",
             f"Finishes:     {summary.finishes}",
             f"Competitors:  {summary.competitors} different sailors"]
    for boat_class in sorted(summary.by_class, key=lambda c: (c == "", c.upper())):
        lines.append(f"    {boat_class or NOT_A_CLUB_SAILOR}: {summary.by_class[boat_class]}")
    if summary.qualified is not None:
        lines.append(f"Qualified:    {summary.qualified} with {summary.race_count} races or more "
                     f"(in {best_of(summary.race_count)})")

    if summary.days:
        width = max(len("Race day"), *(len(d.name) for d in summary.days))
        lines += ["", f"{'Race day':<{width}}  Races  Sailors  Finishes"]
        lines += [f"{d.name:<{width}}  {d.races_sailed:>5}  {d.boats:>7}  {d.finishes:>8}"
                  for d in summary.days]
    else:
        lines += ["", "No race days yet."]

    if summary.leaders:
        lines += ["", f"Leading on {AVERAGE_POINTS} (average points per race):"]
        rows = []
        for leader in summary.leaders:
            classes = CLASS_SEPARATOR.join((cyphers or {}).get(c, c)
                                           for c in leader.boat_class.split(CLASS_SEPARATOR))
            rows.append((f"{leader.place}.", leader.sail_number,
                         f"({classes})" if leader.boat_class else "", leader.name,
                         f"{leader.average:.2f}", f"over {leader.races} "
                         f"race{'s' if leader.races != 1 else ''}"))
        # in columns, so the scores line up
        widths = [max(len(row[i]) for row in rows) for i in range(5)]
        for row in rows:
            lines.append(f"  {row[0]:>{widths[0]}} {row[1]:<{widths[1]}}  {row[2]:<{widths[2]}}  "
                         f"{row[3]:<{widths[3]}}  {row[4]:>{widths[4]}} {row[5]}".rstrip())
    return "\n".join(lines) + "\n"
