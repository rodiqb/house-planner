# From tape measurements to a plan

## The measuring sheet

1. Draw a rough plan from the owner's sketches. It only has to show which wall is which.
2. Give every measurement a code by room (A1, A2, B1...), and every window and door its own (F1, U1). The codes stay the same in all the
   files, drawings and lists from then on.
3. Print one floor per A4 page, as large as it fits, in grey, without a legend. The owner corrects it with a coloured pen, writes the values
   next to the codes and sends a scan or a photo.
4. Ask for chains, not only totals: wall, window, wall. A chain and a total check each other.

What to ask for from the start, because it is needed later and means another visit if it is missing:

- window sills and heights, **and from which floor they are measured**: the old one, or the finished one with the new layers;
- the room left for the floor's layers, finish included; the clear height after it;
- wall thicknesses, measured in the openings; what each wall is made of; where the concrete columns and beams are;
- free width beside windows and doors, where a radiator should go;
- drains and water: distance from two walls, height, diameter;
- niches and pantries: width inside **and** of their opening, depth.

## Reading the answers

- Handwriting is read wrong: 1 and 7, 5 and 3, a 15 that looks like 115. Zoom in, check every value against its chain, and list the
  doubtful ones for the owner instead of choosing silently.
- Correct at once when the owner corrects themself; the second value counts.
- Write in `measurements.md`: the code, the value, what it is, who said it and when, and marks for *derived* and *unsure*.

## Making it fit

- Totals and the sum of the pieces differ by 1-2 cm: normal. Take the version that keeps the rooms rectangular.
- **More than ~5 cm missing is something not drawn:** a thick wall, a column, a slanted wall, a room made of two rectangles. Ask what stands there
  before spreading the difference over the walls.
- Compare the floors with each other (same outer walls, stair above stair) and with outside measures that are exact, such as the coordinates in the
  cadastral plan. An unexplained difference is written down, with the size.
- Assume wall thicknesses only where nothing was measured, all with one default, marked as assumed.
- Neither unmeasured parts nor guesses look like measured ones on the plan: use `~`, or a lighter grey.

## The plan

- `plan.py` holds only geometry, with names for the lines other drawings need (faces of walls, openings); start from
  `templates/existing/plan.py`. All later drawings import it, so a remeasured wall moves everywhere.
- Doors are drawn as the owner wants them, with the side they open to. Check each swing against furniture and radiators.
- Give the version number and the date on the sheet; the owner will have several prints.
