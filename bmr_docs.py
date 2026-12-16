# Content taken from the latest approved BMR documents supplied by the plant:
#   BMR/CAM/20-01 Isomerisation, BMR/CAM/22-01 Esterification, BMR/CAM/23-01 Saponification, BMR/CAM/24-01 Dehydrogenation
# (Format No. QA012-F04-00). Used once to create each process's first document-based master version.
# Nothing here is invented: where a document is silent or contradicts itself, the value is left as it was and listed in BMR_MASTER.md.
FORMAT_NO = "QA012-F04-00"
OP_SUP = {"stepSigns": [{"key": "op", "label": "Operator", "role": "operator"}, {"key": "sup", "label": "Supervisor", "role": "supervisor"}],
          "bomSigns": [{"key": "op", "label": "Operator", "role": "operator"}, {"key": "sup", "label": "Supervisor", "role": "supervisor"}]}
DONE_CHK = {"stepSigns": [{"key": "done", "label": "Done by", "role": "operator"}, {"key": "chk", "label": "Checked by", "role": "supervisor"}],
            "bomSigns": [{"key": "wt", "label": "Weighed by", "role": "operator"}, {"key": "chk", "label": "Checked by", "role": "supervisor"}]}
WEIGH_CHK = {"stepSigns": [{"key": "op", "label": "Operator", "role": "operator"}, {"key": "sup", "label": "Supervisor", "role": "supervisor"}],
             "bomSigns": [{"key": "wt", "label": "Weighed by", "role": "operator"}, {"key": "chk", "label": "Checked by", "role": "supervisor"}]}
FINAL = [{"key": "mgr", "label": "Production Manager final sign-off", "role": "manager"},
         {"key": "qa", "label": "Reviewed By (Quality Assurance)", "role": "qa"}]
def S(t, n=""): return {"text": t, "note": n}
def LOG(i, name, cols, sign=""): return {"id": i, "name": name, "kind": "log", "columns": [{"label": c, "unit": ""} for c in cols], "signCol": sign}
def LOAD(i, name, first, rows): return {"id": i, "name": name, "kind": "reference", "columns": [{"label": first, "unit": ""}, {"label": "Fresh catalyst charging", "unit": "Kg"}, {"label": "Spent catalyst charging", "unit": "Kg"}], "rows": rows}

