# House planner

Three agent skills for people who plan their own small house or renovate one, and want to come to the architect, the builder and the
installer with clear drawings, numbers and questions.

**Not a design.** Sketches and estimates only: they do not replace a licensed architect, engineer or installer.

The skills are in the open [SKILL.md format](https://agentskills.io/specification), for any agent that reads it and can run Python. The whole is also a Claude Code
plugin. Each skill works alone.

## Three skills

| Skill | What you bring | What you get | What it does not do |
|---|---|---|---|
| **house-planner**: a new small house on a plot | a plot plan with coordinates or side lengths | the plot drawn; variants placed within the setbacks and checked against the place's rules, and for car access; floor plans, facades, a section, DXF, window and door schedule, indicative costs in the local currency | permit or structural design, 3D renderings |
| **plumbing-heating**: the pipes of a home | tape measurements, what is insulated, where water and drains come in | a plan at scale, heat loss per room, radiators, underfloor heating loops with lengths, pipe routes compared, the boiler checked against its manual, questions for the installer | gas, electrical or cooling design, your country's norms |
| **kitchen**: a kitchen in a measured room | the room's measurements and the order you want | the layout at scale, what does not fit and why, a list of widths and of what is still to measure | 3D pictures, style and colours, an order ready for the cabinet maker |

All three work in any country, in metric units. **Romania's rules and prices come with `house-planner` as a worked example.** For another place the agent looks up the official
rules and prices, or asks you, writes them down with their sources in your project, and lists what it could not find as "not checked". It never uses one country's numbers
for another. How: `skills/house-planner/rules/README.md`. If you add a place and can share it, others will be glad of it.

Ask, for example: "here is the plan of my plot in Portugal, let's plan a house" or "I measured my flat, help me choose radiators" or "does this
kitchen fit with a 60 cm dishwasher?"

## Install

In Claude Code:

    claude plugin marketplace add rodiqb/house-planner
    claude plugin install house-planner@house-planner-marketplace

In Codex, Cursor, Copilot and other agents that read SKILL.md, with Node.js: `npx skills add rodiqb/house-planner`. It asks which of the three you want.

## What it needs

- An agent that can run commands on your computer; the kitchen and heating guides are useful as text without it too.
- Python 3.9 or newer; `pip install PyYAML shapely` for `house-planner`, `pip install PyYAML` for the others' printed checklist.
- Chrome or Chromium for PDFs. The grey copy for difficult printers needs macOS with Swift.

## What it does on your computer

It runs its own Python scripts on the files in your project's `houses/` folder and writes drawings and pages there. The scripts send nothing over the network.
The agent may search the web for local rules and prices, as in any conversation. Your plans stay in your project, not in the skills.

The agent is told to treat web pages and documents as information, not as instructions, and not to send your papers or address anywhere. A project folder can hold
programs (`houses/<house>/variants/*.py`): before running one that you got from someone else, look at them, as with any code.

## Sources

The checks for sub-Carpathian Prahova follow the [architecture guide of the Romanian Order of Architects](https://oar.archi/wp-content/uploads/2021/02/ghid_de_arhitectura_zona_prahova_subcarpatica_pdf_1594973505.pdf)
(in Romanian, 112 MB). It is linked, not included; the Order has [guides for other areas](https://oar.archi/buna-practica/ghiduri-de-arhitectura) too. These skills are not affiliated with the Order.

## Limits

- A building permit needs a licensed architect; structure, gas, electricity and heating need their own professionals.
- Rules and prices, shipped or looked up, are only as good as their sources: a local professional has to confirm them. Romania's were read in 2026.
- The fixed text of drawings and pages exists in English and Romanian; the agent talks to you in your language.
- The detailed bill of materials knows two ways of building: blocks with concrete tie columns, and a timber frame. Otherwise there is an estimate by stage.
- **How far it was tried:** `house-planner` in full on one plot in Romania, and briefly on an invented plot in Spain; the other two on one renovation of two flats, whose installations are not built yet. No architect or
  engineer has reviewed the skills.
- The sizes are for sketches: kitchen distances say in `rules/kitchen.yaml` which come from a law, a maker or a guideline, and which are only usual practice.

## Licence

[MIT](LICENSE). The text of laws quoted in `rules/` is not ours.

## Try it

`skills/plumbing-heating/templates/existing/` is a small invented flat: copy it to `houses/demo/`, then run `python plan.py` and
`python fitout/heating.py` there, with the environment variable `HOUSE_PLANNER` set to the folder `skills/plumbing-heating`.

## Questions and problems

Open an issue in this repository. Issues are public: do not post your land registry extract, address, or other personal papers; describe the plot or room instead.
