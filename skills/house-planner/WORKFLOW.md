# Working loop, documentation and export

Read this after SKILL.md when a house already has variants and the owner iterates on them. Everything here is generic;
the decisions of one house live in that house's `DECISIONS.md`.

## One round with the owner

1. **Ask before big changes.** 2–4 crisp questions (with the agent's question tool, if it has one) with a recommended option first and an ASCII
   sketch in the option preview. Confirm sides before editing: house coordinates have x towards the east side and y
   towards the back, the street at y = 0 ("N" in the code is the street side, not true north).
2. **Keep what the owner liked.** Before changing a model they liked, copy its YAML, `_ground.svg`, page and deviz to
   `plans/history/<ID>_<what-it-was>_<date>/`. To keep a model unchanged, freeze it (below).
3. **Change the generator, never the generated YAML.** Parametric builders live in `houses/<house>/variants/_*.py`;
   new behaviour goes behind a keyword option passed through the variant's tuple (e.g. `WIDE` entries end with a dict
   of options). Gate every change so frozen variants would come out byte-identical if regenerated; check with a diff.
   When patching a generator, scope replacements to the right builder function and assert each one matches once.
4. **Run and look.** generator → `generate.py` → `catalog.py`. Then look at the drawing yourself: crop the SVG by
   rewriting its viewBox and render it with `qlmanage -t -s 1400 -o <dir> <file.svg>` (macOS), then read the PNG.
   Check labels, overlaps, door swings, fittings against walls, chairs round tables. Plan scale: 46 px per metre.
5. **Read the checks** from the variant page (rows with status `NO` / `check`; `NU` / `atenție` in Romanian; `not checked` = no rule known) and compare with the previous version.
6. **Publish only what changed**, save notes and memory, answer with a small table (area, cost, key rooms) and the
   caveats in plain words.

## Commands (from the folder that holds `houses/`)

    python houses/<house>/variants/_lshape_layout.py              # write the variants' YAML (skips frozen ones)
    python <skill>/scripts/generate.py houses/<house> --lang en   # place, check, cost, draw, report
    python <skill>/scripts/catalog.py houses/<house>         # catalog page + plans/index.html, from the house's catalog.yaml
    python <skill>/scripts/envelope.py houses/<house> <ID> --lengths 13:16:0.5 --front-depths 7   # largest body that fits
    python <skill>/scripts/back_yard.py houses/<house> <ID>  # free yard behind the porch
    python <skill>/scripts/freeze.py houses/<house> freeze|unfreeze|list [ID] [--note "..."]
    python <skill>/scripts/export.py houses/<house> <ID>     # export package for builder and architect

## Concepts that paid off

- **Rooms**: `rect` plus optional `extra` rectangles (an L-shaped room; draw it as one outline). Two rooms whose
  rectangles touch have no wall between them in the drawing — only halls and corridors may touch (`wall_checks`).
- **Openings**: exterior ones by `side`, `at`, `inset` (`swing: out` for a door opening onto a porch); interior ones
  by `center`, `axis`, `swing` (N S E W) and `hinge` (`lo` / `hi`). The swing is drawing only, so check it by eye.
