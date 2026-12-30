# Underfloor heating

Values: `rules/installations/heating.yaml` (underfloor). Output per room: `heatloss.floor_heating`; loops on the plan: `scripts/houseplan/loops.py`.

## The floor's height decides first

From the bottom: slab, damp-proof foil, insulation, foil, pipe in the screed, finish. Ask how much height there is **with the finish**. With 10 cm in all:
3 of PIR or XPS + 5.5 of screed with additive and fibres + 1.5 of finish. The slab has to be level, and the builder has to agree to so thin a screed.

## Loops

- One loop per room, more where a room needs over ~90 m. Each is one length of pipe with no joint in the floor. Count them **before** choosing the kit: its
  manifold has a fixed number of outlets.
- Draw them (`loops.rows`, `loops.pipe`): the drawing gives the length per loop and shows the crossings. Order by the larger of the drawn and the
  calculated length (area / spacing + feeds), plus waste.
- The hot end goes first to the outside wall and the window. With flow and return side by side the gain is small, but it costs nothing; show flow and
  return differently on the drawing, so that they are connected the right way round.
- **Furniture:** none under a tall fridge, a shower tray, the WC and built-in units that sit on the floor. A pair of pipes under kitchen units on legs keeps the
  wall behind them dry. Heat the whole bedroom: wardrobes move.
- Many feeds side by side make a warm strip and crowd a doorway. A light wall can be drilled at pipe level instead (a sleeve per pipe, no joint in it),
  after checking for a column or a beam at its foot.
- Bathrooms usually need a towel radiator too: little free floor, higher temperature.

## Manifold

- On a wall, in a cabinet, never in the floor; anywhere the pipes arrive easily, with nothing fixed in front. Compare places by **all** the pipe: feeds and
  the pipes from the boiler. A place farther from the rooms is often no longer in total.
- Check the cabinet's size with the space under it, where all the pipes come up: roughly 15-20 cm (estimate; ask the installer).
- On an outside wall: on it, not cut into it, with insulation behind.
- With radiators on the same boiler it needs a mixing group with its own pump.

## Buying

- A complete kit (pipe, manifold with flow meters, cabinet, mixing group, pump) usually beats the pieces. The same kit can cost less from the maker than from the
  shop. Cheap versions leave out the mixing group and the pump.
- Not in the kit: insulation, edge strip, screed with additive and fibres, thermostat, finish. Together they cost more than the kit.
