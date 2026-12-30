"""Detailed estimate (deviz) of one variant, as its own page: per stage (shell, grey, white, turnkey) lines with the
material quantity, the labour in person-days, unit prices for material and labour (in the shops' currency and in
that of costs.yaml, when they differ), and the values.
The shell is a bill of materials worked out from the drawings with the consumptions in the place's materials.yaml
(the roof split into timber from the sawmill and sheet metal from the factory); the other stages use the composite
rates of its costs.yaml, split into material and labour days. Winged bodies only (it uses their roof plan).
The recipe is a small house of blocks with concrete tie columns and ring beams, or a timber frame: where people build otherwise, leave
materials.yaml out and use the estimate by stage. Names are written in Romanian and turned into English by EN below."""
import html
import math
import re

from . import cost as CO
from . import region
from . import render_roof as RR
from .i18n import pick

STAGES = [("rosu", "La roșu"), ("gri", "La gri"), ("alb", "La alb"), ("cheie", "La cheie")]


def rules():
    return region.load("materials")


UNITS = {"day": "zi", "pour": "turnare", "pc": "buc.", "bag 40 kg": "sac 40 kg", "m³ timber": "m³ lemn",
         "share": "", "set": "set"}


# line names, groups and units in English, for every language but Romanian: (Romanian pattern, English)
EN = [
    (r"Fundații pe cuzineți", "Pad foundations"), (r"Fundații", "Foundations"), (r"Placa pe sol", "Ground slab"),
    (r"Pereți pe structură de lemn", "Timber-frame walls"), (r"Pereți", "Walls"), (r"Acoperiș — lemn \(de la gater\)", "Roof: timber (sawmill)"),
    (r"Acoperiș — tablă și tinichigerie \(de la fabrică\)", "Roof: sheet metal (factory)"), (r"Coș de fum", "Chimney"),
    (r"Închideri", "Windows and doors"), (r"Izolații", "Insulation"), (r"Instalații și tencuieli", "Installations and plaster"),
    (r"Prispă", "Porch"), (r"Finisaje", "Finishes"), (r"Pardoseli", "Floors"), (r"Tâmplărie interioară", "Interior doors"),
    (r"Instalații", "Installations"), (r"Organizare de șantier", "Site setup"), (r"Pardoseala de lemn pe cuzineți", "Timber floor on pads"),
    (r"Prispa: podea de lemn pe cuzineți", "Porch: timber deck on pads"),
    (r"Excavator cu operator \(săpătura pentru fundații\)", "Excavator with driver (foundation trenches)"),
    (r"Finisarea săpăturii \((.*)\) — manoperă", r"Finishing the trenches (\1), labour"), (r"Beton (C\S+) în fundații", r"Concrete \1, footings"),
    (r"Beton (C\S+) în soclu", r"Concrete \1, plinth"), (r"Oțel beton BST500 în soclu", "Reinforcing steel, plinth"),
    (r"Scânduri pentru cofrajul soclului \((.*) m², folosite de (\d+) ori\)", r"Boards for the plinth formwork (\1 m², used \2 times)"),
    (r"Hidroizolație pe soclu, sub pereți", "Damp-proof course under the walls"), (r"Pompă de beton \(fundații și soclu\)", "Concrete pump (footings, plinth)"),
    (r"Balast compactat, 20 cm \(casă și prispă\)", "Compacted gravel, 20 cm (house and porch)"), (r"Compactor \(închiriere\)", "Plate compactor (hire)"),
    (r"Polistiren extrudat 10 cm sub placă", "XPS 10 cm under the slab"), (r"Folie PE sub placă", "PE foil under the slab"),
    (r"Plasă sudată Ø6/150 \(casă și prispă\)", "Welded mesh Ø6/150 (house and porch)"),
    (r"Beton (C\S+) în placă, 10 cm \(casă și prispă\)", r"Concrete \1, slab of 10 cm (house and porch)"),
    (r"Beton (C\S+) în grinda de margine a prispei \(30 cm peste teren\)", r"Concrete \1, edge beam of the porch (30 cm above ground)"),
    (r"Oțel beton în grinda de margine a prispei", "Reinforcing steel, edge beam of the porch"), (r"Pompă de beton \(placa\)", "Concrete pump (slab)"),
    (r"Cărămidă Porotherm 25 N\+F, pereți exteriori \((.*)\)", r"Clay blocks 25 cm, exterior walls (\1)"),
    (r"Cărămidă Porotherm 25 N\+F, pereți interiori de rezistență \((.*)\)", r"Clay blocks 25 cm, bearing interior walls (\1)"),
    (r"Cărămidă Porotherm 11,5, compartimentări \((.*)\)", r"Clay blocks 11.5 cm, partitions (\1)"), (r"Mortar de zidărie \(saci de 40 kg\)", "Masonry mortar (40 kg bags)"),
    (r"Beton (C\S+) în stâlpișori \((\d+) buc\.\) și centuri \((.*)\)", r"Concrete \1, \2 tie columns and ring beams (\3)"),
    (r"Oțel beton BST500 în stâlpișori și centuri", "Reinforcing steel, tie columns and ring beams"),
    (r"Scânduri pentru cofraje \((.*) m², folosite de (\d+) ori\)", r"Formwork boards (\1 m², used \2 times)"), (r"Sârmă de legat", "Binding wire"),
    (r"Buiandrugi prefabricați Porotherm \(2 pe fiecare gol\)", "Prefabricated lintels (2 per opening)"), (r"Pompă de beton \(centuri\)", "Concrete pump (ring beams)"),
    (r"Cosoroabă (.*) cm pe centură \((.*)\)", r"Wall plate \1 cm (\2)"), (r"Căpriori (.*) cm la (.*) cm \((.*)\)", r"Rafters \1 cm every \2 cm (\3)"),
    (r"Coamă, muchii și dolie (.*) cm \((.*)\)", r"Ridge, hips and valleys \1 cm (\2)"), (r"Clești \(legături între căpriori\)", "Collar ties"),
    (r"Prispă: (\d+) stâlpi și grinzi (.*) cm \((.*) de grindă\)", r"Porch: \1 posts, and beams \2 cm (\3)"),
    (r"Contrașipci (.*) cm \((.*)\)", r"Counter battens \1 cm (\2)"), (r"Șipci (.*) cm la (.*) cm \((.*)\)", r"Battens \1 cm every \2 cm (\3)"),
    (r"Scânduri pentru streașină \(lambriu\) și bordură", "Soffit and fascia boards"), (r"Tratament ignifug și insecticid pentru lemn", "Fire and insect treatment of the timber"),
    (r"Cuie, scoabe, ancore, tije filetate \(~5 % din lemn\)", "Nails, brackets, anchors (~5% of the timber)"),
    (r"Montajul șarpantei, al șipcilor și al streașinii \((.*)\) — manoperă", r"Carpentry: structure, battens, eaves (\1), labour"),
    (r"Membrană anticondens", "Roof membrane"), (r"Tablă fălțuită click 0,5 mm", "Standing seam click sheet 0.5 mm"),
    (r"Coame, muchii, dolie și picurător \((.*)\)", r"Ridge, hip, valley and eave flashings (\1)"), (r"Cleme și șuruburi", "Clips and screws"),
    (r"Jgheaburi \((.*)\)", r"Gutters (\1)"), (r"Burlane \((\d+) buc\.\)", r"Downpipes (\1)"), (r"Coș de fum prefabricat \(kit\), montat", "Prefabricated chimney, installed"),
    (r"Ferestre PVC \(făcute de tine\)", "Windows"), (r"Uși exterioare", "Exterior doors"), (r"Termoizolație fațadă și tencuială decorativă", "Facade insulation and render"),
    (r"Tavan: vată 25 cm și gips-carton", "Ceiling: 25 cm wool and plasterboard"), (r"Trasee de instalații \(.*\)", "Pipes and wiring"),
    (r"Tencuieli interioare și șape", "Interior plaster and screeds"), (r"Șapă peste placa pe sol \(.*\)", "Screed on the ground slab"),
    (r"Finisajul pardoselii prispei \(plăci antiderapante\)", "Porch floor finish (non-slip tiles)"), (r"Gărdulețul de lemn al prispei", "Timber railing of the porch"),
    (r"Glet și vopsea lavabilă albă", "Skim coat and white paint"), (r"Parchet laminat", "Laminate floor"), (r"Gresie și faianță", "Floor and wall tiles"),
    (r"Uși interioare", "Interior doors"), (r"Uși glisante", "Sliding doors"), (r"Calorifere, prize, întrerupătoare, corpuri de iluminat", "Radiators, sockets, switches, light fittings"),
    (r"Centrală termică în condensare, montată", "Condensing boiler, installed"), (r"Obiecte sanitare baie", "Bathroom fixtures"), (r"Obiecte sanitare WC", "WC fixtures"),
    (r"Obiecte sanitare duș", "Shower room fixtures"), (r"Organizare de șantier, schele, deșeuri, mărunțișuri \((.*) din etapă\)", r"Site setup, scaffolding, waste, small items (\1 of the stage)"),
    (r"buc\.", "pcs"), (r"m² utili", "m² usable"),
]


