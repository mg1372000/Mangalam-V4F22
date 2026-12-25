# BMR master (Stage B) – what it does and what it does not

## Where
Admin menu → **BMR Master**. Choose the process, edit, press **Save as new version…** (reason + your 4-digit MPIN as signature).

## What the Admin can edit
1. Header: BMR number, revision, title, product, format no., effective date, notes.
2. Equipment groups and items, and the pre-start-up checklist. The operator selects only the reactor on the batch start screen; tanks, filters and other lists are picked inside a step and are not selected on the batch start or edit screen. Equipment recorded by older batches stays visible, read-only.
3. Bill of materials: name, UoM, tank, min/max range, link to a batch-form input; add / delete / reorder.
4. Manufacturing operations: add / delete / reorder steps with a note.
5. Catalyst & log tables: reference tables (like the catalyst matrix) and log tables (like the TiO2 consumption log) with your own columns; readings and QC tables come from the system.
6. Limits and constants: temperature / second parameter limits, QC timing, CCP limit, tank calibration, density, yield limits, reactors, tanks, catalysts, prefix.
7. Breakdown categories (12 from the sample) and the deviation log on/off.
8. Signature slots: Admin can configure roles for steps and final sign-off, and may configure BOM sign-off where required. The current approved F6 system masters intentionally have no BOM signature slots; do not add them as a default. Step signatures and the Production Manager → QA final sign-off remain controlled by the master.

## Versions
Every save is a new version (reason, signer, time, audit trail). **Version history** (button at the top of the editor) shows the current version first, with older versions collapsed under **Historical versions**; you can load an old version into the editor and save it as the newest. New batches always use the current version. No version is deleted. A batch keeps the version that was latest when it was created. The BMR number and revision are shown on the batch page, the batch detail, the eBMR and the printed BMR.

**Current approved-master note:** Stage F6 sets `bomSigns` to an empty list for all four approved system masters because the approved screens have no BOM sign-off column. A BOM signing request against these masters must be rejected as an unknown slot. Admin-configured BOM sign-off is a separate configuration capability, not the default behavior.\n\n## Batch side
Batch detail → **eBMR (5 steps)**: 1 Equipment & pre-start-up · 2 Bill of materials (A.R. no., Weighed by / Checked by) · 3 Operations (step signatures) · 4 Catalyst & process logs · 5 Yield, breakdown, deviations and final sign-off. Rows are never deleted: a wrong log row or deviation is struck through with a reason. **Print BMR** now includes all of this.

## New process by copy
BMR Master → **+ Add new process (copy)**. Copy Isomerisation, Saponification or Dehydrogenation; give name, short code, prefix, reactors, BMR number. The copy has the same batch form and the same approved yield formula as its source. Esterification cannot be copied (it has its own special form).
Limits of a copy: the Saponification→Dehydrogenation transfer link and trace stay with the original processes only. Assign the new process to operators in User Management if they are restricted.

## Loaded from your latest BMR documents (BMR/CAM 20-01, 22-01, 23-01, 24-01; Format QA012-F04-00)
On the first start of this version each process gets **master version 2**, built from its document: header (product, BMR number-revision, format no.), equipment lists, checklist, every operation step with its limits, bill of materials, catalyst matrices, log tables, and signature columns (Isomerisation / Esterification: Operator + Supervisor steps; Saponification / Dehydrogenation: Done by + Checked by; BOM: Weighed by or Operator + Checked by or Supervisor). A master you have already edited as Admin is never overwritten. The settings used by the system are aligned to the document and the change is written to the audit trail.

Settings that changed because the documents differ from what the system held:
* Esterification: Catalyst range 1–70 kg added; 14 operation steps replace the old 11-line summary; equipment lists.
* Saponification: Fresh and Recovered Xylene range 2600–3500 kg (was 3100–3500 / none); steps now follow 23-01 (cool to 100 ± 5 °C, add 2300 ± 200 kg xylene, SAT checks, Tables A–D load-cell readings); BMR number 23-01.
* Dehydrogenation: maximum temperature 198 °C (was 195); minimum pressure 0.0 (was 0.1); spent catalyst range 75–125 kg (was 80–120); matrix spent catalyst at 20–30 % = 25 kg (was 20); checklist item 3 now includes HTO and CTO; steps follow 24-01; BMR number 24-01.
* Isomerisation: nothing differed; equipment names and steps now follow 20-01.
Footer names (prepared / checked / authorised / approved by) in the documents are document approval signatures and are not batch sign-offs.

## DOUBTS – please confirm (nothing was guessed; the system keeps the current value)
1. Esterification: Pure Camphene is 3000–6000 kg in the bill of materials but 4000–6000 kg in the step text. The system keeps 4000–6000. Which is right?
2. Dehydrogenation: Table 01 gives pressure 0.0–0.5 kg/cm², the steps say 0.1–0.5 and 0.2–0.5 (top-up). I used Table 01 (0.0–0.5). Also the critical control point says IBO NMT 2 % but the steps say IBO below 5 %. The system keeps NMT 2 %.
3. Saponification: Pure IBA "7000" and Process Water "4000" are single values, not ranges, so no range check is applied. Batch size is printed as 7000 kg in the header; the system has no batch-size limit for it. A tenth BOM line "Fresh Xylene (if required) 1000 ± 500" has no entry field on the batch form and is a print-only manual line.
4. Saponification: SAT % (NMT 0.02 %) is checked after each wash but is not a QC component in the system, so it is recorded as a note on the step, not as a value with a limit.
5. QC component names in the documents differ from the system lists (for example Esterification has no Xylene in Table 03 but the system lists it; Saponification Table 03 has "Others"). They were not changed so that existing sample data stays valid. Tell me if you want them renamed.
6. Dehydrogenation: "Dewatered material 8000–12000 kg" is a print-only manual line (the system takes it from the Saponification link).
7. Documents have an EFFECTIVE DATE field left empty; it is empty in the master too.
8. Sign-off: the documents have Checked By (Production) and Reviewed By (QA). I kept your extra Production Manager slot. The QA role arrives in the next stage.
9. The documents ask for a numbered strike-through correction (①, ②) with sign and date; this comes with the next stage.
* Signature uses your password in this version; the 4-digit MPIN replaces it in the next stage.
