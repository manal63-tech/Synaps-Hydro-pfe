"""Fuzzy agronomic logic.

Pure functions (no ML, no I/O) implementing the fuzzy membership functions,
the growth-stage-aware TDS / pH limits and the fuzzy controllers used to
diagnose the nutrient solution.
"""


def trapezoid(x, a, b, c, d):
    if x < a or x > d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if a <= x < b:
        if b == a:
            return 1.0
        return (x - a) / (b - a)
    if c < x <= d:
        if d == c:
            return 1.0
        return (d - x) / (d - c)
    return 0.0


def triangle(x, a, b, c):
    if x <= a or x >= c:
        return 0.0
    if x == b:
        return 1.0
    if a < x < b:
        return (x - a) / (b - a)
    if b < x < c:
        return (c - x) / (c - b)
    return 0.0


def growth_stage_membership(day):
    vegetative = trapezoid(day, 1, 1, 12, 16)
    active = triangle(day, 12, 18, 24)
    mature = trapezoid(day, 20, 24, 48, 48)

    total = vegetative + active + mature

    if total == 0:
        return {
            "vegetative": 0.0,
            "active": 0.0,
            "mature": 1.0
        }

    return {
        "vegetative": vegetative / total,
        "active": active / total,
        "mature": mature / total
    }


def fuzzy_tds_limits(day):
    memberships = growth_stage_membership(day)

    tds_min = (
        memberships["vegetative"] * 400 +
        memberships["active"] * 500 +
        memberships["mature"] * 700
    )

    tds_max = (
        memberships["vegetative"] * 500 +
        memberships["active"] * 700 +
        memberships["mature"] * 840
    )

    return tds_min, tds_max


def tds_band_error(tds, day):
    tds_min, tds_max = fuzzy_tds_limits(day)

    if tds < tds_min:
        return tds - tds_min
    if tds > tds_max:
        return tds - tds_max
    return 0.0


def fuzzy_ph_limits(day):
    memberships = growth_stage_membership(day)

    ph_min = 5.5
    ph_max = (
        memberships["vegetative"] * 6.0 +
        memberships["active"] * 6.2 +
        memberships["mature"] * 6.5
    )

    return ph_min, ph_max


def ph_band_error(ph, day):
    ph_min, ph_max = fuzzy_ph_limits(day)

    if ph < ph_min:
        return ph - ph_min
    if ph > ph_max:
        return ph - ph_max
    return 0.0


def fuzzy_tds_controller(tds_error):
    low_big = trapezoid(tds_error, -500, -500, -180, -80)
    low_small = triangle(tds_error, -150, -60, 0)
    ok = triangle(tds_error, -70, 0, 70)
    high_small = triangle(tds_error, 0, 60, 150)
    high_big = trapezoid(tds_error, 80, 180, 500, 500)

    rules = {
        "add_strong": low_big,
        "add_light": low_small,
        "stable": ok,
        "reduce_light": high_small,
        "reduce_strong": high_big
    }

    output_values = {
        "add_strong": 80,
        "add_light": 35,
        "stable": 0,
        "reduce_light": -35,
        "reduce_strong": -80
    }

    numerator = 0.0
    denominator = 0.0

    for rule, activation in rules.items():
        numerator += activation * output_values[rule]
        denominator += activation

    if denominator == 0:
        return 0.0

    return numerator / denominator


def fuzzy_ph_controller(ph_error):
    if ph_error == 0:
        return 0.0

    if ph_error > 0:
        if ph_error < 0.1:
            return -20.0
        if ph_error < 0.3:
            return -40.0
        return -80.0

    if ph_error < 0:
        if ph_error > -0.1:
            return 20.0
        if ph_error > -0.3:
            return 40.0
        return 80.0

    return 0.0


def fuzzy_agronomic_decision(row):
    day = row["Growth Days"]
    tds = row["TDS Value (ppm)"]
    ph = row["pH Level"]

    tds_min, tds_max = fuzzy_tds_limits(day)
    ph_min, ph_max = fuzzy_ph_limits(day)

    tds_error = tds_band_error(tds, day)
    ph_error = ph_band_error(ph, day)

    nutrient_action = fuzzy_tds_controller(tds_error)
    ph_action = fuzzy_ph_controller(ph_error)

    if abs(nutrient_action) < 20 and abs(ph_action) < 20:
        diagnosis = "Healthy"
    elif abs(ph_action) > abs(nutrient_action):
        diagnosis = "Lower pH" if ph_action < 0 else "Increase pH"
    else:
        diagnosis = "Add Nutrients" if nutrient_action > 0 else "Reduce Nutrients"

    return {
        "diagnosis": diagnosis,
        "tds_min": round(float(tds_min), 2),
        "tds_max": round(float(tds_max), 2),
        "ph_min": round(float(ph_min), 2),
        "ph_max": round(float(ph_max), 2),
        "tds_error": round(float(tds_error), 2),
        "ph_error": round(float(ph_error), 2),
        "nutrient_action": round(float(nutrient_action), 2),
        "ph_action": round(float(ph_action), 2)
    }