def english(s):
    for pat, rep in EN:
        if re.fullmatch(pat, s):
            return re.sub(r"(\d),(\d)", r"\1.\2", re.sub(pat, rep, s))          # decimals the English way
    return s


class Bill:
    def __init__(self, M):
        self.M, self.fx = M, M["exchange_rate"]
        lab = M["labour"]
        self.day = lambda skilled: skilled * lab["skilled_day"] + (1 - skilled) * lab["unskilled_day"]
        self.lines = []

    def add(self, stage, group, name, unit, qty, price, days=0.0, skilled=0.5, note=""):
        """A line: `qty` of material at `price` (lei incl. VAT), plus `days` person-days of labour."""
        self.lines.append({"stage": stage, "group": group, "name": name, "unit": UNITS.get(unit, unit), "qty": qty,
                           "price": price, "days": days, "day_rate": self.day(skilled) if days else 0.0,
                           "note": note})

    def material(self, stage, group, name, key, qty, norm=None, labour_qty=None, note=""):
        p = self.M["prices"][key]
        days, skilled = 0.0, 0.5
        if norm:
            n = self.M["norms"][norm]
            days, skilled = n["days"] * (qty if labour_qty is None else labour_qty), n["skilled"]
        self.add(stage, group, name, p["unit"], qty, p["price"], days, skilled, note)

    def labour(self, stage, group, name, norm, qty):
        n = self.M["norms"][norm]
        self.add(stage, group, name, "", 0.0, 0.0, n["days"] * qty, n["skilled"])


def _len3d(kind, ln, tp):
    """Length of a ridge (level) or a hip / valley (rising at tan(pitch)/√2 along a 45° diagonal in plan)."""
    return ln.length if kind == "ridge" else ln.length * math.sqrt(1 + tp * tp / 2)


