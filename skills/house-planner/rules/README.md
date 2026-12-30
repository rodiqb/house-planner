# Rules and prices of a place

The code has no country in it. `house.yaml › rules` names the place, and each rule is read from the most local file that has it:

    houses/_rules/<place>/      the owner's project: write new places here, never into the skill's folder
    <skill>/rules/<place>/      what comes with the skill: only `ro` (Romania), as the worked example

A place is a country code, or a country and a region inside it: `rules: es/andalucia` looks in `es/andalucia`, then in `es`.

**What is not known is reported as "not checked", never filled in from another country.** Do not copy a number from `ro/` because the new place has none.

## Adding a place

Do it in one go when a house's place has no folder. It is done when every file below exists or its absence was told to the owner.

1. **Tell the owner** that this place is new, what will be looked up, and that a local professional has to confirm the result.
2. **Ask** what only they can know or get: the address, the plot's papers, what the local authority already told them, the currency, two or three shops they buy
   from. `intake/questions.yaml` has the questions.
3. **Search**, in this order: the official text (law, building code, planning portal), the authority's own summary, a professional body. Blogs and shops only help to
   find the official text. Search in the language of the place, with its own words for these things. Ask before downloading files.
   - **Is it still in force?** Look for later repeals and check the authority's own page. The newest text found is not always the valid one: in Valencia (Spain) a decree
     of 2023 replaced the housing standard of 2009, then a law of 2025 repealed it and the standard of 2009 applies again.
   - An official page that looks empty may need a real browser. Tables are often pictures: look at them, or ask the owner to read them out.
4. **Write** `houses/_rules/<place>/<file>.yaml` from `rules/_template/`. Each file keeps its `source`: act and article, address, date read, `status`
   (`official`, `secondary`, `assumed`). Units are metric: convert, and note the original figure.
5. **Leave out what was not found.** In `housing.yaml`, `boundaries.yaml` and `stairs.yaml` single values may be missing; the others are used only when complete.
   - The most local file is used alone, not merged: a region's `stairs.yaml` has to repeat the country's values that still apply.
6. **Ask the owner about the gaps,** one at a time, and suggest who can answer: the local planning office, an architect, the notary.
7. **Show a short table** of what was found, with sources and what is still "not checked", before generating variants.

| File | What it holds | Without it |
|---|---|---|
| `region.yaml` | name, currency, where plot coordinates come from, the place's own words | English general terms |
| `housing.yaml` | least areas by number of people, clear height, corridors, sanitary rooms | those checks are listed as not checked |
| `boundaries.yaml` | distances to neighbours, windows towards them | the setbacks have to be in the plot's `site.yaml` |
| `stairs.yaml`, `daylight.yaml` | steps, widths, headroom; window to floor ratio | not checked |
| `structure.yaml` | early good practice against local earthquakes, wind, snow | not checked: ask the engineer sooner |
| `costs.yaml` | unit prices by element, for comparing variants | drawings and checks work, no costs; with only `range_per_m2`, a rough total |
| `materials.yaml` | shop prices and day rates for the detailed bill | estimate by stage only |

Rules of one plot (setbacks, coverage, heights) belong to the plot's `site.yaml`, with the paper they come from. Rules of a town go to `<country>/<town>/`, so that the
next house there finds them.

## Prices

1. **Currency:** ask. If houses are quoted in one currency and shops sell in another, `costs.yaml` takes the first, `materials.yaml` the second with the exchange rate and
   its date.
2. **Elements, `costs.yaml`:** look for this year's published ranges per m² by stage and for element prices (roof, facade, windows). Take the middle, write the range
   and the source. If only a price per m² is published, fill in `range_per_m2` (turnkey, tax included): it gives a rough total, not a comparison. Check the sum: a plain house has to land inside the published total per m². If it does not, say so instead of adjusting one price in silence.
3. **Shops, `materials.yaml`:** the owner's two or three shops, their online prices with tax, page and date. A marked estimate is better than a gap.
4. **Labour:** search for day rates or prices per m² not older than about a year, from at least two sources; else ask the owner's builder. Mark which of the two it is.
5. **Say how good it is:** how many prices come from shops, how many are estimates. These figures compare variants; they are not a quote.
6. The detailed bill knows two ways of building: blocks with concrete tie columns and ring beams, and a timber frame. If people build otherwise there, leave
   `materials.yaml` out. Copy the structure of `ro/materials.yaml`, not its numbers.
