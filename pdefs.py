# Process definitions for Stage 2. Every number below is printed in the supplied BMR of that process.
# Anything the BMR does not state is left 0 / empty (Admin fills it in Settings); nothing is invented.
PROC_NAMES = ["Esterification", "Isomerisation", "Saponification", "Dehydrogenation"]
PROC_CODE = {"Esterification": "EST", "Isomerisation": "ISO", "Saponification": "SAP", "Dehydrogenation": "DEH"}
AREAS = ["Column", "Flaker"]          # Column and Flaker: readings / QC samples only (no batches in reactors)
GLOBAL_KEYS = {"arRegex", "arPrefix", "totalTol", "reactorStatuses", "releaseConditions", "verifyNeedsFinalQc", "sessionMin"}

def _f(k, label, unit="kg", size=False, cons=True, kind="kg"):
    return {"k": k, "label": label, "unit": unit, "size": size, "cons": cons and kind == "kg", "kind": kind}

# per-process form definition (shown to the browser) -------------------------------------------------------
PDEF = {
  "Esterification": {"inputs": [], "sizeMsg": "Enter Fresh Acetic Acid, Recovered Acetic Acid and Pure Camphene.",
                     "pLabel": "", "need": ["IBA", "Tricyclene", "Camphene"], "sources": False,
                     "levelUnit": "%", "yieldFormula": "Yield = (D × G / 100) ÷ (C − D × E / 100) × 100"},
  "Isomerisation": {
    "inputs": [_f("alphaPinene", "Distilled Alpha Pinene", size=True),
               _f("slurryAP", "Alpha Pinene for TiO2 slurry"),
               _f("tio2FreshCharge", "TiO2 Fresh (fresh charging)"), _f("tio2SpentCharge", "TiO2 Spent (fresh charging)"),
               _f("tio2FreshTop", "TiO2 Fresh (top-up)"), _f("tio2SpentTop", "TiO2 Spent (top-up)"),
               _f("feedPct", "(α + β + Tricyclene + Camphene) % in feed", "%", cons=False, kind="pct")],
    "sizeMsg": "Enter the quantity of Distilled Alpha Pinene charged.", "pLabel": "Vacuum", "pUnit": "mmHg",
    "need": ["Alpha Pinene", "Tricyclene", "Camphene"], "sources": False, "levelUnit": "%",
    "yieldFormula": "A = batch size · B = (α+β+T+C)% in feed · C = A×B/100 · D = quantity manufactured · E = (Tricyclene+Camphene)% in final · F = D×E/100 · Yield = F/C × 100"},
  "Saponification": {
    "inputs": [_f("iba", "Pure Isobornyl Acetate (IBA)", size=True),
               _f("lye", "Caustic Soda Lye"), _f("lyeExtra", "Caustic Soda Lye – extra (if required)"),
               _f("freshXylene", "Fresh Xylene", size=True), _f("recXylene", "Recovered Xylene", size=True),
               _f("iboML", "IBO ML", size=True), _f("purWater", "Purified Water"), _f("procWater", "Process Water"),
               _f("purWater2", "Purified Water – extra (if required)"),
               _f("feedPct", "IBA % in feed (D)", "%", cons=False, kind="pct")],
    "sizeMsg": "Enter Pure IBA, Xylene and IBO ML charged.", "pLabel": "Pressure", "pUnit": "kg/cm²",
    "need": ["IBA", "IBO", "Camphor", "Xylene"], "sources": False, "levelUnit": "kg",
    "yieldFormula": "A = quantity manufactured · B = IBO % in final · C = IBA fed (kg) · D = IBA % in feed · Yield = (A×B)/(C×D) × 100"},
  "Dehydrogenation": {
    "inputs": [_f("cuoFresh", "Copper oxide – fresh catalyst"), _f("cuoFreshTop", "Copper oxide – fresh catalyst (top-up)"),
               _f("cuoSpent", "Copper oxide – spent catalyst"), _f("cuoSpentTop", "Copper oxide – spent catalyst (top-up)"),
               _f("freshXylene", "Fresh Xylene"), _f("recXylene", "Recovered Xylene")],
    "sizeMsg": "Add the Saponification (R-501) batch(es) transferred to this reactor and the kg taken from each.",
    "pLabel": "Pressure", "pUnit": "kg/cm²", "need": ["IBO", "Camphor", "Xylene"], "sources": True, "levelUnit": "kg",
    "yieldFormula": "A = (IBO+Camphor)% in feed ÷ (100 − Xylene% in feed) × 100 (kg-weighted over the R-501 batches) · B = Camphor% in final ÷ (100 − Xylene% in final) × 100 · Yield = B/A × 100"},
}