def bill(v, system="masonry", foundation="strip"):
    """All lines of the detailed estimate of a winged-body variant. system "timber": timber-frame walls with
    plasterboard instead of brick; foundation "pads": concrete pads with a timber ground floor and
    a ventilated crawl space instead of strip footings and a ground slab."""
    M = rules()
    S = M["shell"]
    R = CO.load_costs()["rates"]
    q = CO.quantities(v)
    B = Bill(M)
    hd = v.data.get("heights", {})
    roof = v.roof()
    tp = math.tan(math.radians(roof.get("pitch", 40)))
    wall_h = hd.get("ground_clear", 2.65) + hd.get("slab", 0.3) + (roof.get("knee", 0) or 0)
    perim = v.body().length
    inner = v.inner().area
    int_len = q["int_wall_m2"] / max(hd.get("ground_clear", 2.65), 1e-6)
    struct_len = int_len * S["structural_inner_share"]
    found_len = perim + struct_len
    st = "rosu"

    t = v.terrace()
    porch_a = t.area if t is not None else 0.0
    if foundation == "pads":
        _pads_and_platform(B, M, v, q, t, porch_a, st)
    else:
        # --- foundations
        g = "Fundații"
        tr = found_len * S["trench"]["width_m"] * S["trench"]["depth_m"]
        B.material(st, g, "Excavator cu operator (săpătura pentru fundații)", "excavator", 1.0)
        B.labour(st, g, f"Finisarea săpăturii ({_n(tr, 1)} m³) — manoperă", "trench_finish", tr)
        ft = found_len * S["footing"]["width_m"] * S["footing"]["height_m"] * 1.03
        B.material(st, g, "Beton C16/20 în fundații", "concrete_c16", ft, "footing_pour")
        pv = found_len * S["plinth"]["width_m"] * S["plinth"]["height_m"] * 1.03
        B.material(st, g, "Beton C20/25 în soclu", "concrete_c20", pv, "rc_pour")
        B.material(st, g, "Oțel beton BST500 în soclu", "rebar", found_len * S["plinth"]["rebar_kg_m"] * 1.05, "rebar_fix")
        fw_m2 = found_len * S["plinth"]["height_m"] * 2
        B.material(st, g, f"Scânduri pentru cofrajul soclului ({_n(fw_m2, 0)} m², folosite de {S['formwork_reuse']} ori)",
                   "formwork_board", fw_m2 * 0.025 / S["formwork_reuse"], "formwork", labour_qty=fw_m2)
        B.material(st, g, "Hidroizolație pe soclu, sub pereți", "bitumen_dpc", found_len * S["plinth"]["width_m"] * 1.1,
                   "dpc_lay")
        B.material(st, g, "Pompă de beton (fundații și soclu)", "pump", 2)

        # --- ground slab (inside the walls) and the back porch platform
        g = "Placa pe sol"
        sl = S["slab"]
        t = v.terrace()
        porch_a = t.area if t is not None else 0.0
        area = inner + porch_a
        B.material(st, g, "Balast compactat, 20 cm (casă și prispă)", "ballast",
                   area * sl["ballast_m"] * sl["compaction"], "ballast_lay")
        B.material(st, g, "Compactor (închiriere)", "compactor", 1)
        B.material(st, g, "Polistiren extrudat 10 cm sub placă", "xps100", inner * 1.05, "sheet_lay")
        B.material(st, g, "Folie PE sub placă", "pe_foil", inner * 1.10)
        B.material(st, g, "Plasă sudată Ø6/150 (casă și prispă)", "mesh", area * sl["mesh_overlap"], "sheet_lay")
        B.material(st, g, "Beton C20/25 în placă, 10 cm (casă și prispă)", "concrete_c20", area * sl["concrete_m"] * 1.03,
                   "slab_pour")
        if t is not None:                     # the porch edge beam on its three open sides, like the plinth
            x0, y0, x1, y1 = t.bounds
            edge = (x1 - x0) + 2 * (y1 - y0)
            B.material(st, g, "Beton C20/25 în grinda de margine a prispei (30 cm peste teren)", "concrete_c20",
                       edge * S["plinth"]["width_m"] * S["plinth"]["height_m"] * 1.03, "rc_pour")
            B.material(st, g, "Oțel beton în grinda de margine a prispei", "rebar", edge * S["plinth"]["rebar_kg_m"] * 1.05,
                       "rebar_fix")
        B.material(st, g, "Pompă de beton (placa)", "pump", 1)

    if system == "timber":
        _timber_walls(B, M, v, q, perim, wall_h, int_len, st)
    else:
        # --- walls, tie columns, ring beams, lintels
        g = "Pereți"
        rb = S["ring_beam"]["section_m"]
        mas_h = wall_h - rb
        corners = len(v.body().exterior.coords) - 1
        n_col = corners + round(struct_len / 2.5) + S["tie_columns"]["extra"]
        col_len = n_col * mas_h
        open_area = q["ext_wall_gross"] - q["ext_wall_net"]
        ext_area = perim * mas_h - open_area - n_col * S["tie_columns"]["section_m"] * mas_h
        w25, w115 = S["wall25"], S["wall115"]
        B.material(st, g, f"Cărămidă Porotherm 25 N+F, pereți exteriori ({_n(ext_area, 1)} m²)", "block25",
                   ext_area * w25["blocks_m2"] * w25["waste"], "wall25_lay", labour_qty=ext_area)
        in25 = struct_len * mas_h
        B.material(st, g, f"Cărămidă Porotherm 25 N+F, pereți interiori de rezistență ({_n(in25, 1)} m²)", "block25",
                   in25 * w25["blocks_m2"] * w25["waste"], "wall25_lay", labour_qty=in25)
        in115 = (int_len - struct_len) * hd.get("ground_clear", 2.65)
        B.material(st, g, f"Cărămidă Porotherm 11,5, compartimentări ({_n(in115, 1)} m²)", "block115",
                   in115 * w115["blocks_m2"] * w115["waste"], "wall115_lay", labour_qty=in115)
        B.material(st, g, "Mortar de zidărie (saci de 40 kg)", "mortar_bag",
                   (ext_area + in25) * w25["mortar_bags_m2"] + in115 * w115["mortar_bags_m2"])
        beam_len = perim + struct_len
        rc = (col_len + beam_len * (1 + S["ring_beam"]["lintel_extra"])) * rb * rb * 1.03
        B.material(st, g, f"Beton C20/25 în stâlpișori ({n_col} buc.) și centuri ({_n(beam_len, 0)} m)", "concrete_c20", rc,
                   "rc_pour")
        B.material(st, g, "Oțel beton BST500 în stâlpișori și centuri", "rebar",
                   (col_len * S["tie_columns"]["rebar_kg_m"] + beam_len * S["ring_beam"]["rebar_kg_m"]
                    * (1 + S["ring_beam"]["lintel_extra"])) * 1.05, "rebar_fix")
        fm = 2 * rb * (col_len + beam_len)
        B.material(st, g, f"Scânduri pentru cofraje ({_n(fm, 0)} m², folosite de {S['formwork_reuse']} ori)",
                   "formwork_board", fm * 0.025 / S["formwork_reuse"], "formwork", labour_qty=fm)
        B.material(st, g, "Sârmă de legat", "wire", (col_len + beam_len) * 0.1)
        lint = sum(o.width + 0.5 for o in v.openings if o.side and o.kind in ("window", "door", "slide")) * 2
        B.material(st, g, "Buiandrugi prefabricați Porotherm (2 pe fiecare gol)", "lintel", lint, "lintel_set")
        B.material(st, g, "Pompă de beton (centuri)", "pump", 1)

    # --- roof: timber from the sawmill
    g = "Acoperiș — lemn (de la gater)"
    Rf = S["roof"]
    roof_area = q["roof_m2"]
    fs = RR.faces(v)
    es = RR.edges(fs)
    ridge_len = sum(_len3d(k, ln, tp) for k, ln in es)
    eave_len = v.roof_outline().length
    timber = 0.0

    def wood(name, m3, key="timber_beams"):
        nonlocal timber
        timber += m3
        B.material(st, g, name, key, m3)
    if system != "timber":                # a timber frame has its own top plates
        wood(f"Cosoroabă {_n(Rf['plate']['b']*100, 0)}×{_n(Rf['plate']['h']*100, 0)} cm pe centură ({_n(perim, 0)} m)",
             perim * 1.05 * Rf["plate"]["b"] * Rf["plate"]["h"])
    raft_len = roof_area / Rf["rafter"]["spacing_m"] * Rf["rafter"]["waste"]
    rafters = raft_len * Rf["rafter"]["b"] * Rf["rafter"]["h"]
    wood(f"Căpriori {_n(Rf['rafter']['b']*100, 0)}×{_n(Rf['rafter']['h']*100, 0)} cm la {_n(Rf['rafter']['spacing_m']*100, 0)} cm "
         f"({_n(raft_len, 0)} m)", rafters)
    wood(f"Coamă, muchii și dolie {_n(Rf['hip']['b']*100, 0)}×{_n(Rf['hip']['h']*100, 0)} cm ({_n(ridge_len, 1)} m)",
         ridge_len * 1.05 * Rf["hip"]["b"] * Rf["hip"]["h"])
    wood("Clești (legături între căpriori)", rafters * Rf["collar_share"])
    if t is not None:
        tr_ = v.data.get("terrace") or {}
        posts = tr_.get("posts", [])
        x0, y0, x1, y1 = t.bounds
        pp, pb = Rf["porch_post"], Rf["porch_beam"]
        beams = (x1 - x0) + 1.2 + 2 * (y1 - y0)      # along the posts (with the cantilevers) and the two sides
        wood(f"Prispă: {len(posts)} stâlpi și grinzi {_n(pp['b']*100, 0)}×{_n(pp['h']*100, 0)} cm ({_n(beams, 1)} m de grindă)",
             len(posts) * pp["height_m"] * pp["b"] * pp["h"] + beams * pb["b"] * pb["h"] + 4 * 0.9 * 0.12 * 0.12)
    cb = Rf["counter_batten"]
    wood(f"Contrașipci {_n(cb['b']*100, 1)}×{_n(cb['h']*100, 0)} cm ({_n(raft_len, 0)} m)", raft_len * cb["b"] * cb["h"],
         "timber_battens")
    bt = Rf["batten"]
    bat_len = roof_area / bt["spacing_m"] * 1.05
    wood(f"Șipci {_n(bt['b']*100, 0)}×{_n(bt['h']*100, 0)} cm la {_n(bt['spacing_m']*100, 0)} cm ({_n(bat_len, 0)} m)",
         bat_len * bt["b"] * bt["h"], "timber_battens")
    soffit = eave_len * v.eaves("W") * Rf["soffit_board_m"] * 1.15
    wood("Scânduri pentru streașină (lambriu) și bordură", soffit, "timber_boards")
    B.material(st, g, "Tratament ignifug și insecticid pentru lemn", "timber_treat", timber)
    wood_cost = sum(l_["qty"] * l_["price"] for l_ in B.lines if l_["group"] == g)
    B.add(st, g, "Cuie, scoabe, ancore, tije filetate (~5 % din lemn)", "set", 1.0,
          wood_cost * M["prices"]["fixings_wood"]["price"])
    B.labour(st, g, f"Montajul șarpantei, al șipcilor și al streașinii ({_n(roof_area, 0)} m²) — manoperă",
             "carpentry", roof_area)

    # --- roof: sheet metal from the factory
    g = "Acoperiș — tablă și tinichigerie (de la fabrică)"
    B.material(st, g, "Membrană anticondens", "membrane", roof_area * Rf["membrane_overlap"])
    B.material(st, g, "Tablă fălțuită click 0,5 mm", "sheet_click", roof_area * Rf["sheet_waste"], "roofing",
               labour_qty=roof_area)
    B.material(st, g, f"Coame, muchii, dolie și picurător ({_n(ridge_len + eave_len, 0)} m)", "sheet_trim",
               ridge_len + eave_len)
    B.material(st, g, "Cleme și șuruburi", "sheet_fix", roof_area)
    B.material(st, g, f"Jgheaburi ({_n(eave_len, 0)} m)", "gutter", eave_len, "gutters")
    n_dp = max(2, math.ceil(eave_len / Rf["downpipe_every_m"]))
    B.material(st, g, f"Burlane ({n_dp} buc.)", "downpipe", n_dp * 3.0, "gutters")

    # --- the rest of the shell and the other stages: composite rates split into material and labour days
    fin = M["labour"]["finishing_skilled_share"]

    def composite(stage, group, name, key, qty, unit=None, price_main=None):
        r_ = R[key]
        pe = r_["price"] if price_main is None else price_main
        share = r_.get("labour", 0.3)
        day_rate = B.day(fin)
        B.add(stage, group, name, unit or r_.get("unit", ""), qty, pe * (1 - share) * B.fx,
              qty * pe * share * B.fx / day_rate, fin)
    composite(st, "Coș de fum", "Coș de fum prefabricat (kit), montat", "chimney", q["chimney"], "buc.")
    composite("gri", "Închideri", "Ferestre PVC (făcute de tine)", "windows", q["windows_m2"], "m²")
    composite("gri", "Închideri", "Uși exterioare", "ext_door", q["ext_doors"], "buc.")
    composite("gri", "Izolații", "Termoizolație fațadă și tencuială decorativă", "facade_insulation",
              q["ext_wall_gross"], "m²")
    if q["ceiling_m2"]:
        composite("gri", "Izolații", "Tavan: vată 25 cm și gips-carton", "ceiling_cold_roof", q["ceiling_m2"], "m²")
    composite("gri", "Instalații și tencuieli", "Trasee de instalații (electric, apă, canal, încălzire, gaz)",
              "installations_rough", q["usable"], "m² utili")
    if system != "timber":
        composite("gri", "Instalații și tencuieli", "Tencuieli interioare și șape", "plaster_screed", q["usable"],
                  "m² utili")
    elif foundation != "pads":            # plasterboard walls need no plaster; the slab still gets a screed
        composite("gri", "Instalații și tencuieli", "Șapă peste placa pe sol (pereții sunt din gips-carton)",
                  "plaster_screed", q["usable"], "m² utili", price_main=16.0)
    if porch_a and foundation != "pads":
        composite("gri", "Prispă", "Finisajul pardoselii prispei (plăci antiderapante)", "porch_terrace", porch_a,
                  "m²", price_main=30.0)
    if q.get("railing_m"):
        composite("gri", "Prispă", "Gărdulețul de lemn al prispei", "porch_railing", q["railing_m"], "m")
    composite("alb", "Finisaje", "Glet și vopsea lavabilă albă", "skim_paint", q["usable"], "m² utili")
    composite("cheie", "Pardoseli", "Parchet laminat", "floors", q["floors_m2"], "m²")
    composite("cheie", "Pardoseli", "Gresie și faianță", "tiles", q["tiles_m2"], "m²")
    composite("cheie", "Tâmplărie interioară", "Uși interioare", "int_door", q["int_doors"], "buc.")
    if q["sliding_doors"]:
        composite("cheie", "Tâmplărie interioară", "Uși glisante", "sliding_door", q["sliding_doors"], "buc.")
    composite("cheie", "Instalații", "Calorifere, prize, întrerupătoare, corpuri de iluminat", "installations_final",
              q["usable"], "m² utili")
    composite("cheie", "Instalații", "Centrală termică în condensare, montată", "boiler", 1, "buc.")
    for key, n in (("bathroom_fixtures", q["baths"]), ("wc_fixtures", q["wcs"]), ("shower_fixtures", q["showers"])):
        if n:
            name = {"bathroom_fixtures": "Obiecte sanitare baie", "wc_fixtures": "Obiecte sanitare WC",
                    "shower_fixtures": "Obiecte sanitare duș"}[key]
            composite("cheie", "Instalații", name, key, n, "set")
    # site setup, scaffolding, waste and small items: a share of each stage
    misc = R["site_and_misc"]
    for sid, _ in STAGES:
        sub = sum(_value(l_, B.fx)[2] for l_ in B.lines if l_["stage"] == sid)
        amt = sub * misc["price"]
        day_rate = B.day(0.3)
        B.add(sid, "Organizare de șantier", f"Organizare de șantier, schele, deșeuri, mărunțișuri "
              f"({_n(misc['price']*100, 0)} % din etapă)", "", 1.0, amt * (1 - misc["labour"]) * B.fx,
              amt * misc["labour"] * B.fx / day_rate, 0.3)
    return B



