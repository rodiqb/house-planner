"""Water in pipes: pressure lost, waiting for hot water, and whether a boiler's pump and expansion vessel suit the installation.
Estimates for choosing diameters and comparing routes; the installer checks them.
"""
import math

# mm inside, by material and outside diameter
BORE = {"ppr": {20: 14.4, 25: 18.0, 32: 23.2},      # PPR with fibre, SDR 7.4
        "copper": {12: 10, 15: 13, 18: 16, 22: 20},  # 1 mm wall
        "pex": {16: 12, 20: 16}}                     # 2 mm wall


def litres_per_metre(bore):
    return math.pi * (bore / 20) ** 2 / 10


def drop(m, lpm, bore, extra=1.4, viscosity=0.8e-6):
    """Pressure lost (bar) and speed (m/s) in m metres at lpm litres per minute; `extra` = 40% more for elbows, tees and valves.
    Viscosity: 0.8e-6 for tap water, 0.5e-6 for heating water at ~55 °C. Keep the speed under ~1 m/s in heating, ~2 in tap water."""
    d = bore / 1000
    v = lpm / 60000 / (math.pi * d * d / 4)
    f = 0.316 / (v * d / viscosity) ** 0.25
    return extra * f * m / d * 1000 * v * v / 2 / 1e5, v


def wait_seconds(runs, lpm=8):
    """Seconds until hot water arrives: the cold water standing in the pipe. runs = [(metres, bore in mm), ...]. The boiler's own start
    (some seconds more, without a tank) is not in it."""
    return sum(m * litres_per_metre(bore) for m, bore in runs) / lpm * 60


def heating_flow(watts, t_flow, t_return):
    """Litres per minute that carry `watts` between two temperatures."""
    return watts / 1.163 / (t_flow - t_return) / 60


def expansion_vessel(radiator_l, floor_l, vessel_l, fill_bar=1.2, precharge_bar=1.0, max_bar=2.5):
    """(litres the water grows, litres the vessel can take) for a sealed heating circuit, radiators at up to ~70 °C and floor at ~35.
    The second has to be larger; else an extra vessel is needed."""
    grows = 0.02 * radiator_l + 0.005 * floor_l
    p = precharge_bar + 1
    return grows, vessel_l * (p / (fill_bar + 1) - p / (max_bar + 1))
