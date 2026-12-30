# Drawings and prints

- `scripts/houseplan/paper.py` draws at an exact scale on A4. Topic drawings import the house's `plan.py`, fade it (a group at 0.3 opacity) and draw over it.
- **One drawing with everything,** a page per floor: cold, hot, each radiator circuit, floor loops, drains, air. A colour and a line style for each, water
  as people expect it (blue, red). The thin loops go under, the pipes over them, crossings circled. Then the loops alone, with lengths, and a page for each reserve.
- Keep the routes as data (lists of points by variant name) in the topic's script. The drawing, the lengths and the notes take them from there, so that changing
  the chosen variant is changing one name.
- Route pipes in the order in which they leave the boiler; if two lines must cross, try the other order first. Some crossings cannot be avoided: say so.
- **Look at every page before sending it:** labels over lines, a radiator behind a door, a WC on a shower. Render the HTML with headless Chrome to a PNG and
  zoom into the parts that changed. Do not promise what a drawing will show before drawing it.
- Text at least 2.8 mm on paper. Black and white prints: grey plan, different dashes. On a screen: colour.
- **PDF:** `scripts/print_pdf.py` (needs Chrome) also makes a `_print.pdf` of images. Some viewers show an empty page when a file changed while it was open: close it
  and open it again, or use the `_print` one. Print at 100%.
- **For the site:** `scripts/checklist.py` prints the open points with a box and room for the answer, grouped by who answers: measure, builder, service or gas
  company, decide; then what is already settled and the builder has to know. Explain each in plain words: "cabinet" for a manifold's metal box was taken for furniture.
- A 3D or BIM model is rarely what the owner needs at this stage; offer it only if a question cannot be answered on the plan.