def _pads_and_platform(B, M, v, q, t, porch_a, st):
    """Concrete pads below the frost depth, a timber ground floor on them (ground beams, joists, 20 cm wool, OSB),
    a ventilated plinth round the crawl space, cement board under the tiles, and the porch as a timber deck."""
    T = M["timber"]
    P = T["pads"]
    g = "Fundații pe cuzineți"
    n_pad, beam_len = 0, 0.0
    for x0, y0, x1, y1 in v.wings():
        lines = math.ceil((x1 - x0) / P["line_spacing_m"]) + 1
        per = math.ceil((y1 - y0) / P["pad_spacing_m"]) + 1
        n_pad += lines * per
        beam_len += lines * (y1 - y0)
    deck_pads = 0
    if t is not None:
        x0, y0, x1, y1 = t.bounds
        deck_pads = (math.ceil((x1 - x0) / P["line_spacing_m"]) + 1) * (math.ceil((y1 - y0) / P["pad_spacing_m"]) + 1)
    n_all = n_pad + deck_pads
    fx_, fy_, fz_ = P["footing"]
    px_, py_, pz_ = P["pier"]
    conc = n_all * (fx_ * fy_ * fz_ + px_ * py_ * pz_) * 1.05
    B.material(st, g, f"Foraj / mini-excavator pentru gropile cuzineților ({n_all} buc.)", "auger", 1.0)
    B.labour(st, g, f"Săparea și curățarea gropilor ({n_all} buc.) — manoperă", "pad_dig", n_all)
    B.material(st, g, f"Beton C20/25 în cuzineți {fx_:.1f}×{fy_:.1f} m și stâlpișori {px_:.1f}×{py_:.1f} m până la +0,40",
               "concrete_c20", conc, "rc_pour")
    B.material(st, g, "Oțel beton în cuzineți și stâlpișori", "rebar", n_all * P["rebar_kg"], "rebar_fix")
    fw_m2 = n_all * 4 * px_ * P.get("formed_m", pz_)
    B.material(st, g, f"Scânduri pentru cofrajul stâlpișorilor ({_n(fw_m2, 0)} m², de 3 ori)", "formwork_board",
               fw_m2 * 0.025 / 3, "formwork", labour_qty=fw_m2)
    B.material(st, g, "Hidroizolație pe capul stâlpișorilor, sub grinzi", "bitumen_dpc", n_all * 0.2)
    g = "Pardoseala de lemn pe cuzineți"
    area = v.body().area
    gb, jo = T["ground_beam"], T["joist"]
    timber = beam_len * 1.05 * gb["b"] * gb["h"] + area / jo["spacing_m"] * 1.08 * jo["b"] * jo["h"]
    B.material(st, g, f"Lemn C24: grinzi de fundare 2×5×20 ({_n(beam_len, 0)} m) și grinzi de pardoseală 5×20 la "
               f"{_n(jo['spacing_m'] * 100, 0)} cm", "timber_c24", timber, "floor_platform", labour_qty=area)
    B.material(st, g, "Tratament ignifug și insecticid pentru lemn", "timber_treat", timber)
    B.material(st, g, "Vată minerală 20 cm între grinzi", "wool200", area * 1.05, "wool_fill", labour_qty=area)
    B.material(st, g, "Membrană difuzie sub vată și plasă contra rozătoarelor", "membrane", area * 1.15)
    B.material(st, g, "Folie barieră de vapori peste grinzi", "vapour_barrier", area * 1.10)
    B.material(st, g, "OSB 22 mm cu nut și feder (podea)", "osb22", area * 1.05)
    wet = v.inner().area * T["wet_floor_m2_share"]
    B.material(st, g, f"Plăci de ciment sub gresie (băi, WC, bucătărie, camera tehnică, {_n(wet, 0)} m²)", "cement_board",
               wet * 1.05)
    B.add(st, g, "Ancore, plăcuțe și conectori metalici (~8 % din lemn)", "set", 1.0,
          timber * M["prices"]["timber_c24"]["price"] * M["prices"]["connectors"]["price"])
    B.add(st, g, "Trepte în plus la intrare și la prispă (pardoseala e cu ~0,25 m mai sus)", "set", 1.0, 1200.0,
          1.0, 0.8)
    sk = v.body().length * T["skirting_h_m"]
    B.material(st, g, f"Soclu ventilat în jurul spațiului de sub casă ({_n(sk, 0)} m²)", "skirting_board", sk, "skirting")
    if t is not None:
        g = "Prispa: podea de lemn pe cuzineți"
        dj = T["deck_joist"]
        dt = porch_a / dj["spacing_m"] * 1.08 * dj["b"] * dj["h"]
        B.material(st, g, "Lemn C24: grinzi de prispă 5×15 la 50 cm", "timber_c24", dt)
        B.material(st, g, f"Scânduri de terasă tratate ({_n(porch_a, 1)} m²)", "decking", porch_a * 1.08, "deck",
                   labour_qty=porch_a)