DOCS = {
 "Esterification": {
  "header": {"bmrNo": "BMR/CAM/22", "revision": "01", "title": "Batch Manufacturing Record – Esterification (Recovered)", "product": "Isobornyl Acetate", "formatNo": FORMAT_NO},
  "equipment": [{"name": "Reactor", "items": ["R-401H", "R-401I", "R-401J", "R-401K", "R-401L", "R-401M"]},
                {"name": "Tank", "items": ["T-401F / T-402F", "T-403F / T-404F", "T-405F", "T-406F", "T-406G"]},
                {"name": "Mesh Filter", "items": ["F-405F", "F-405G"]}],
  "checklist": ["Ensure the bottom isolation and transfer valve is shut-off", "Ensure the reactor surrounding area is clean", "Ensure the utilities (CW, CHW, Steam) are available", "Ensure the availability of Catalyst"],
  "bomRanges": {"Fresh Acetic Acid": [1000, 3000], "Recovered Acetic Acid": [3000, 5500], "Pure Camphene": [4000, 6000], "Catalyst": [1, 70]},
  "bomNames": {"Pure Camphene": "Pure Camphene", "Top-up Camphene": "Pure Camphene (Top-up)", "Fresh Acetic Acid": "Fresh Acetic Acid", "Recovered Acetic Acid": "Recovered Acetic Acid", "Catalyst": "Catalyst (Indion 142 / Indion 140 / Tulsion T66)"},
  "steps": [
   S("Ensure the area surrounding the reactor and its outer side are clean and the status label of the reactor is updated with sign and date."),
   S("Charge 1000–3000 Kg of fresh Acetic acid from T-406F / T-406G to Acid Load Cell DR-401F and then transfer it to the reactor R-401 H/I/J/K/L/M.", "Record quantity (Kg)."),
   S("Start the agitator and charge 3000–5500 Kg of recovered Acetic acid from T-405F to the reactor.", "Record quantity (Kg)."),
   S("Charge 4000–6000 Kg of pure Camphene from T-403F / T-404F and maintain the temperature between 45 ± 10 °C.", "Record quantity (Kg)."),
   S("Charge a suitable quantity* of Tulsion T66 / Indion 142 / Indion 140 catalyst to the reactor containing acetic acid.", "*While replacing used catalyst with new catalyst charge 70 Kg; for top-up charge 1–5 Kg."),
   S("Continue the reaction at 45 ± 10 °C and note the temperature parameters in Table No. 02. Maintain the temperature by using the chilling inlet and outlet valves.", "Record total reaction time (Hr)."),
   S("After 4 hours of reaction withdraw an in-process sample and send it to QC for IBA content and calculate the AA/T+C ratio.", "Acceptance: IBA minimum 55.0 %; AA/T+C ratio 1.3 to 1.5."),
   S("IBA content should be minimum 55 %.", "Record QC A.R. No. and result, checked by. Total Kmoles of AA = (… × …) / 60.05; Total Kmoles of T+C = (… × …) / 136.23."),
   S("If IBA is not obtained within specification continue the reaction and send an in-process sample to QC every 4 hours; record in Table No. 03. If the AA/T+C ratio is outside the range, calculate the pure Camphene top-up from the actual AA and T+C in the batch and continue the reaction.", "Top up of T+C: ____ Kg."),
   S("If required, as per the above calculation, top up pure Camphene from T-403F / T-404F and continue the reaction at 45 ± 10 °C.", "Record quantity (Kg)."),
   S("After achieving the IBA result, stop the agitator and allow the material to settle for 1 hour.", "Record time (Hr)."),
   S("After settling, open the side transfer valve and pass the reaction mass through SS mesh filter F-405F / F-405G by pump to tank T-401F / T-402F and note the level.", "Tank T-401F / T-402F calibration factor 712 Liter per %, density of crude IBA 0.98. Quantity Manufactured = (Final level – Initial level) × 712 × 0.98."),
  ],
  "tables": [],
  "signs": OP_SUP,
 },
 "Isomerisation": {
  "header": {"bmrNo": "BMR/CAM/20", "revision": "01", "title": "Batch Manufacturing Record – Isomerization", "product": "Camphene", "formatNo": FORMAT_NO},
  "equipment": [{"name": "Reactor", "items": ["R-301F", "R-301G", "R-301H", "R-301I", "R-301J"]}, {"name": "Tank", "items": ["T-539", "T-310F", "T-311F"]},
                {"name": "Sparkler Filter", "items": ["SF-301F", "SF-302F"]}],
  "checklist": ["Ensure the bottom isolation and transfer valve is shut-off", "Ensure the reactor surrounding area is clean", "Ensure the utilities (CW, CHW, Steam) are available", "Ensure the availability of Catalyst"],
  "bomRanges": {},
  "steps": [
   S("Ensure the area surrounding the reactor and its outer side are clean and the status label of the reactor is updated with sign and date."),
   S("Send a feed sample from tank T-539 to QC for purity and moisture content of Alpha Pinene. Note the purity in Table No. 05.", "Moisture content should be below 1 %. If above 1 %, drain water from the bottom of the Alpha Pinene storage tank and re-sample. Record moisture, A.R. No., result."),
   S("After verification of the purity of Alpha Pinene, charge {qty:10000-12000 kg} distilled Alpha Pinene from T-539 to the reactor {reactor}."),
   S("Start the agitator, open the steam inlet and outlet valves of the reactor and raise the temperature by steam, maintained between 140 ± 10 °C under vacuum 540 ± 30 mmHg.", "Record temperature (°C) and vacuum (mmHg)."),
   S("Charge 20–50 Kg Alpha Pinene in catalyst charging vessel V-301. Open the TiO2 charging valve and add 2–22 Kg TiO2 slowly through the hopper and close the hopper valve.", "Record Alpha Pinene (Kg) and TiO2 (Kg)."),
   S("Start the agitator of vessel V-301 and transfer the slurry to the reactor through nitrogen pressure."),
   S("Maintain the reaction temperature 140 ± 10 °C under vacuum 540 ± 30 mmHg for 08 hrs. Record the parameters in Table No. 04 every 2 hrs.", "Record total reaction time."),
   S("After 8 hours send the sample to QC for Alpha Pinene content (NMT 1.0 %). If not less than 1.0 % top up the catalyst as per Table No. 02 and continue for another 8 hours, then sample again. If still not less than 1.0 % continue and sample every 2 hours until Alpha Pinene is less than 1.0 %. Record parameters in Table No. 04 and QC results in Table No. 05.", "Alpha Pinene should be NMT 1.0 %. Record QC A.R. No. and result, checked by."),
   S("After Alpha Pinene becomes less than 1.0 %, open the cooling water outlet and inlet valve of the reactor and cool the reaction mass to 100 ± 10 °C.", "Record temperature (°C)."),
   S("Close the vacuum valve, stop the agitator and allow the catalyst to settle for minimum 30 min.", "Record time (min)."),
   S("Open the side bottom / bottom valve of the reactor and pass the reaction mass through Sparkler Filter {choice:SF-301F|SF-302F} to tank {choice:T-310F|T-311F}; when the transfer is complete flush the sparkler filter with nitrogen.", "Tank T-310F / T-311F calibration factor 420 Liter per %, density of crude Camphene 0.85. Quantity Manufactured = (Final level – Initial level) × 420 × 0.85."),
  ],
  "tables": [
   LOAD("t2", "Table No. 2 – Standard TiO2 Catalyst Loading Matrix", "Alpha Pinene + Beta Pinene % in reaction mass", [[">50%", "3", "4"], ["40% to 50%", "2", "4"], ["30% to 40%", "1", "2"], ["20% to 30%", "0.5", "1"]]),
   LOG("t3", "Table No. 03 – TiO2 Consumption", ["Date", "Charging time (HH:MM)", "Alpha Pinene %", "TiO2 Fresh (Kg)", "TiO2 Spent (Kg)", "Alpha Pinene Qty (Kg)", "Batch No. / A.R. No."], "Operator Sign")],
  "signs": WEIGH_CHK,
 },
 "Saponification": {
  "header": {"bmrNo": "BMR/CAM/23", "revision": "01", "title": "Batch Manufacturing Record – Saponification", "product": "Isoborneol", "formatNo": FORMAT_NO},
  "equipment": [{"name": "Reactor", "items": ["R-501H", "R-501I", "R-501J", "R-501K", "R-501L", "R-501M", "R-500A"]},
                {"name": "Receiving / transfer reactor", "items": ["R-601G", "R-601H", "R-601I", "R-601J", "R-601K", "R-601L", "CR-I", "CR-J", "CR-K", "CR-P"]},
                {"name": "Tank", "items": ["T-531", "T-532", "T-534", "T-535", "T-503T2", "T-536", "T-536A", "T-537", "601T1", "T-302F", "T-541"]},
                {"name": "Load cell", "items": ["DR-504"]}],
  "checklist": ["Ensure the bottom isolation and transfer valve is shut-off", "Ensure the reactor surrounding area is clean", "Ensure the utilities (CW, CHW, Steam) are available"],
  "bomRanges": {"Fresh Xylene": [2600, 3500], "Recovered Xylene": [2600, 3500]},
  "extraBom": [{"name": "Fresh Xylene (If required)", "uom": "Kg", "tank": "", "link": "", "min": 500, "max": 1500}],
  "steps": [
   S("Ensure the area surrounding reactor R-501 H/I/J/K/L/M and its outer side are clean, manhole is closed, vent valve is open and the status label is updated with sign and date. Note the reactor load cell initial reading in Table-D."),
   S("Send a feed sample from tank T-534 / T-535 / T-503T2 to QC for purity of distilled Isobornyl Acetate and record the result in Table No. 03."),
   S("Transfer 3150 ± 50 Kg caustic soda lye from T-536 / T-536A to load cell DR-504 and charge into reactor 501 H/I/J/K/L. For R-501M transfer 3150 ± 50 Kg from T-536 / T-536A through the flow meter.", "Record quantity (Kg)."),
   S("After verification of general checks charge 7000 Kg Pure Isobornyl Acetate from tank T-534 / T-535 / T-503T2 to reactor R-501 H/I/J/K/L/M.", "Record quantity (Kg)."),
   S("Charge 500 to 1000 Kg Fresh / Recovered Xylene from T-537 / 601T1 / T-302F / T-541 and close all valves.", "Record quantity (Kg)."),
   S("Start stirring, open the steam supply and heat the reaction mass to 130 ± 5 °C. After reaching 130 ± 5 °C stop heating and close the steam valves.", "Record temperature (°C)."),
   S("After heating is stopped the reaction pressure gradually increases to 3.5–4 Kg/cm² and the reaction temperature reaches 160 ± 10 °C.", "Record pressure and temperature."),
   S("Maintain pressure and temperature for 4–6 hrs as in Table No. 01 and write the details in Table No. 02 every 1 hr.", "Record time (Hrs)."),
   S("After completion of the reaction time apply cooling water to the jacket by opening the CWS valve and trap by-pass valve (near CWR line) to avoid water hammering. Cool the reaction mass to 100 ± 5 °C and reduce the pressure to 1 Kg/cm².", "Record temperature (°C)."),
   S("After decreasing the temperature add 2300 ± 200 Kg Xylene (fresh / recovered) from tank T-537 / 601T1 / T-302F / T-541.", "Record quantity (Kg)."),
   S("Add 4000 Kg Process water (water used for IBO washing) from T-532 to the reactor and note the reactor load cell initial reading in Table-A.", "Record quantity (Kg)."),
   S("After the pressure becomes zero stop the stirring and allow the reaction mass to settle for 60 min."),
   S("Withdraw the sample and send it to QC (IBA content NMT 1 %). Record the result in Table No. 03.", "Record QC A.R. No., result, checked by. If IBA is more than 1 % follow the IBA-correction steps, otherwise go to the washing steps."),
   S("Separate the first Sodium Acetate liquor cutting into reactor R-500A, start bottom transfer of R-500A to T-531 and note the reactor load cell final reading in Table-A."),
   S("If IBA is greater than 1 % in the reaction mass, for every 1 % IBA add 50 Kg caustic lye.", "Record quantity (Kg)."),
   S("Open the steam circulation, heat the reaction mass to reflux at 100 ± 5 °C and continue reflux for 2 hrs.", "Record temperature (°C)."),
   S("Withdraw the sample and send it to QC (IBA content NMT 1 %). Record the result in Table No. 03.", "Record QC A.R. No., result, checked by."),
   S("After achieving the specification charge 3000 ± 500 Kg Purified Water and note the reactor load cell initial reading in Table-B.", "Record quantity (Kg)."),
   S("Start stirring for 30 min.", "Record time (min)."),
   S("Settle for 60 min.", "Record time (min)."),
   S("Separate the second Sodium acetate liquor cutting into T-532 and the emulsion cut in R-500A and note the reactor load cell final reading in Table-B."),
   S("Withdraw the sample and send it to QC for SAT % (NMT 0.02 %). If SAT does not comply go to the second wash, otherwise go to the transfer steps.", "Record QC result, checked by."),
   S("Again charge 1500 ± 500 Kg Purified Water into the reactor and note the reactor load cell initial reading in Table-C.", "Record quantity (Kg)."),
   S("Start stirring and stir the material for 30 min at 95 ± 5 °C.", "Record temperature (°C)."),
   S("Settle the reaction mass for 30 min.", "Record time (min)."),
   S("Separate the second washing into T-531 / T-532 and note the reactor load cell final reading in Table-C."),
   S("Withdraw the sample and send it to QC for SAT % (NMT 0.02 %).", "Record QC result, checked by."),
   S("If the reaction mass is to be transferred to CR-I / J / K / P check and record the Xylene content. It should be above 40 % before transfer.", "Record Xylene % and Kg."),
   S("If Xylene content is below 30 % add 1000 ± 500 Kg Fresh Xylene or IBO ML from T-601T1 / T-541. Note the reactor load cell final reading in Table-D.", "Record quantity (Kg)."),
   S("After completion of washing transfer the reaction mass to CR-I / J / K / P.", "Record temperature (°C)."),
   S("OR, if the reaction mass is not to be transferred to CR-I / J / K / P, start dewatering by heating the reaction mass to 130 ± 5 °C.", "Record temperature (°C)."),
   S("During dewatering remove the water from the reflux vessel to the water separator and note the reactor load cell final reading in Table-D."),
   S("After dewatering transfer the reaction mass to R-601 G/H/I/J/K/L."),
  ],
  "tables": [LOG("tA", "Table-A (reactor load cell)", ["Initial reactor reading (Kg)", "Final reactor reading (Kg)", "Total quantity: Initial – Final (Kg)"]),
            LOG("tB", "Table-B (1st wash)", ["Initial reactor reading (Kg)", "Final reactor reading (Kg)", "Total quantity: Initial – Final (Kg)"]),
            LOG("tC", "Table-C (2nd wash)", ["Initial reactor reading (Kg)", "Final reactor reading (Kg)", "Total quantity: Initial – Final (Kg)"]),
            LOG("tD", "Table-D (final manufacturing qty.)", ["Initial reactor reading (Kg)", "Final reactor reading (Kg)", "Total quantity: Final – Initial (Kg)"])],
  "signs": DONE_CHK,
 },
 "Dehydrogenation": {
  "header": {"bmrNo": "BMR/CAM/24", "revision": "01", "title": "Batch Manufacturing Record – Dehydrogenation", "product": "Crude Camphor", "formatNo": FORMAT_NO},
  "equipment": [{"name": "Reactor", "items": ["R-601G", "R-601H", "R-601I", "R-601J", "R-601K", "R-601L"]},
                {"name": "Tank", "items": ["T-601F", "T-602F", "T-603F", "T-600T1", "T-537", "T-302F", "T-541"]},
                {"name": "Catalyst charging reactor", "items": ["V-601"]}, {"name": "Harbow filter", "items": ["HF-601C", "HF-601D"]},
                {"name": "Carbon column", "items": ["CC-600C", "CC-600D"]}],
  "checklist": ["Ensure the bottom isolation and transfer valve is shut-off", "Ensure the reactor surrounding area is clean", "Ensure the utilities (CW, CHW, Steam, HTO, CTO) are available", "Ensure the availability of Catalyst"],
  "bomRanges": {"Copper oxide – spent catalyst": [75, 125]},
  "extraBomFirst": [{"name": "Dewatered material from R-501 H/I/J/K/L/M", "uom": "Kg", "tank": "", "link": "", "min": 8000, "max": 12000}],
  "steps": [
   S("Ensure the area surrounding the reactor and its outer side are clean and the status label of the reactor is updated with sign and date."),
   S("Transfer dewatered material 8000–12000 Kg from R-501 H/I/J/K/L/M to R-601 G/H/I/J/K/L by applying 1.5 Kg nitrogen pressure from the nitrogen line.", "Record quantity (Kg)."),
   S("Open HTO circulation, raise the temperature of the reaction mass to 190–198 °C and observe the xylene reflux. Give the set point 175–185 °C to the top withdrawal collection control valve; once the temperature is achieved the top withdrawal collection control valve should be closed.", "Record temperature (°C)."),
   S("After achieving 190–198 °C charge 100 Kg Xylene in catalyst charging reactor V-601 and start the agitator. Charge 20 ± 10 Kg fresh copper oxide catalyst OR 100 ± 20 Kg spent copper oxide catalyst in V-601 through the charging hopper to prepare the catalyst slurry. Record copper oxide quantity in Table No. 03.", "Record temperature, fresh / recovered Xylene quantity (Kg)."),
   S("Charge the prepared copper oxide catalyst slurry in the reactor through the transfer line and flush the line with xylene followed by N2. Ensure V-601 is completely empty by the load cell reading."),
   S("Stir the reaction mass for 6–8 hrs at temperature 194 ± 4 °C and pressure 0.1–0.5 Kg/cm². Record in Table No. 04 every 2 hrs.", "Record time (Hr)."),
   S("Send a sample to QC for IBO content. It should be below 5 %.", "Record QC A.R. No., result, checked by. If not complying follow Table No. 2 for catalyst top-up, stir at 194 ± 4 °C and pressure 0.2–0.5 Kg/cm² and sample every 6 hours until IBO is NMT 5 %; record temperature and pressure every 2 hrs in Table No. 04 and results in Table No. 05."),
   S("Top up catalyst as per Table No. 2: charge 100 Kg Xylene in V-601, start the agitator, charge 20 ± 10 Kg fresh copper oxide catalyst in V-601 through the charging hopper to prepare the slurry. Record quantities in Table No. 03.", "Fresh copper oxide catalyst quantity (Kg)."),
   S("Top up catalyst as per Table No. 2 (OR option): charge 100 Kg Xylene in V-601, start the agitator, charge 30 ± 20 Kg spent copper oxide catalyst in V-601 through the charging hopper. Record quantities in Table No. 03.", "Spent copper oxide catalyst quantity (Kg)."),
   S("Send a sample to QC for IBO content. It should be below 5 %.", "Record QC A.R. No., result, checked by. If not complying stir at 190 ± 5 °C and pressure 0.1–0.5 Kg/cm² and sample every 6 hours until IBO is NMT 5 %."),
   S("After the IBO content complies with the specification stop the HTO heating and open CTO circulation, cool the reaction mass to 95–100 °C and collect a sample by opening the sampling point near the bottom valve for GC."),
   S("Xylene % should not be less than 30 %.", "Record QC A.R. No., result, checked by. If not, charge the required recovered xylene from T-600T1: Xylene to be charged = Batch Size × (30 – % xylene in batch) / (100 – 30)."),
   S("After compliance with the xylene percent stop the agitator and settle the reaction mass for 1 hr.", "Record time (Hr)."),
   S("Close all reactor valves, open the nitrogen valve and raise the pressure until the reaction mass filters through Harbow Filter HF-601C / HF-601D and is collected in T-601F."),
   S("Again filter the reaction mass from T-601F through Carbon Column CC-600C / CC-600D to T-602F / T-603F."),
   S("During circulation visually check the filtrate for clarity.", "Clear / Not clear; checked by."),
  ],
  "tables": [LOAD("t2", "Table No. 2 – Standard Catalyst Loading Matrix", "IBO % in reaction mass", [[">50%", "25", "50"], ["40% to 50%", "20", "40"], ["30% to 40%", "15", "30"], ["20% to 30%", "10", "25"]]),
            LOG("t3", "Table No. 03 – Copper Oxide Consumption", ["Date", "Time", "CuO Fresh (Kg)", "CuO Spent (Kg)", "Xylene Qty (Kg)", "Batch No."], "Done By")],
  "signs": DONE_CHK,
  "cfg": {"tempMax": 198, "pMin": 0},
 },
}


