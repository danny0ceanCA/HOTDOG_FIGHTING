"""Normalize the reported bout class for rankings within a single sport.

Readers supply a named class or a contracted limit in pounds. Do not pass
individual weigh-ins, roster weights, or free text from a result sheet.
An empty result leaves the bout outside the division rankings.
"""
import re


# Common U.S. limits only. A number between limits could be a catchweight,
# even if it is just one pound over a class. Never round up or down.
_LIMITS = {
    'mma': {
        105: 'Atomweight', 115: 'Strawweight', 125: 'Flyweight', 135: 'Bantamweight',
        145: 'Featherweight', 155: 'Lightweight', 170: 'Welterweight',
        185: 'Middleweight', 205: 'Light Heavyweight', 265: 'Heavyweight',
    },
    'boxing': {
        105: 'Minimumweight', 108: 'Light Flyweight', 112: 'Flyweight',
        115: 'Super Flyweight', 118: 'Bantamweight', 122: 'Super Bantamweight',
        126: 'Featherweight', 130: 'Super Featherweight', 135: 'Lightweight',
        140: 'Super Lightweight', 147: 'Welterweight', 154: 'Super Welterweight',
        160: 'Middleweight', 168: 'Super Middleweight', 175: 'Light Heavyweight',
        200: 'Cruiserweight',
    },
}

# Regional MMA cards can use 165, 175, 195 or 225 as catchweights or as
# separate divisions. Require an explicit name. Boxing above cruiserweight
# also depends on the sanctioning body, and heavyweight has no upper limit.
_NAMED = {
    'mma': ('Super Lightweight', 'Super Welterweight', 'Super Middleweight',
            'Cruiserweight', 'Super Heavyweight'),
    'boxing': ('Atomweight', 'Bridgerweight', 'Heavyweight', 'Super Heavyweight'),
}
_NAMES = {
    sport: {spelling.casefold(): name
            for name in (*limits.values(), *_NAMED[sport])
            for spelling in (name, name.replace(' ', ''))}
    for sport, limits in _LIMITS.items()
}
_NAMES['boxing'].update({
    'strawweight': 'Minimumweight', 'mini flyweight': 'Minimumweight',
    'junior flyweight': 'Light Flyweight', 'junior bantamweight': 'Super Flyweight',
    'junior featherweight': 'Super Bantamweight', 'junior lightweight': 'Super Featherweight',
    'junior welterweight': 'Super Lightweight', 'light welterweight': 'Super Lightweight',
    'junior middleweight': 'Super Welterweight', 'light middleweight': 'Super Welterweight',
})


def division_for(sport, weight_class):
    """Return a canonical division or '' if the report does not establish one."""
    if not isinstance(sport, str) or not isinstance(weight_class, str):
        return ''
    sport = sport.strip().casefold()
    if sport not in _LIMITS:
        return ''
    value = ' '.join(weight_class.casefold().split())
    if limit := re.fullmatch(r'([1-9][0-9]{2})(?:\.0+)?[ -]?(?:lbs?\.?|pounds?)', value):
        return _LIMITS[sport].get(int(limit[1]), '')
    # Match the entire field. Never extract a class from a catchweight label,
    # a range, two conflicting classes, or a qualified or tentative report.
    value = re.sub(r' ?[-‐‑] ?', ' ', value)
    value = re.sub(r'^jr\.? ', 'junior ', value)
    return _NAMES[sport].get(value, '')
