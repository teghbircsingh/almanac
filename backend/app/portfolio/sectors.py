"""Plain sector names for the SEC's industry codes.

The groups are Almanac's own. The well-known sector lists used by index companies are licensed, so
a few companies land elsewhere here: the SEC files Alphabet under computer services, for example.
"""

TECH, MEDIA, HEALTH = "Technology", "Communication and media", "Health care"
MONEY, PROPERTY, ENERGY, POWER = "Finance", "Property", "Energy", "Utilities"
WORK, STUFF = "Industry, transport and services", "Materials"
GOODS, SHOPS = "Consumer goods and vehicles", "Retail, restaurants and leisure"

# (first code, last code, sector). The first match wins, so exceptions stand before their range.
CODES = (
    (100, 999, GOODS), (1000, 1199, STUFF), (1200, 1399, ENERGY), (1400, 1499, STUFF),
    (1500, 1799, WORK), (2000, 2399, GOODS), (2400, 2499, STUFF), (2500, 2599, GOODS),
    (2600, 2699, STUFF), (2700, 2799, MEDIA), (2830, 2836, HEALTH), (2840, 2844, GOODS),
    (2800, 2899, STUFF), (2900, 2999, ENERGY), (3021, 3021, GOODS), (3000, 3099, STUFF),
    (3100, 3199, GOODS), (3200, 3399, STUFF), (3533, 3533, ENERGY), (3559, 3559, TECH),
    (3570, 3579, TECH), (3400, 3629, WORK), (3630, 3659, GOODS), (3660, 3679, TECH),
    (3680, 3699, WORK), (3700, 3719, GOODS), (3750, 3751, GOODS), (3720, 3819, WORK),
    (3826, 3826, HEALTH), (3820, 3829, TECH), (3840, 3859, HEALTH), (3860, 3869, TECH),
    (3870, 3999, GOODS), (4600, 4699, ENERGY), (4000, 4799, WORK), (4800, 4899, MEDIA),
    (4922, 4923, ENERGY), (4950, 4959, WORK), (4900, 4999, POWER), (5045, 5045, TECH),
    (5047, 5047, HEALTH), (5065, 5065, TECH), (5122, 5122, HEALTH), (5140, 5149, GOODS),
    (5171, 5172, ENERGY), (5000, 5199, WORK), (5200, 5999, SHOPS), (6324, 6324, HEALTH),
    (6500, 6599, PROPERTY), (6798, 6798, PROPERTY), (6000, 6799, MONEY), (7000, 7099, SHOPS),
    (7310, 7319, MEDIA), (7370, 7379, TECH), (7200, 7699, WORK), (7800, 7899, MEDIA),
    (7900, 7999, SHOPS), (8000, 8099, HEALTH), (8731, 8731, HEALTH), (8100, 8999, WORK),
)  # fmt: skip
SECTORS = tuple(dict.fromkeys(name for *_, name in CODES))


def sector(sic_code: str | None) -> str | None:
    if not sic_code or not sic_code.isdigit():
        return None
    code = int(sic_code)
    return next((name for low, high, name in CODES if low <= code <= high), None)