# ---------------------------------------------------------------- Stage C2: step entry fields (kept in the master; Admin can edit them)
import re as _re
_SAMPLE_RX = _re.compile(r"(send|withdraw)[^.]{0,90}sample|sample[^.]{0,40}to QC", _re.I)
_QTY_RANGE = _re.compile(r"(?<![\d.])(\d[\d,]*)\s*(?:\u2013|-|to)\s*(\d[\d,]*)\s*K[gG](?!\s*/)")
_QTY_PM = _re.compile(r"(?<![\d.])(\d[\d,]*)\s*\u00b1\s*(\d[\d,]*)\s*K[gG](?!\s*/)")
def _n(x): return float(x.replace(",", ""))
ISO_PLAN = {
    3: [("temp", "Temperature", "\u00b0C", 130, 150), ("vac", "Vacuum", "mmHg", 510, 570)],
    4: [("apQty", "Alpha Pinene Qty", "Kg", 20, 50), ("tio2Qty", "TiO2 Qty", "Kg", 2, 22)],
    6: [("totalHrs", "Total reaction hrs", "Hrs", 8, 96), ("totalMins", "Minutes", "Min", 0, 59)],
}
SAT_FIELD = {"key": "sat", "label": "SAT result", "unit": "%", "type": "number", "min": 0, "max": 0.02}
def step_plan(process, i, text):
    """kind + entry fields for one step. Isomerisation follows the approved e-BMR layout; other steps get a quantity field only where the
    BMR text itself prints a kg range. Nothing is invented: an Admin can add or remove fields in the BMR Master editor."""
    kind = "sample" if _SAMPLE_RX.search(text) else "text"
    fields = []
    if process == "Isomerisation" and i in ISO_PLAN:
        fields = [{"key": k, "label": l, "unit": u, "type": "number", "min": a, "max": b} for k, l, u, a, b in ISO_PLAN[i]]
    elif process == "Isomerisation" and i == 5:
        fields = [{"key": "n2", "label": "Slurry transfer status", "unit": "", "type": "select", "options": ["Completed via N2 pressure", "Pending"]}]
    elif process != "Isomerisation":
        mt = _QTY_RANGE.search(text)
        mp = _QTY_PM.search(text)
        if mt and _n(mt.group(1)) <= _n(mt.group(2)):
            fields = [{"key": "qty", "label": "Qty", "unit": "Kg", "type": "number", "min": _n(mt.group(1)), "max": _n(mt.group(2))}]
        elif mp:
            a, b = _n(mp.group(1)), _n(mp.group(2))
            fields = [{"key": "qty", "label": "Qty", "unit": "Kg", "type": "number", "min": a - b, "max": a + b}]
    if process == "Saponification" and "SAT %" in text and not fields:
        fields = [dict(SAT_FIELD)]
    return {"kind": kind, "fields": fields}

ISO_SMART = {2: "After verification of the purity of Alpha Pinene, charge {qty:10000-12000 kg} distilled Alpha Pinene from T-539 to the reactor {reactor}.",
             10: "Open the side bottom / bottom valve of the reactor and pass the reaction mass through Sparkler Filter {choice:SF-301F|SF-302F} to tank {choice:T-310F|T-311F}; when the transfer is complete flush the sparkler filter with nitrogen."}
