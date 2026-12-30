# Heat loss, radiators, boiler

Values to start from: `rules/installations/heating.yaml`. Calculation: `scripts/houseplan/heatloss.py`, pipes: `pipes.py` next to it.

## Heat loss

- Room by room, from the plan's geometry. Ask first: what is insulated and with how much, what is above, below and behind every room (heated, closed
  garage, attic, neighbour, ground), the windows.
- Rooms open to each other without a door are one space: what one radiator gives beyond its room's need reaches the other.
- An uninsulated wall or a floor above a garage shows at once in W/m². Compare the cost of insulating it with that of bigger radiators.
- Sun on a wall does not make radiators smaller: they are sized for a night. It shows only in the bill.

## Water temperature and radiators

- **70/55 or 55/45** = the temperatures leaving and returning on the coldest day. At 55/45 radiators are ~1.6 times larger and a condensing boiler
  condenses all winter. With an outdoor sensor the water is cooler on milder days in both cases, so the saving is a few percent. Radiators sized for
  55/45 can still get hotter water on the worst days; the opposite does not work.
- One difficult room should not decide the temperature for the whole house: give that room more radiator.
- Three ordinary radiators often cost less than two deep ones, and spread the heat better.
- Thermostatic valves hold a room within 1-2 °C; they close when the room is warm enough, so an oversized radiator does not overheat it. Leave one
  radiator (a towel rail) without a head, or fit a bypass, so that the pump never works against closed valves.
- Under a window it keeps the cold draught off. Check the sill height above the **finished** floor, door swings, furniture and the valves' side.
- A house used part of the time: 10-12 °C while empty, not under 8-10 (condensation, mould); a thermostat that can be set from afar; weather
  compensation. Radiators warm the house in hours, a heated floor in about a day.

## Boiler against the drawing

Do this with the installation manual of the exact model, before buying:

| Check | Against |
|---|---|
| Output, highest and **lowest** | heat loss + 10%; a low minimum means fewer starts in spring and autumn |
| Hot water, l/min at the real warming (~30 °C in winter) | showers at the same time × 8-9; is a flow restrictor fitted at the factory? |
| Pump curve | flow (`pipes.heating_flow`) and loss of the longest circuit, valves and filters included |
| Expansion vessel, litres of water allowed | `pipes.expansion_vessel` |
| **Schemes covered by the warranty** | radiators + underfloor heating together: with a hydraulic separator or not? |
| Flue: longest length, what a bend counts | the real route to the outside, distances to windows and corners |
| Clearances | the niche, and the width of its opening for bringing it in |
| What the warranty asks for | magnetic filter, softening filter, washing the pipes, no antifreeze, no check valve on its cold water |

- With a tank or without: the instant one is cheaper and smaller; two showers at once are its limit. A small built-in tank mostly gives hot water at once
  and a steady temperature.
- Service: look for authorised firms close by on the makers' own lists before choosing the brand.
- Condensate: plastic pipe with a fall and a trap to a drain, never copper; laid before the screed. Also ask whether the gas meter is large enough.

## Pipes

- Copper 15 for a circuit of a few radiators (~250 l/h), 18 or 22 for the riser. No galvanised steel next to copper.
- Along the walls at floor level, or in the floor's insulation layer, insulated, with no joints there. Never across a doorway on the surface,
  nor through concrete columns: go round them.
- **Emptying:** two valves and a drain cock per circuit, together, near a drain. Upper floors empty by themselves when the vents are open; pipes in a
  ground floor and underfloor loops are blown out with air.
