"""limits.py - how big things may be, and the defaults for new race days.

DEFAULT_RACES and DEFAULT_ROWS are where the size of a new race day starts. properties.xml in
the data folder (storage/settings_store.py) can change them; a new club takes its size from
there, a new competition from its club, and a new race day from its competition, each of which
can be changed (in the club's and the competition's details). A club or competition from before
they had one goes by the one above it (new_race_day_size).
"""

MAX_RACES = 12       # races (table columns) in one race day
MAX_PLACES = 15      # finishing places (table rows) in one race
DEFAULT_RACES = 4    # races a new race day starts with (the window can add up to MAX_RACES)
DEFAULT_ROWS = 5     # rows the race day window shows for an empty race day
SESSION_RACES = 8    # races in a session: adding more, the race day window suggests a new
                     # session (another race day, the same day); properties.xml can change it
MIN_YEAR, MAX_YEAR = 1900, 2200


def size_problem(races, rows) -> str | None:
    """Why this cannot be the size of a new race day, or None if it can (None: not set)."""
    if races is not None and not (type(races) is int and 1 <= races <= MAX_RACES):
        return f"A new race day's races must be a whole number from 1 to {MAX_RACES}."
    if rows is not None and not (type(rows) is int and 1 <= rows <= MAX_PLACES):
        return f"A new race day's rows must be a whole number from 1 to {MAX_PLACES}."
    return None


def new_race_day_size(*sizes: tuple[int | None, int | None]) -> tuple[int, int]:
    """The first (races, rows) given that is set, from the nearest (a competition's) to the
    furthest (the settings'): new_race_day_size(competition_size, club_size, settings_size).
    None, or nothing set: DEFAULT_RACES and DEFAULT_ROWS."""
    races = next((r for r, _ in sizes if r is not None), DEFAULT_RACES)
    rows = next((r for _, r in sizes if r is not None), DEFAULT_ROWS)
    return races, rows
