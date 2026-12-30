# Documents for a new house

What to collect before (and while) generating variants. Each house keeps its documents in `houses/<house>/input/`. The names differ by country: use the
place's own (`rules/<place>/documents.md` if there is one, such as [Romania's](../rules/ro/documents.md)), or find them while adding the place (`rules/README.md`).

## Minimum: can't start without them

| Document | Usually from | What we take from it |
|---|---|---|
| **Plot plan with coordinates or all the side lengths and angles** | the land registry or cadastre, a surveyor | outline, area, registered buildings, neighbours |
| **Address and local authority** | the owner | whose rules apply |

## Recommended: without them we work with assumptions, marked as such

| Document | Usually from | Why it matters |
|---|---|---|
| **The authority's written answer on what may be built** (planning certificate, zoning letter, pre-application advice) | the planning office | replaces every assumed value |
| **Local plan and its regulation** | the authority's website | zone, coverage, floor area ratio, heights, setbacks |
| **Photos** of the plot, the street and houses near the boundary | the owner | shading, street character |
| **Local design guide,** if any | the authority, the architects' body | mandatory or advice: ask which |

## Needed later, for the permit design (through the architect)

Topographic survey with levels, soil study, seismic, wind and snow data, utility approvals, demolition papers. What is mandatory differs: ask the architect.

## How they are used

1. With the minimum documents the plot can be drawn and the questions in `questions.yaml` asked.
2. For the others, search the authority's website first. Values found go into `site.yaml › urban_rules`, with `status: provisional` and their source.
3. When the authority's written answer arrives, replace the provisional values and check the variants again.