def _timber_walls(B, M, v, q, perim, wall_h, int_len, st):
    """Timber-frame walls built on site: exterior 5×15 studs at 62.5 cm, OSB outside (bracing, under the ETICS
    render), 15 cm wool, vapour barrier and plasterboard inside; partitions 5×10 (5×15 where they carry the ceiling)
    with 10 cm wool and plasterboard on both faces."""
    T = M["timber"]
    g = "Pereți pe structură de lemn"
    hd = v.data.get("heights", {})
    open_area = q["ext_wall_gross"] - q["ext_wall_net"]
    ext_g = perim * wall_h
    ext_n = ext_g - open_area
    es, is_ = T["ext_stud"], T["int_stud"]
    n_ext = perim / T["stud_spacing_m"] * T["stud_extra"]
    hdr = sum(o.width + T["header"]["extra_m"] for o in v.openings if o.side and o.kind in ("window", "door", "slide"))
    v_ext = (n_ext * wall_h + 3 * perim) * es["b"] * es["h"] + 2 * hdr * T["header"]["b"] * T["header"]["h"]
    ih = hd.get("ground_clear", 2.65)
    bear = int_len * T["bearing_int_share"]
    light = int_len - bear
    v_int = sum(L_ / T["stud_spacing_m"] * T["stud_extra"] * ih * st_["b"] * st_["h"] + 3 * L_ * st_["b"] * st_["h"]
                for L_, st_ in ((bear, es), (light, is_)))
    timber = v_ext + v_int
    B.material(st, g, f"Lemn C24 uscat, rindeluit: montanți, tălpi și buiandrugi — exteriori 5×15, interiori 5×10 / 5×15 "
               f"({_n(timber, 2)} m³)", "timber_c24", timber)
    B.material(st, g, "Tratament ignifug și insecticid pentru lemn", "timber_treat", timber)
    B.add(st, g, "Conectori metalici, ancore, cuie și șuruburi (~8 % din lemn)", "set", 1.0,
          timber * M["prices"]["timber_c24"]["price"] * M["prices"]["connectors"]["price"])
    B.material(st, g, f"OSB 12 mm la exteriorul pereților ({_n(ext_n, 0)} m²)", "osb12", ext_n * 1.08, "frame_ext",
               labour_qty=ext_g)
    B.material(st, g, "Vată minerală 15 cm în pereții exteriori", "wool150", ext_n * 0.9, "wool_fill", labour_qty=ext_n)
    B.material(st, g, "Folie barieră de vapori la interiorul pereților exteriori", "vapour_barrier", ext_n * 1.10)
    int_a = int_len * ih
    B.labour(st, g, f"Montajul compartimentărilor pe structură de lemn ({_n(int_a, 0)} m²) — manoperă", "frame_int",
             int_a)
    B.material(st, g, "Vată minerală 10 cm în compartimentări (fonic)", "wool100", int_a * 0.9, "wool_fill",
               labour_qty=int_a)
    board = ext_n + 2 * int_a
    wet = board * 0.15
    B.material(st, g, f"Gips-carton 12,5 mm ({_n(board - wet, 0)} m²)", "gypsum125", (board - wet) * 1.08, "drywall",
               labour_qty=board)
    B.material(st, g, f"Gips-carton rezistent la umezeală în băi și WC ({_n(wet, 0)} m²)", "gypsum_h2", wet * 1.08)
    B.material(st, g, "Șuruburi, bandă și chit de rosturi pentru gips-carton", "drywall_sundry", board)

