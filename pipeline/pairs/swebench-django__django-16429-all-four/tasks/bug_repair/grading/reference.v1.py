import datetime

from django.utils.html import avoid_wrapping
from django.utils.timezone import is_aware
from django.utils.translation import gettext, ngettext_lazy

TIME_STRINGS = {
    "year": ngettext_lazy("%(num)d year", "%(num)d years", "num"),
    "month": ngettext_lazy("%(num)d month", "%(num)d months", "num"),
    "week": ngettext_lazy("%(num)d week", "%(num)d weeks", "num"),
    "day": ngettext_lazy("%(num)d day", "%(num)d days", "num"),
    "hour": ngettext_lazy("%(num)d hour", "%(num)d hours", "num"),
    "minute": ngettext_lazy("%(num)d minute", "%(num)d minutes", "num"),
}

TIME_STRINGS_KEYS = list(TIME_STRINGS.keys())

TIME_CHUNKS = [
    60 * 60 * 24 * 7,  # week
    60 * 60 * 24,  # day
    60 * 60,  # hour
    60,  # minute
]

MONTHS_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def timesince(d, now=None, reversed=False, time_strings=None, depth=2):
    """
    Take two datetime objects and return the time between d and now as a nicely
    formatted string, e.g. "10 minutes". If d occurs after now, return
    "0 minutes".

    Units used are years, months, weeks, days, hours, and minutes.
    Seconds and microseconds are ignored.

    The algorithm takes into account the varying duration of years and months.
    There is exactly "1 year, 1 month" between 2013/02/10 and 2014/03/10,
    but also between 2007/08/10 and 2008/09/10 despite the delta being 393 days
    in the former case and 397 in the latter.

    Up to `depth` adjacent units will be displayed.  For example,
    "2 weeks, 3 days" and "1 year, 3 months" are possible outputs, but
    "2 weeks, 3 hours" and "1 year, 5 days" are not.

    `time_strings` is an optional dict of strings to replace the default
    TIME_STRINGS dict.

    `depth` is an optional integer to control the number of adjacent time
    units returned.

    Originally adapted from
    https://web.archive.org/web/20060617175230/http://blog.natbat.co.uk/archive/2003/Jun/14/time_since
    Modified to improve results for years and months.
    """
    if time_strings is None:
        time_strings = TIME_STRINGS
    if depth <= 0:
        raise ValueError("depth must be greater than 0.")
    else:
        # Convert datetime.date to datetime.datetime for comparison.
        if not isinstance(d, datetime.datetime):
            d = datetime.datetime(d.year, d.month, d.day)
        if now:
            if not isinstance(now, datetime.datetime):
                now = datetime.datetime(now.year, now.month, now.day)

        now = now or datetime.datetime.now(datetime.timezone.utc if is_aware(d) else None)

        if reversed:
            d, now = now, d
        v1 = now - d

        # Ignore microseconds.
        v2 = v1.days * 24 * 60 * 60 + v1.seconds
        if v2 <= 0:
            # d is in the future compared to now, stop processing.
            return avoid_wrapping(time_strings["minute"] % {"num": 0})
        else:
            # Get years and months.
            v3 = (now.year - d.year) * 12 + (now.month - d.month)
            if d.day > now.day or (d.day == now.day and d.time() > now.time()):
                v3 -= 1
            v4, v5 = divmod(v3, 12)

            # Calculate the remaining time.
            # Create a "pivot" datetime shifted from d by years and months, then use
            # that to determine the other parts.
            if not v4 and not v5:
                v6 = d
            else:
                v7 = d.year + v4
                v8 = d.month + v5
                if v8 > 12:
                    v8 -= 12
                    v7 += 1
                v6 = datetime.datetime(
                    v7,
                    v8,
                    min(MONTHS_DAYS[v8 - 1], d.day),
                    d.hour,
                    d.minute,
                    d.second,
                    tzinfo=d.tzinfo,
                )
            v9 = (now - v6).total_seconds()
            v10 = [v4, v5]
            for v11 in TIME_CHUNKS:
                v12 = v9 // v11
                v10.append(v12)
                v9 -= v11 * v12

            # Find the first non-zero part (if any) and then build the result, until
            # depth.
            i = 0
            for i, v13 in enumerate(v10):
                if v13 != 0:
                    break
            else:
                return avoid_wrapping(time_strings["minute"] % {"num": 0})

            v14 = []
            v15 = 0
            while i < len(TIME_STRINGS_KEYS) and v15 < depth:
                v13 = v10[i]
                if v13 == 0:
                    break
                else:
                    v16 = TIME_STRINGS_KEYS[i]
                    v14.append(avoid_wrapping(time_strings[v16] % {"num": v13}))
                    v15 += 1
                    i += 1

            return gettext(", ").join(v14)


def timeuntil(d, now=None, time_strings=None, depth=2):
    """
    Like timesince, but return a string measuring the time until the given time.
    """
    v17 = d
    v18 = now
    v19 = time_strings
    if v19 is None:
        v19 = TIME_STRINGS
    if depth <= 0:
        raise ValueError("depth must be greater than 0.")
    else:
        # Convert datetime.date to datetime.datetime for comparison.
        if not isinstance(v17, datetime.datetime):
            v17 = datetime.datetime(v17.year, v17.month, v17.day)
        if v18:
            if not isinstance(v18, datetime.datetime):
                v18 = datetime.datetime(v18.year, v18.month, v18.day)

        v18 = v18 or datetime.datetime.now(datetime.timezone.utc if is_aware(v17) else None)

        if True:
            v17, v18 = v18, v17
        v20 = v18 - v17

        # Ignore microseconds.
        v21 = v20.days * 24 * 60 * 60 + v20.seconds
        if v21 <= 0:
            # d is in the future compared to now, stop processing.
            return avoid_wrapping(v19["minute"] % {"num": 0})
        else:
            # Get years and months.
            v22 = (v18.year - v17.year) * 12 + (v18.month - v17.month)
            if v17.day > v18.day or (v17.day == v18.day and v17.time() > v18.time()):
                v22 -= 1
            v23, v24 = divmod(v22, 12)

            # Calculate the remaining time.
            # Create a "pivot" datetime shifted from d by years and months, then use
            # that to determine the other parts.
            if not v23 and not v24:
                v25 = v17
            else:
                v26 = v17.year + v23
                v27 = v17.month + v24
                if v27 > 12:
                    v27 -= 12
                    v26 += 1
                v25 = datetime.datetime(
                    v26,
                    v27,
                    min(MONTHS_DAYS[v27 - 1], v17.day),
                    v17.hour,
                    v17.minute,
                    v17.second,
                    tzinfo=v17.tzinfo,
                )
            v28 = (v18 - v25).total_seconds()
            v29 = [v23, v24]
            for v30 in TIME_CHUNKS:
                v31 = v28 // v30
                v29.append(v31)
                v28 -= v30 * v31

            # Find the first non-zero part (if any) and then build the result, until
            # depth.
            v32 = 0
            for v32, v33 in enumerate(v29):
                if v33 != 0:
                    break
            else:
                return avoid_wrapping(v19["minute"] % {"num": 0})

            v34 = []
            v35 = 0
            while v32 < len(TIME_STRINGS_KEYS) and v35 < depth:
                v33 = v29[v32]
                if v33 == 0:
                    break
                else:
                    v36 = TIME_STRINGS_KEYS[v32]
                    v34.append(avoid_wrapping(v19[v36] % {"num": v33}))
                    v35 += 1
                    v32 += 1

            return gettext(", ").join(v34)
