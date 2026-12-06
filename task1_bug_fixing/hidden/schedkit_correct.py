"""schedkit: small scheduling helpers. Times are integer minutes unless noted."""
import datetime
import re


def merge_intervals(intervals):
    """Merge overlapping or touching intervals.

    `intervals` is an iterable of (start, end) pairs with start < end, in any
    order. Returns a new list of (start, end) tuples sorted by start, where
    intervals that overlap or touch (one ends exactly where the next starts)
    are merged into one. The input is not modified.

    >>> merge_intervals([(5, 8), (1, 3), (3, 4)])
    [(1, 4), (5, 8)]
    """
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result


def total_busy(intervals):
    """Return the total number of minutes covered by `intervals`.

    Overlapping parts are counted once.

    >>> total_busy([(0, 10), (5, 15)])
    15
    """
    return sum(end - start for start, end in merge_intervals(intervals))


def overlap_minutes(a, b):
    """Return how many minutes intervals `a` and `b` overlap, 0 if they do not.

    >>> overlap_minutes((0, 10), (5, 20))
    5
    >>> overlap_minutes((0, 10), (20, 30))
    0
    """
    return max(0, min(a[1], b[1]) - max(a[0], b[0]))


def free_slots(busy, day_start, day_end, min_len=1):
    """Return the free gaps inside [day_start, day_end).

    `busy` is an iterable of (start, end) intervals in any order; they may
    overlap each other and may extend outside the day (only the part inside
    the day counts). Returns a list of (start, end) gaps, sorted by start,
    each at least `min_len` minutes long. Includes the gap before the first
    busy interval and the gap after the last one.

    >>> free_slots([(60, 120)], 0, 180)
    [(0, 60), (120, 180)]
    """
    slots = []
    cursor = day_start
    for start, end in merge_intervals(busy):
        start = max(start, day_start)
        end = min(end, day_end)
        if end <= start:
            continue
        if start - cursor >= min_len:
            slots.append((cursor, start))
        cursor = max(cursor, end)
    if day_end - cursor >= min_len:
        slots.append((cursor, day_end))
    return slots


_DURATION_PART = re.compile(r"(\d+)([hms])")


def parse_duration(text):
    """Parse a duration such as "1h30m", "45m", "2h", "90s" or "1h 5m 30s".

    Units are h (hours), m (minutes) and s (seconds); each unit may appear at
    most once, in the order h, m, s. Spaces between parts and around the text
    are allowed, and letters may be upper or lower case. Returns the total
    number of seconds as an int. Raises ValueError for anything else,
    including an empty string.

    >>> parse_duration("1h30m")
    5400
    """
    cleaned = text.strip().lower().replace(" ", "")
    if not re.fullmatch(r"(\d+h)?(\d+m)?(\d+s)?", cleaned) or not cleaned:
        raise ValueError(f"invalid duration: {text!r}")
    factor = {"h": 3600, "m": 60, "s": 1}
    return sum(int(n) * factor[u] for n, u in _DURATION_PART.findall(cleaned))


def round_to_slot(minutes, slot=15, mode="nearest"):
    """Round `minutes` to a multiple of `slot`.

    mode "down" rounds toward the previous multiple, "up" toward the next,
    and "nearest" to the closest one, with exact halves rounding up. A value
    that is already a multiple of `slot` is returned unchanged in every mode.
    Raises ValueError for an unknown mode.

    >>> round_to_slot(22)
    15
    >>> round_to_slot(23)
    30
    """
    down = (minutes // slot) * slot
    if mode == "down" or down == minutes:
        if mode not in ("down", "up", "nearest"):
            raise ValueError(f"unknown mode: {mode!r}")
        return down
    if mode == "up":
        return down + slot
    if mode == "nearest":
        return down + slot if (minutes - down) * 2 >= slot else down
    raise ValueError(f"unknown mode: {mode!r}")


def next_occurrence(first, every_days, after):
    """Return the next date of a repeating event strictly after `after`.

    The event happens on `first` (a datetime.date) and then every
    `every_days` days. Returns the earliest occurrence that is strictly later
    than the date `after`. If `after` is before `first`, returns `first`.
    Raises ValueError if `every_days` is less than 1.

    >>> import datetime
    >>> next_occurrence(datetime.date(2026, 1, 1), 7, datetime.date(2026, 1, 8))
    datetime.date(2026, 1, 15)
    """
    if every_days < 1:
        raise ValueError("every_days must be at least 1")
    if after < first:
        return first
    steps = (after - first).days // every_days + 1
    return first + datetime.timedelta(days=steps * every_days)


def split_by_day(start, end):
    """Split an interval in absolute minutes into per-day pieces.

    A day is 1440 minutes; day 0 covers minutes [0, 1440). Returns a list of
    (day_index, start_in_day, end_in_day) tuples in order, where end_in_day
    may be 1440 for a piece that runs to midnight. An empty interval
    (start >= end) returns an empty list.

    >>> split_by_day(1400, 1500)
    [(0, 1400, 1440), (1, 0, 60)]
    """
    pieces = []
    while start < end:
        day = start // 1440
        day_end = (day + 1) * 1440
        piece_end = min(end, day_end)
        pieces.append((day, start - day * 1440, piece_end - day * 1440))
        start = piece_end
    return pieces