def _value(l_, fx):
    m = l_["qty"] * l_["price"] / fx
    lab = l_["days"] * l_["day_rate"] / fx
    return m, lab, m + lab


def _n(x, nd=0):
    s = f"{x:,.{nd}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return s


CSS = """
:root{--bg:#f7f5f0;--card:#fff;--fg:#26231f;--muted:#6d665c;--line:#e3ddd2;--head:#efe9de;--grp:#f6f1e7;
--accent:#7a4f2a;--sum:#f1e7d6}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#1d1b18;--card:#25221e;--fg:#ece6dc;
--muted:#a89f92;--line:#3a352e;--head:#2e2a25;--grp:#2a2622;--accent:#d6a676;--sum:#3a3128;color-scheme:dark}}
:root[data-theme=dark]{--bg:#1d1b18;--card:#25221e;--fg:#ece6dc;--muted:#a89f92;--line:#3a352e;--head:#2e2a25;
--grp:#2a2622;--accent:#d6a676;--sum:#3a3128;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;margin:0}
main{max-width:1280px;margin:0 auto;padding-inline:16px;padding-block:24px 48px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:28px 0 8px}p{margin:6px 0;color:var(--muted);max-width:90ch}
.wrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;min-width:1050px}
th,td{padding:5px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{background:var(--head);text-align:left;font-weight:600;font-size:12px}
td.n,th.n{text-align:right;white-space:nowrap}tr.grp td{background:var(--grp);font-weight:600}
tr.sub td{font-weight:600}tr.tot td{background:var(--sum);font-weight:700}
.muted{color:var(--muted);font-size:12px}a{color:var(--accent)}ul{color:var(--muted);max-width:100ch}
"""


