# Documents for a new house in Romania

The Romanian names and offices behind the general list in `intake/documents.md`.

Which documents to collect before (and while) generating variants. Each house keeps its documents in `houses/<house>/input/`.

## Minimum — can't start without them

| Document | Where from | What we extract |
|---|---|---|
| **Land registry extract for information** (extras de carte funciară pentru informare), with the "Detalii liniare imobil" annex (plot drawing and point coordinates in Stereo 70) | the cadastre office (OCPI), online at epay.ancpi.ro or at the counter; free for the owner | exact plot outline, area, land-use categories (built yard / arable), registered buildings, neighbours |
| **Address and commune** | the owner | which PUG and which zonal guide apply |

## Recommended — without them we work with assumptions, marked as such

| Document | Where from | Why it matters |
|---|---|---|
| **Urbanism certificate** (certificat de urbanism) for building a house | the town hall (application form on its website or at the counter) | officially gives POT, CUT, height regime, setbacks and the required approvals; replaces all assumed values |
| **PUG and local regulation (RLU)** of the commune | the town hall website or urbanism office | the plot's zone and its rules, until the certificate arrives |
| **Cadastral file** (site and boundary plan from the registration) | the surveyor's file, OCPI | where the built-yard and agricultural parts are on the plot |
| **Photos** of the plot, the street and neighbouring houses close to the boundary | the owner | buildings at the boundary, shading, street character |
| **Zonal architecture guide**, if any (e.g. OAR rural guides) | OAR, the town hall | aesthetic recommendations; sometimes required by the urbanism certificate |

## Needed later, for the permit design (usually via the architect)

| Document | When | Note |
|---|---|---|
| **Topographic survey** with levels | before the final design | mandatory on sloping plots; shows buildings and networks exactly |
| **Geotechnical study** | before the structural design | decides foundation type and depth, hence its cost |
| **Utility approvals** (water, sewer, gas, electricity) | those required by the urbanism certificate | position of the connections |
| **Demolition permit** for buildings to be removed, then their **removal from the land registry** | before the building permit | otherwise they still count towards ground coverage |
| **Seismic zone** and snow load | structural design | Prahova is a high seismic zone — brick walls need reinforced concrete tie columns and ring beams |

## How they are used

1. With the **minimum documents** the plot can be drawn and the questions in `questions.yaml` asked.
2. For missing **recommended documents**, search online first (town hall website, neighbouring communes' PUGs). Values found go into `site.yaml › urban_rules` with `status: provisional` and their source.
3. When the **urbanism certificate** arrives, replace the provisional values and re-check the variants.
