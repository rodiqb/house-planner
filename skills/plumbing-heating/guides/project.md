# Working on an existing home

Used by the skills `plumbing-heating` and `kitchen`.

**Not a design.** These are working sketches and estimates. Gas, structure, electricity and the final sizing belong to licensed people; say so
when handing something over, and mark every assumption as one until it is confirmed.

## Start

1. **Folder.** `houses/<house>/` in the owner's project, with `input/` (what the owner sends, dated, never edited) and the files of
   `templates/existing/`. The copied scripts look for the skill's modules in the folder named by the environment variable `HOUSE_PLANNER`: the one that
   holds `scripts/`.
2. **Survey and plan:** [survey.md](survey.md). Everything later takes its sizes from the plan. For one room, survey that room.
3. **Questions:** `intake/questions_existing.yaml`, one at a time, only those that the topic at hand needs.
4. One file per topic in `houses/<house>/fitout/`; drawings and prints as in [drawings.md](drawings.md).
5. **What is open** goes to `TO_CHECK.md`, and to its printed copy for the site (`scripts/checklist.py`).

## Rules

- **One home per fact.** Measured values in `measurements.md`, decisions with who and when in the topic's file, open points only in
  `TO_CHECK.md`. A settled point leaves the list. When a decision changes, search all the files for the old one: notes on other topics repeat it.
- **Calculated numbers are written by scripts** into marked blocks (`houseplan.heatloss.write_block`), so a new measurement updates them.
- **Routes for pipes, ducts and cables:** the shorter one wins. Other criteria (frost, access, crossings, doorways, ease of work) decide only
  when the difference in length is small. Give the length of every alternative, measured on the drawing, not guessed.
- **A question from the owner is often a design review** ("does the hot pipe go to the window first?", "won't it get mouldy there?"). Check it
  on the drawing before answering, and say plainly when it had not been checked.
- **Alternatives are kept, not deleted:** the chosen one on the main drawing, the others as pages marked as reserve, each with what would make
  it the better one.
- **Prices** carry the shop and the date; compare the same unit (per piece and per m² get mixed up easily). Take the owner's usual shops.
- **Cheaper:** list the cost by item, largest first. A few items make most of it; look for the ordinary, widely used solution there, and
  ask which comforts the owner would give up.
- **What the builder knows and has in stock** (copper, PPR, press fittings) decides between materials that would all do.
- **The maker's manual beats the brochure.** Before recommending a product, read its limits against the drawing. If the manual contradicts
  itself, keep to the stricter value and ask the maker's service.