def page(v, est, title, B=None, intro="", lang="ro"):
    """The HTML page of the detailed estimate (Romanian or English), with the composite estimate for comparison.
    B: a bill computed elsewhere (e.g. the timber-frame one); intro: an extra paragraph under the title."""
    B = B or bill(v)
    fx = B.fx
    M = B.M
    L = lambda ro, en: pick(lang, ro, en)
    _n = globals()["_n"] if lang == "ro" else (lambda x, nd=0: f"{x:,.{nd}f}")
    N = (lambda s: s) if lang == "ro" else english
    cur, shop = region.currency(), region.SYMBOL.get(M["currency"], M["currency"])
    both = f"{cur} / {shop}" if cur != shop else cur
    pair = lambda x, nd: f"{_n(x / fx, nd)} / {_n(x, nd)}" if cur != shop else _n(x, nd)
    STAGES = [(sid, L(ro, (stage.get("name") or {}).get("en", ro))) for (sid, ro), stage in
              zip(globals()["STAGES"], (region.load("costs") or {})["stages"])]
    out = [f"<title>{L('Deviz', 'Estimate')} {html.escape(v.id)}</title><style>{CSS}</style><main>",
           f"<h1>{L('Deviz detaliat', 'Detailed estimate')} — {html.escape(title)}</h1>",
           (f"<p><b>{intro}</b></p>" if intro else ""),
           L("<p>Cantitățile vin din desenele modelului. La roșu: deviz pe materiale (fiecare material cu cantitatea și "
             "prețul lui); la acoperiș lemnul de la gater e separat de tabla de la fabrică. Celelalte etape: prețuri pe "
             f"element, împărțite în material și zile de manoperă. Prețuri în lei cu TVA, curs {_n(fx, 2)} lei/€; "
             "valorile sunt în euro. Orientativ — de înlocuit cu oferte.</p>",
             "<p>The quantities come from the model's drawings. The shell is a bill of materials, each with its quantity and price; the other "
             "stages use prices per element, split into material and days of labour. "
             + (f"Shop prices in {shop}, at {fx:g} {shop} for 1 {cur}; the values are in {cur}. " if cur != shop else f"Prices in {cur}. ")
             + "Indicative: replace them with offers.</p>")]
    head = L("<tr><th>Lucrare / material</th><th>U.M.</th><th class=n>Cantitate material</th>"
            "<th class=n>Manoperă (zile)</th><th class=n>Preț unitar material<br>€ / lei</th>"
            "<th class=n>Preț manoperă pe zi<br>€ / lei</th><th class=n>Valoare material €</th>"
            "<th class=n>Valoare manoperă €</th><th class=n>Total €</th></tr>",
             f"<tr><th>Work / material</th><th>Unit</th><th class=n>Quantity</th><th class=n>Labour (days)</th>"
             f"<th class=n>Unit price, material<br>{both}</th><th class=n>Labour per day<br>{both}</th><th class=n>Material {cur}</th>"
             f"<th class=n>Labour {cur}</th><th class=n>Total {cur}</th></tr>")
    cum = 0.0
    summary = []
    for sid, sname in STAGES:
        ls = [l_ for l_ in B.lines if l_["stage"] == sid]
        if not ls:
            continue
        out.append(f"<h2>{sname}</h2><div class=wrap><table><thead>{head}</thead><tbody>")
        groups = []
        for l_ in ls:
            if l_["group"] not in groups:
                groups.append(l_["group"])
        tm = tl = td = 0.0
        for gname in groups:
            out.append(f"<tr class=grp><td colspan=9>{html.escape(N(gname))}</td></tr>")
            gm = gl = 0.0
            for l_ in [x for x in ls if x["group"] == gname]:
                m, lab, tot = _value(l_, fx)
                gm, gl, td = gm + m, gl + lab, td + l_["days"]
                qty = f"{_n(l_['qty'], 2 if l_['qty'] < 10 else 1)}" if l_["qty"] and l_["price"] else "—"
                pm = (pair(l_['price'], 2) if l_["price"] and l_["unit"] != "set"
                      else (pair(l_['price'], 0) if l_["price"] else "—"))
                pl = pair(l_['day_rate'], 0) if l_["days"] else "—"
                out.append(f"<tr><td>{html.escape(N(l_['name']))}</td><td>{html.escape(N(l_['unit']))}</td>"
                           f"<td class=n>{qty}</td><td class=n>{_n(l_['days'], 1) if l_['days'] else '—'}</td>"
                           f"<td class=n>{pm}</td><td class=n>{pl}</td><td class=n>{_n(m)}</td>"
                           f"<td class=n>{_n(lab)}</td><td class=n>{_n(tot)}</td></tr>")
            out.append(f"<tr class=sub><td colspan=6>Subtotal {html.escape(N(gname).lower())}</td>"
                       f"<td class=n>{_n(gm)}</td><td class=n>{_n(gl)}</td><td class=n>{_n(gm + gl)}</td></tr>")
            tm, tl = tm + gm, tl + gl
        cum += tm + tl
        out.append(f"<tr class=tot><td colspan=3>Total {sname.lower()}</td><td class=n>{_n(td, 0)} {L('zile', 'days')}</td>"
                   f"<td colspan=2></td><td class=n>{_n(tm)}</td><td class=n>{_n(tl)}</td>"
                   f"<td class=n>{_n(tm + tl)}</td></tr>")
        out.append(f"<tr class=tot><td colspan=8>{L('Cumulat până la', 'Cumulative to')} {sname.lower()}</td><td class=n>{_n(cum)}</td></tr>"
                   "</tbody></table></div>")
        summary.append((sname, tm, tl, td, cum))
    comp = {s["id"]: s for s in est["stages"]}
    out.append(L("<h2>Rezumat pe etape</h2><div class=wrap><table><thead><tr><th>Etapa</th><th class=n>Material €</th>"
               "<th class=n>Manoperă €</th><th class=n>Manoperă (zile)</th><th class=n>Total etapă €</th>"
               "<th class=n>Cumulat €</th><th class=n>Estimarea pe elemente, cumulat €</th></tr></thead><tbody>",
                 f"<h2>Summary by stage</h2><div class=wrap><table><thead><tr><th>Stage</th><th class=n>Material {cur}</th>"
                 f"<th class=n>Labour {cur}</th><th class=n>Labour (days)</th><th class=n>Stage total {cur}</th>"
                 f"<th class=n>Cumulative {cur}</th><th class=n>Estimate by element, cumulative {cur}</th></tr></thead><tbody>"))
    for (sname, tm, tl, td, c), (sid, _) in zip(summary, STAGES):
        out.append(f"<tr><td>{sname}</td><td class=n>{_n(tm)}</td><td class=n>{_n(tl)}</td><td class=n>{_n(td, 0)}</td>"
                   f"<td class=n>{_n(tm + tl)}</td><td class=n><b>{_n(c)}</b></td>"
                   f"<td class=n>{_n(comp[sid]['cumulative']) if sid in comp else '—'}</td></tr>")
    out.append("</tbody></table></div>")
    lab = M["labour"]
    out.append(L("<h2>Ipoteze</h2><ul>"
               f"<li>Manoperă pe om-zi: meseriaș {lab['skilled_day']} {shop}, necalificat {lab['unskilled_day']} "
               f"{shop}; zilele vin din norme obișnuite pe lucrare (de ex. zidărie de 25 cm ~4,5 m² pe zi pentru un zidar "
               "cu ajutor).</li>"
               "<li>Fundații continue 50 × 70 cm din beton C16/20, cu baza la ~1,0 m sub teren, și soclu armat 30 × 60 cm; "
               "placă de 10 cm pe 10 cm de polistiren extrudat și 20 cm de balast. Inginerul structurist le "
               "dimensionează.</li>"
               "<li>Pereți exteriori Porotherm 25 N+F (10,7 blocuri/m²), stâlpișori și centuri 25 × 25 cm; 40 % din "
               "pereții interiori de 25 cm, restul compartimentări de 11,5 cm.</li>"
               "<li>Acoperiș: căpriori 8 × 16 la 85 cm, cosoroabă 15 × 15, coame și dolie 10 × 20, șipci 3 × 5 la 35 cm, "
               "tablă fălțuită click cu 8 % pierderi; lungimile coamelor și ale doliilor vin din planul acoperișului.</li>"
               "<li>Prispa: platformă de beton la 30 cm peste teren, cu grindă de margine pe cele trei laturi libere; "
               "stâlpii și grinzile ei sunt socotiți la lemnul acoperișului.</li>"
               "<li>Etapele gri, alb și la cheie folosesc prețurile pe element ale modelului de cost; finisajul prispei "
               "e o ipoteză nouă (30 €/m²).</li></ul>",
                 "<h2>Assumptions</h2><ul>"
                 f"<li>Labour per person-day: tradesman {lab['skilled_day']} {shop}, helper {lab['unskilled_day']} {shop}; the days come from usual "
                 "norms per kind of work.</li>"
                 "<li>Sections, spacings and consumptions are those of materials.yaml (shell, timber): blocks of 25 cm with concrete tie columns "
                 "and ring beams on strip footings, or a timber frame. The structural engineer sizes the real ones, for the place's ground, frost, "
                 "snow and earthquakes.</li>"
                 "<li>The stages after the shell use the prices per element of costs.yaml.</li></ul>"))
    out.append(L("<h2>Surse pentru prețuri</h2><ul>", "<h2>Where the prices come from</h2><ul>"))
    for key, p in M["prices"].items():
        if key == "fixings_wood":
            continue
        src = html.escape(p.get("source", ""))
        url = p.get("url")
        out.append(f"<li><b>{_n(p['price'], 2)} {shop}/{html.escape(str(p['unit']))}</b> — " +
                   (f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{src}</a>' if url else src) + "</li>")
    out.append("</ul></main>")
    return "".join(out)