# per-process default settings (overrides of the Esterification defaults) ----------------------------------
PROC_OVR = {
  "Isomerisation": {
    "product": "Crude Camphene", "bmrNo": "BMR/CAM/20-01", "prefix": "CMN/II",
    "reactors": "R-301F,R-301G,R-301H,R-301I,R-301J", "mReactor": "", "tanks": "T-310F,T-311F", "catalysts": "TiO2 (fresh),TiO2 (spent)",
    "minBatch": 10000, "maxBatch": 12000, "mMax": 0, "tempMin": 130, "tempMax": 150, "pMin": 510, "pMax": 570,
    "pLabel": "Vacuum", "pUnit": "mmHg", "qcFirst": 8, "qcRepeat": 2, "settle": 0.5, "yieldMin": 60, "yieldMax": 0,
    "tankCal": 420, "density": 0.85, "readingInterval": 120,
    "specComp": "Alpha Pinene", "specMode": "max", "specLimit": 1.0,
    "qcComps": "Low Boilers,Alpha Pinene,Tricyclene,Camphene,Beta Pinene,Carene,Dipentene,Terpinene,Terpinolene,Others",
    "consumptionPlan": '{"Distilled Alpha Pinene":[10000,12000],"Alpha Pinene for TiO2 slurry":[50,200],"TiO2 Fresh (fresh charging)":[8,16],"TiO2 Spent (fresh charging)":[14,22],"TiO2 Fresh (top-up)":[2,6],"TiO2 Spent (top-up)":[4,12]}',
    "topup": ("TiO2 top-up matrix (BMR Table 2), by (Alpha + Beta Pinene)% in reaction mass:\n>50%: fresh 3 kg / spent 4 kg\n40–50%: fresh 2 / spent 4\n"
              "30–40%: fresh 1 / spent 2\n20–30%: fresh 0.5 / spent 1.\nIf Alpha Pinene is not NMT 1.0% after 8 h, top up and react another 8 h; then sample every 2 h."),
    "steps": ("1. Send feed sample (T-539) to QC for purity and moisture (moisture below 1%).\n2. Charge 10,000–12,000 kg distilled Alpha Pinene to the reactor.\n"
              "3. Start agitator, steam; maintain 140 ± 10 °C under vacuum 540 ± 30 mmHg.\n4. Charge 20–50 kg Alpha Pinene in V-301 and add TiO2 (2–22 kg) slowly; transfer slurry to reactor with nitrogen.\n"
              "5. Maintain temperature and vacuum for 8 h; record every 2 h.\n6. After 8 h send sample: Alpha Pinene NMT 1.0%. Otherwise top up catalyst (Table 2), continue 8 h, then sample every 2 h.\n"
              "7. Cool to 100 ± 10 °C, close vacuum, stop agitator, settle at least 30 min.\n8. Transfer through sparkler filter SF-301F/302F to T-310F/T-311F; flush with nitrogen.\n"
              "9. Quantity = (Final level − Initial level) × 420 × 0.85."),
    "checklist": "Bottom isolation and transfer valve shut.\nReactor surrounding area clean.\nCW, CHW and steam available.\nCatalyst available.",
    "defFreshPurity": 0, "defRecPurity": 0, "defRecTC": 0, "defCamPurity": 0},
  "Saponification": {
    "product": "Isoborneol (IBO)", "bmrNo": "BMR/CAM/23-00", "prefix": "IBO/II",
    "reactors": "R-501H,R-501I,R-501J,R-501K,R-501L,R-501M", "mReactor": "", "tanks": "", "catalysts": "",
    "minBatch": 0, "maxBatch": 0, "mMax": 0, "tempMin": 150, "tempMax": 170, "pMin": 3.5, "pMax": 4,
    "pLabel": "Pressure", "pUnit": "kg/cm²", "qcFirst": 4, "qcRepeat": 0, "settle": 1, "yieldMin": 75, "yieldMax": 0,
    "tankCal": 1, "density": 1, "readingInterval": 60,
    "specComp": "IBA", "specMode": "max", "specLimit": 1.0,
    "qcComps": "Xylene,Tricyclene / Camphene,Low Boilers,IFA,IBA,IFA-OL,IBO,Camphor,High Boilers,Others",
    "consumptionPlan": '{"Pure Isobornyl Acetate (IBA)":null,"Caustic Soda Lye":[3100,3200],"Caustic Soda Lye – extra (if required)":[150,250],"Fresh Xylene":[3100,3500],"Recovered Xylene":null,"IBO ML":[500,1500],"Purified Water":[2500,3500],"Process Water":null,"Purified Water – extra (if required)":[1000,2000]}',
    "topup": "If IBA is above 1% in the sample: add 50 kg caustic lye for every 1% IBA, reflux at 100 ± 5 °C for 2 h and resample (BMR).",
    "steps": ("1. Send feed sample (T-534/T-535/T-503T2) to QC for purity.\n2. Charge 3,150 ± 50 kg caustic soda lye.\n3. Charge 7,000 kg pure IBA in 15–30 min.\n"
              "4. Charge recovered xylene (1,000 ± 500 kg); close all valves for pressure reaction.\n5. Start stirring and steam; heat to 130 ± 5 °C, stop heating.\n"
              "6. Pressure rises to 3.5–4 kg/cm² and temperature to 160 ± 10 °C; hold 4–6 h, record every 1 h.\n7. Cool to 130 ± 5 °C, reduce pressure to 1 kg/cm²; add 3,300 ± 200 kg xylene and 4,000 kg process water.\n"
              "8. Settle 60 min; sample for IBA (NMT 1%). Separate first sodium acetate liquor.\n9. Wash with 3,500 ± 500 kg purified water, settle 60 min, check SAT (NMT 0.02%); repeat wash if required.\n"
              "10. Xylene must be above 40% before transfer; top up with fresh xylene or IBO ML if not.\n11. Dewater at 130 ± 5 °C and transfer to R-601."),
    "checklist": "Bottom isolation and transfer valve shut.\nReactor surrounding area clean.\nCW, CHW and steam available.",
    "defFreshPurity": 0, "defRecPurity": 0, "defRecTC": 0, "defCamPurity": 0},
  "Dehydrogenation": {
    "product": "Crude Camphor", "bmrNo": "BMR/CAM/24-00", "prefix": "CCM/II",
    "reactors": "R-601G,R-601H,R-601I,R-601J,R-601K,R-601L", "mReactor": "R-601L", "tanks": "T-602F,T-603F", "catalysts": "Copper oxide (fresh),Copper oxide (spent)",
    "minBatch": 8000, "maxBatch": 12000, "mMax": 9000, "tempMin": 190, "tempMax": 198, "pMin": 0.1, "pMax": 0.5,
    "pLabel": "Pressure", "pUnit": "kg/cm²", "qcFirst": 6, "qcRepeat": 6, "settle": 1, "yieldMin": 75, "yieldMax": 0,
    "tankCal": 1, "density": 1, "readingInterval": 120,
    "specComp": "IBO", "specMode": "max", "specLimit": 5.0,
    "qcComps": "Xylene,Tricyclene / Camphene,Low Boilers,IF-ol / IF-One,Camphor,IBO,BO,Others,High Boilers",
    "consumptionPlan": '{"Copper oxide – fresh catalyst":[40,80],"Copper oxide – fresh catalyst (top-up)":[10,30],"Copper oxide – spent catalyst":[80,120],"Copper oxide – spent catalyst (top-up)":[10,50],"Fresh Xylene":[100,2400],"Recovered Xylene":[100,2400]}',
    "topup": ("Catalyst top-up matrix (BMR Table 2), by IBO% in reaction mass:\n>50%: fresh 25 kg / spent 50 kg\n40–50%: fresh 20 / spent 40\n30–40%: fresh 15 / spent 30\n20–30%: fresh 10 / spent 20.\n"
              "If IBO is not below 5%, top up and resample every 6 h. Xylene to charge = Batch size × (30 − Xylene % in batch) ÷ (100 − 30)."),
    "steps": ("1. Transfer dewatered material from R-501 to R-601 with 1.5 kg nitrogen pressure.\n2. Open HTO circulation, heat to 175–185 °C and watch xylene reflux.\n"
              "3. Above 175 °C close top withdrawal, open reflux; raise set point to 195 °C.\n4. At 190–195 °C charge first lot of copper oxide catalyst through V-601 with 100 kg xylene; flush with xylene then N2.\n"
              "5. Stir 6–8 h at 190 ± 5 °C, 0.1–0.5 kg/cm²; record every 2 h.\n6. Sample for IBO (below 5%). If not, top up catalyst (Table 2) and sample every 6 h.\n"
              "7. Cool to 95–100 °C and sample for GC; xylene not less than about 30%; add recovered xylene from T-600T1 if needed.\n8. Settle 1 h. Filter through Harbow filter HF-601C/D to T-601F, then carbon column CC-600C/D to T-602F/T-603F.\n"
              "9. Check filtrate clarity visually."),
    "checklist": "Bottom isolation and transfer valve shut.\nReactor surrounding area clean.\nCW, CHW and steam available.\nCatalyst available.",
    "defFreshPurity": 0, "defRecPurity": 0, "defRecTC": 0, "defCamPurity": 0},
}
# labels for the two intermediate yield values stored with each batch (yield_e, yield_g)
YLABELS = {
    "Esterification": ["T+C unreacted % in final (E)", "IBA % in final (G)"],
    "Isomerisation": ["(α+β+T+C) % in feed (B)", "(Tricyclene+Camphene) % in final (E)"],
    "Saponification": ["IBA % in feed (D)", "IBO % in final (B)"],
    "Dehydrogenation": ["Feed: (IBO+Camphor) corrected % (A)", "Final: Camphor corrected % (B)"],
}
for _p, _l in YLABELS.items():
    PDEF[_p]["yLabels"] = _l
# components shown/used for the "Total" check come from qcComps; Esterification keeps its Update 2 list