- **house.yaml keys used by the skill**: `shortlist: {ID: why}` (variants to go through with builder and architect),
  `export_notes: {all: [...], ID: [...]}` (lines for the export cover, owner's language), `fireplace.clear_m`
  (no furniture that close to a stove), `sanitary.washer_niche_m` / `washer_front_m`, `placement.<direction>_clear_m`.
- **Caches** (`plans/.cache`): results keyed on the skill's code + rules + site/house YAML + the variant YAML; the slow
  placement and car runs keyed on the variant's shape only. Frozen variants always reuse the slow part.
- **Freezing** = a top-level `frozen: {date, note}` key in the YAML. Generators skip such files
  (`variants/_frozen.py`, template in `templates/variants/`). `freeze.py freeze` also snapshots YAML, drawings, page,
  deviz lines (CSV) and the day's prices to `plans/frozen/<ID>_<date>/`; `unfreeze` regenerates and diffs.
- **Plans**: room labels show name, area and dimensions with the largest font that fits, in the room's largest free
  rectangle (furniture, chairs, door sweeps, hatch, chimney avoided; turned −90° when much larger); the porch too.
  Axes 1, 2, 3 / A, B, C on the exterior wall centre lines; the distance street face → entrance. Keep this plan
  uncluttered; dimensions go to the separate dimensioned plan.
- **Documentation for shortlisted variants** (written by `generate.py`): `<ID>_ground_cotat.svg` (render_level
  mode="dims": three rows of exterior dimensions in cm — openings, walls and rooms, total — chains through the rooms,
  opening codes F/U/UI with width/height and sill, ±0,00 in each room, ground level at the entrance),
  `<ID>_ground.dxf` (AutoCAD R12 written by hand in `dxf.py`: 1 unit = 1 cm, street at the top, cp1250, layer
  names in Romanian or English), `<ID>_tamplarie.html` / `.csv` (joinery schedule). Shared geometry: `houseplan/plan_model.py`.
- **Export**: `export.py` copies the model's page and every file it shows, the documentation and a `README.txt` (`CITESTE.txt` in Romanian)
  into `exports/<ID>_<date>/` with a cover `index.html` (key figures, a gallery of the views first, rooms, documents,
  notes from `export_notes` and from the model's warnings) and zips it. `index.page.html` is the cover for publishing.

- **Timber frame instead of masonry**: `deviz.bill(v, system="timber", foundation="pads"|"strip")` and
  `scripts/deviz_lemn.py houses/<house> <ID>` (three detailed bills side by side). Timber prices, recipes and labour
  norms are in `rules/ro/materials.yaml › timber / norms`; framing is 2–3× faster than masonry (norms set so).

## Publishing on claude.ai (only with Claude)

- The catalog (`plans/catalog.page.html`, root `plans/`) and the report (`plans/variants.page.html`) are artifacts;
  republish the same path with only the changed files (files not sent are kept).
- An export cover is published as its own artifact (root = the export folder). Artifacts are private: the owner
  shares them from the page's Share menu. Downloads are blocked inside artifacts, so the DXF is named, not linked,
  and handed over in the ZIP.

## Technical gotchas

- The venv runs Python 3.9: no nested f-strings with the same quote character; `Path.write_text` has no `newline=`
  (use `open(..., newline="\r\n")`); no `match`.
- A text replacement that matches more than once hits the wrong builder: assert counts.
- `ezdxf` is not installed (and downloading needs the owner's yes): the DXF writer is self-contained.
- macOS Preview cannot open DXF; free viewers: QCAD Community Edition, LibreCAD, FreeCAD, Autodesk Viewer (online).

## Design lessons that carry over

- **Sanitary rooms**: the legal minimum, where there is one (Romania: 6.5 m² for 4 people, WC included), caps how small they get —
  narrowing a bathroom only moves area around. A long, narrow bathroom (1.20 m, WC facing across, 0.90 × 1.20 walk-in
  shower at the end) under a WC of the same depth keeps the transverse walls in line and gives the living room more.
- **Doors**: bathrooms and WC open onto the hall (tiles), not the living room. In a 1.20 m hall, sanitary doors
  open inwards (outwards they block the hall and the door opposite).
- **Stove**: nothing within 1 m; seats off the main walking line; chimney near the ridge (short stack). Measure the
  ridge of the wing the chimney is in, not the middle of the house.
- **Kitchen**: hob and hood on an exterior wall (exhaust through it), sink and dishwasher together, watch the work
  triangle when the fridge moves; a table against the wall with stools fits where a free table does not.
- **Envelope before rooms**: `envelope.py` gives the widest rectangle and L for each length, with €/m². On a narrow plot that tapers,
  a simple L gave ~8 m² more than a rectangle of the same length for ~5% more money, so it was cheaper per m². Added m² cost far less than the
  average (≈650–680 €/m² against ≈1,000), because walls, roof and services grow little.
- **A clear strip needs a margin**: a strip of exactly the wanted width passes on paper, but the car may not turn into it, and setting out on
  site has a tolerance. Run the car simulation (`--car`) and keep a few centimetres. Measure the strip as the shortest distance, steps included.
- **Complications cost**: recessed entrances, niches and extra valleys were drawn, priced and dropped. Try the plain version first.
- **Doors**: entrance and bedrooms open inwards; a kitchen door to a porch outwards, against a blank wall; sanitary doors outwards only if the hall stays
  passable. Check each open leaf against the door opposite. A wide ordinary glazed door plus a fixed window from ~1.00 m (a table stands in front) is
  cheaper and tighter than a sliding door in a cold winter.
- **Gas, flue, hood and condensate on one exterior wall**, where the gas arrives, away from corners and beams that must not be cut; sink and dishwasher on
  an inner wall.
- **Porch and terrace roof**: ask early whether the main roof may come down over the porch or a separate canopy is fine; owners feel strongly about it, and it
  shows only in the side views. Look at all four facades before reporting.
- **Rooms without a window** (a blind wall towards a neighbour): mechanical ventilation, noted on the export for the designers.
- **Selling the house**, or choosing between good variants: [market_review.md](market_review.md).
- **Owners zoom in**: write sizes and areas big; separate drawings for dimensions; a picture first on any cover.
