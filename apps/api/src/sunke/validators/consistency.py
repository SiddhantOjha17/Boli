"""Cross-field consistency checks (M2.3). Pure functions; advisory, never blocking."""

from __future__ import annotations

from datetime import date

from sunke.text import normalize

_TITLES = frozenset(
    {"shri", "shree", "sri", "smt", "shrimati", "mr", "mrs", "ms", "km", "kumari", "dr"}
    | {"श्री", "श्रीमती", "कुमारी", "सुश्री", "श्रीयुत"}
)


def _name_tokens(name: str) -> list[str]:
    return [t for t in normalize(name).split() if t not in _TITLES]


def names_match(a: str, b: str) -> bool:
    """Same person's name written twice. Ignores case, spacing, titles (Shri, Smt) and word
    order, and lets a single-letter initial stand for a full word ('R Kumar' ~ 'Ram Kumar')."""
    first, second = _name_tokens(a), _name_tokens(b)
    if not first or not second:
        return False
    if "".join(sorted(first)) == "".join(sorted(second)):
        return True
    if len(first) != len(second):
        return "".join(first) == "".join(second)
    remaining = list(second)
    for token in first:
        for candidate in remaining:
            if token == candidate or (
                (len(token) == 1 or len(candidate) == 1) and token[0] == candidate[0]
            ):
                remaining.remove(candidate)
                break
        else:
            return False
    return True


def age_on(born: date, today: date) -> int:
    years = today.year - born.year
    if (today.month, today.day) < (born.month, born.day):
        years -= 1
    return years


def age_matches_dob(stated_age: int, born: date, today: date) -> bool:
    return stated_age == age_on(born, today)


# First digit of a PIN code is the postal zone. State-level checks would need a full table;
# zone-level is reliable and enough to catch a mistyped or misheard PIN.
_ZONE_STATES: dict[str, frozenset[str]] = {
    "1": frozenset(
        {
            "delhi",
            "haryana",
            "punjab",
            "himachal pradesh",
            "jammu and kashmir",
            "chandigarh",
            "ladakh",
        }
    ),
    "2": frozenset({"uttar pradesh", "uttarakhand"}),
    "3": frozenset(
        {
            "rajasthan",
            "gujarat",
            "daman and diu",
            "dadra and nagar haveli",
            "dadra and nagar haveli and daman and diu",
        }
    ),
    "4": frozenset({"maharashtra", "goa", "madhya pradesh", "chhattisgarh"}),
    "5": frozenset({"andhra pradesh", "telangana", "karnataka"}),
    "6": frozenset({"kerala", "tamil nadu", "puducherry", "lakshadweep"}),
    "7": frozenset(
        {
            "west bengal",
            "odisha",
            "orissa",
            "assam",
            "arunachal pradesh",
            "manipur",
            "meghalaya",
            "mizoram",
            "nagaland",
            "tripura",
            "sikkim",
            "andaman and nicobar islands",
        }
    ),
    "8": frozenset({"bihar", "jharkhand"}),
}
_KNOWN_STATES: frozenset[str] = frozenset(s for states in _ZONE_STATES.values() for s in states)


def pin_matches_state(pin: str, state: str) -> bool | None:
    """True/False if `state` (English name) is consistent with the PIN's postal zone; None when
    the state is not one we know (so the caller stays silent rather than guessing)."""
    cleaned = normalize(state.replace("&", " and "))
    if cleaned not in _KNOWN_STATES or len(pin) != 6 or pin[0] not in _ZONE_STATES:
        return None
    return cleaned in _ZONE_STATES[pin[0]]
