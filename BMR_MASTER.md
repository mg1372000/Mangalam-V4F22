# BMR master and e-BMR

## Editing masters
Admin → **Master Data → BMR Documents**. Every save is a new version with a reason, signer (MPIN),
time and audit entry. No version is deleted; an old one can be loaded and saved as the newest.
New batches use the current version. A batch keeps the version it was created with.

An Admin can edit the header (number, revision, title, product, format, effective date, notes),
equipment and pre-start checklist, bill of materials, operation steps and their entry fields, log and
reference tables, limits and constants, breakdown categories, deviation log and signature slots.

Step text can carry live markers: `{reactor}`, `{choice:A|B}`, `{qty:lo-hi unit}`,
`{sum:Comp+Comp|first}` or `|last`.

A new process can be copied from Isomerisation, Saponification or Dehydrogenation (not
Esterification, which has a special form). A copy keeps the source's batch form and yield formula.
The Saponification → Dehydrogenation transfer link stays with the original processes.

## Started batch number correction

Admin controls this under Master Data → Batch Number Control (default Off). When enabled, an
Operator, Supervisor or Manager can correct an existing batch number from the open e-BMR. The
correction requires a reason and the acting user's six-digit MPIN. Duplicate numbers are rejected.
The new number may use only letters, digits, space and `/ _ . -` (up to 80 characters).
A Released or Cancelled batch keeps its number. In a signed step, one reason and MPIN covers both the
step value and the BOM Used Qty. it fills.
Linked operational records are retained under the new number; the original signature data and
historical audit/sample-history snapshots are not rewritten. The append-only audit trail records
the old number, new number, actor, signer and reason.

## Signatures
- Step signature slots and final sign-off come from the master.
- Final sign-off: Production Manager, then QA.
- The four approved system masters have **no BOM signature slots**; signing one is rejected.
  Admin-configured BOM sign-off is a separate capability.
- A changed signed value needs a reason and MPIN. The old value stays visible, struck through.

## Source documents
The system masters were built from BMR/CAM 20-01 (Isomerisation), 22-01 (Esterification),
23-01 (Saponification) and 24-01 (Dehydrogenation), format QA012-F04-00. A master already edited by
an Admin is not overwritten. Dehydrogenation later followed the approved draft: IBO NMT 5 %,
temperature 190–198 °C, pressure 0.1–0.5 kg/cm².

## Questions to confirm with the plant
No later decision is recorded for these:
1. Saponification: Pure IBA 7000 and Process Water 4000 are single values, so no range check applies.
   The header batch size of 7000 kg is not enforced as a limit.
2. The documents leave the effective date empty, and so do the masters.

Recorded in earlier release notes as kept or changed (confirm if the documents are revised):
- Esterification Pure Camphene stays 4000–6000 kg (the BOM page of the document says 3000–6000).
- Esterification QC component names stay as they are because the yield formula uses them.
