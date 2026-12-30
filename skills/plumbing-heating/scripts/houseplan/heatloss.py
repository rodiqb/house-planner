"""Heat loss of a room and what heats it: radiators and underfloor heating. Simplified EN 12831, for choosing sizes and comparing
options; the installer or a designer checks the result.

    room = Room("Bedroom", t_in=20, floor_m2=12.0, volume_m3=30.0, air_changes=0.5, t_out=-15)
    room.add("outside wall", 0.33, 8.4, orientation=1.05)        # U (W/m²K) × area (m²); 1.05 = facing north
    room.add("floor on the ground", FG1 * 0.35, 12.0, t_other=10)
    room.loss()                                                  # W
    panel(room.loss() * 1.1, factor(55, 45, 20))                 # the shortest standard radiator that covers it

The U-values, temperatures and air changes to start from are in rules/installations/heating.yaml.
"""
import math

FG1 = 1.45                 # EN 12831, simplified: floor on the ground = 1.45 × U_equivalent × A × (t_in − yearly mean outside)
AIR = 0.34                 # Wh/m³K

# Steel panel radiators at 75/65/20 °C (EN 442), W per metre of length at 600 mm of height. Generic; use the maker's table to buy.
PANEL_W_PER_M = {"11": 950, "21": 1300, "22": 1650, "33": 2350}
HEIGHT_FACTOR = {300: 0.55, 400: 0.71, 500: 0.86, 600: 1.0, 900: 1.38}

# Underfloor heating: W per m² and per kelvin between the mean water temperature and the room (EN 1264, 16 mm pipe under ~45 mm of
# screed), by covering and pipe spacing in mm. "wood" = laminate or engineered wood made for it (R ≈ 0.10 m²K/W)
FLOOR_K = {("tiles", 150): 6.5, ("tiles", 100): 7.2, ("wood", 150): 4.4, ("wood", 100): 4.8}
LOOP_MAX = 90              # m of 16 mm pipe per loop, so that the pump and the balancing stay easy


class Room:
    def __init__(self, name, t_in, floor_m2, volume_m3, air_changes, t_out):
        self.name, self.t_in, self.floor, self.volume = name, t_in, floor_m2, volume_m3
        self.n, self.t_out = air_changes, t_out
        self.parts = []    # (label, W)

    def add(self, label, u, area, b=1.0, t_other=None, orientation=1.0):
        """b: share of the outside temperature difference (unheated attic ~0.9, closed garage ~0.5); t_other: the temperature on the
        other side, when it is known; orientation: 1.05 for walls and windows that face north."""
        dt = (self.t_in - t_other) if t_other is not None else (self.t_in - self.t_out) * b
        self.parts.append((label, u * area * dt * orientation))

    def loss(self):
        vent = AIR * self.n * self.volume * (self.t_in - self.t_out)
        return sum(w for _, w in self.parts) + vent


def factor(t_flow, t_return, t_room, n=1.3):
    """Output of a radiator at other temperatures, relative to 75/65/20 (log-mean temperature difference)."""
    dtm = (t_flow - t_return) / math.log((t_flow - t_room) / (t_return - t_room))
    return (dtm / 49.83) ** n


def panel(need_w, f, min_len=400, max_len=3000, kind="22", h=600):
    """Shortest standard length (100 mm steps) that covers need_w: (name, W), or None if it does not fit."""
    per_mm = PANEL_W_PER_M[kind] * HEIGHT_FACTOR[h] / 1000 * f
    length = max(min_len, math.ceil(need_w / per_mm / 100) * 100)
    if length > max_len:
        return None
    return f"T{kind} {h}×{length}", round(per_mm * length)


def floor_heating(room, cover, free_m2, lead_m, flow=35, ret=30, r_down=0.03 / 0.022 + 0.5):
    """Underfloor heating of one room. free_m2: floor left without pipe; lead_m: one way from the manifold to the room, summed over the
    room's loops; r_down: insulation under the pipes plus slab and ground (m²K/W; here 3 cm of PIR)."""
    a = room.floor - free_m2
    dt = (flow - ret) / math.log((flow - room.t_in) / (ret - room.t_in))
    need = room.loss()
    spacing = next((s for s in (150, 100) if FLOOR_K[(cover, s)] * dt * a >= need), 100)
    most = FLOOR_K[(cover, spacing)] * dt * a
    pipe = a * 1000 / spacing + 2 * lead_m
    return dict(area=a, need=need, spacing=spacing, max=most, pipe=pipe, loops=math.ceil(pipe / LOOP_MAX),
                down=a * ((flow + ret) / 2 - room.t_in) / r_down)


def floor_surface(room, watts, area):
    """Temperature of the floor's surface when it gives `watts` (EN 1264; at most 29 °C in rooms, 33 °C in bathrooms)."""
    return room.t_in + (watts / area / 8.92) ** (1 / 1.1)


def write_block(doc, tag, body):
    """Put calculated text between <!-- tag:start --> and <!-- tag:end --> in a Markdown file, so that numbers have one source."""
    text = doc.read_text(encoding="utf-8")
    start, end = f"<!-- {tag}:start -->", f"<!-- {tag}:end -->"
    i, j = text.index(start) + len(start), text.index(end)
    doc.write_text(text[:i] + "\n" + body + "\n" + text[j:], encoding="utf-8")
