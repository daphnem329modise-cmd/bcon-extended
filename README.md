# BCON-Extended

A corrected and extended version of the **Breast Cancer Ontology (BCON) v1.0**, developed for semantic integration of breast carcinoma data in the OncoKG knowledge graph.

- **Ontology IRI:** `https://daphnem329modise-cmd.github.io/bcon-extended/bcon-ext`
- **Namespace:** `https://daphnem329modise-cmd.github.io/bcon-extended/bcon-ext#` (prefix `bconx:`)
- **Derived from:** BCON v1.0, Hui Zong (2024), available on BioPortal. All 66 original BCON class IRIs are kept unchanged.

## What BCON-Extended adds

- **Eight corrections (FIX-1 to FIX-8)** to BCON's class hierarchy and disjointness axioms. Each one is recorded on the affected class as `skos:changeNote`. For example, BCON placed chemotherapy under Breast Reconstruction, which is disjoint with Breast Cancer Treatment (FIX-1).
- **An upper level:** Disease, Health care activity, Clinical attribute, Anatomical entity, Patient data entity, Drug, Biomarker target.
- **A patient-data layer:** Patient, Case, Diagnosis, Biospecimen.
- **10 object properties and 12 data properties.**
- **Labels for all 81 classes**, plus mappings to NCIt (7), SNOMED CT (18), LOINC (3) and ICD-O-3 morphology codes (5).

## Versions

- **v1.1** (3 Dec 2026): added 18 SNOMED CT mappings (13 exact, 5 close) for disease types, procedures and therapies.
- **v1.0** (2 Dec 2026): first release.

## Files

| File | Content |
|---|---|
| `BCON-Extended.ttl` | The ontology (Turtle) |
| `onco_bcon_alignment.ttl` | Alignment between the OncoKG pipeline vocabulary and BCON-Extended |
| `test_valid_cases.ttl` | Ten clinically valid test cases used to compare BCON v1.0 and BCON-Extended |
| `catalog-v001.xml` | Lets Protégé resolve the import of BCON-Extended locally |
| `build_bcon_ext.py` | Rebuilds BCON-Extended from the original `BCON.owl` (Python 3, standard library only) |

## Evaluation summary

Checked in Protégé 5.6 with the HermiT 1.4.3 reasoner:

| | BCON v1.0 | BCON-Extended |
|---|---|---|
| Consistent on its own | Yes | Yes |
| Ten clinically valid cases | Inconsistent (10 justifications) | Consistent |

## How to open it

1. Download the files into one folder.
2. In Protégé: **File > Open > `BCON-Extended.ttl`**.
3. **Reasoner > HermiT > Start reasoner**.

## SNOMED CT

SNOMED CT concept identifiers are used under the SNOMED International licence terms. Users in non-member countries may need an affiliate licence to use SNOMED CT in production systems.

## Credit

BCON v1.0 was created by Hui Zong (2024). Please cite both BCON and this repository when reusing BCON-Extended.
