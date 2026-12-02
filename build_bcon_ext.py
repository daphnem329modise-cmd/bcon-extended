"""Build BCON-Extended (Option A) from the original BCON v1.0 OWL/XML file.

Outputs:
  BCON-Extended.ttl          fixed + extended ontology (original BCON IRIs kept)
  onco_bcon_alignment.ttl    links the OncoKG pipeline namespace (onco:) to BCON-Extended
  consistency_tests.csv      original BCON vs BCON-Extended on clinically realistic cases
  metrics.csv                ontology metrics before/after
Run: python3 build_bcon_ext.py
"""
import csv, xml.etree.ElementTree as ET
from collections import defaultdict

BCON = "http://www.semanticweb.org/zonghui/ontologies/2024/0/BCON#"
X = "https://daphnem329modise-cmd.github.io/bcon-extended/bcon-ext#"
ONCO = "http://onco-kg.example.org/ontology#"
NCIT = "http://purl.obolibrary.org/obo/NCIT_"
LOINC = "http://loinc.org/rdf/"
OWLNS = {"o": "http://www.w3.org/2002/07/owl#"}

# ---------------------------------------------------------------- read BCON
root = ET.parse("BCON.owl").getroot()
nm = lambda e: e.get("IRI").lstrip("#")
orig_classes = sorted({nm(c) for c in root.iter("{http://www.w3.org/2002/07/owl#}Class") if c.get("IRI")})
orig_sub = [(nm(s.findall("o:Class", OWLNS)[0]), nm(s.findall("o:Class", OWLNS)[1]))
            for s in root.findall("o:SubClassOf", OWLNS)]
orig_dis = [[nm(c) for c in d.findall("o:Class", OWLNS)] for d in root.findall("o:DisjointClasses", OWLNS)]

def B(n): return ("B", n)   # original BCON class
def N(n): return ("X", n)   # new BCON-Extended class
def iri(t): return "<" + (BCON if t[0] == "B" else X) + t[1] + ">"

# ------------------------------------------------------- FIXES to hierarchy
sub = {B(c): B(p) for c, p in orig_sub}           # each BCON class has one parent
change = defaultdict(list)                        # class -> list of change notes
fixlog = []                                       # (id, problem, fix, affected)

def reparent(child, new_parent, fid):
    sub[child] = new_parent

# New upper level (FIX-2): stop making non-disease categories subclasses of Breast_Cancer
UPPER = {
    "Disease": "A pathological condition. Upper-level grouping added in BCON-Extended.",
    "Health_Care_Activity": "A clinical intervention or procedure (treatment, screening, prevention, reconstruction).",
    "Clinical_Attribute": "A measurable or observable characteristic of a patient or tumour (biomarker, stage, risk factor).",
    "Anatomical_Entity": "A part of the body or tissue.",
    "Patient_Data_Entity": "A record-level entity that carries patient data (patient, case, diagnosis, specimen).",
    "Drug": "A pharmacological agent used in cancer therapy.",
    "Biomarker_Target": "A gene or gene product whose status is measured as a biomarker (e.g. ESR1, PGR, ERBB2).",
}
for u in UPPER: sub[N(u)] = None
sub[B("Breast_Cancer")] = N("Disease")
for c, up in [("Breast_Cancer_Treatment", "Health_Care_Activity"), ("Breast_Cancer_Screening", "Health_Care_Activity"),
              ("Breast_Cancer_Prevention", "Health_Care_Activity"), ("Breast_Reconstruction", "Health_Care_Activity"),
              ("Breast_Cancer_Biomarker", "Clinical_Attribute"), ("Breast_Cancer_Stage", "Clinical_Attribute"),
              ("Breast_Cancer_Risk_Factors", "Clinical_Attribute"), ("Breast_Tissue", "Anatomical_Entity")]:
    sub[B(c)] = N(up)
    change[B(c)].append(f"FIX-2: moved from Breast_Cancer to {up}; a {c.replace('_',' ').lower()} is not a kind of breast cancer.")
fixlog.append(("FIX-2", "Eight non-disease categories (biomarker, stage, treatment, screening, prevention, risk factors, tissue, reconstruction) are subclasses of Breast_Cancer, so e.g. every mammography is inferred to be a breast cancer.",
               "Added an upper level (Disease, Health_Care_Activity, Clinical_Attribute, Anatomical_Entity) and moved the categories under it; only disease categories remain under Breast_Cancer.", 8))

# FIX-1: therapies were under Breast_Reconstruction (which is disjoint with Treatment)
for c in ["Chemotherapy", "Hormone_Therapy", "Immunotherapy", "Radiation_Therapy", "Targeted_Therapy"]:
    sub[B(c)] = B("Breast_Cancer_Treatment")
    change[B(c)].append("FIX-1: parent changed from Breast_Reconstruction to Breast_Cancer_Treatment.")
fixlog.append(("FIX-1", "Chemotherapy, hormone, immuno-, radiation and targeted therapy are subclasses of Breast_Reconstruction, which is declared disjoint with Breast_Cancer_Treatment; recording chemotherapy as a treatment makes the ontology inconsistent.",
               "Re-parented the five therapies under Breast_Cancer_Treatment.", 5))

# FIX-3: Surgery disjoint with Lumpectomy/Mastectomy -> Surgery is their parent
sub[B("Lumpectomy")] = B("Surgery"); sub[B("Mastectomy")] = B("Surgery")
for c in ["Lumpectomy", "Mastectomy"]:
    change[B(c)].append("FIX-3: now a subclass of Surgery (was disjoint with Surgery).")
fixlog.append(("FIX-3", "Lumpectomy and Mastectomy are declared disjoint with Surgery, so no lumpectomy can be a surgery.",
               "Made Surgery the parent of Lumpectomy and Mastectomy; kept Lumpectomy and Mastectomy disjoint with each other.", 3))

# FIX-4: Breast_Cancer_Type mixes histology with clinical context
sub[B("Male_Breast_Cancer")] = B("Breast_Cancer"); sub[B("Recurrent_Breast_Cancer")] = B("Breast_Cancer")
sub[B("Inflammatory_Breast_Cancer")] = B("Breast_Cancer")
for c in ["Male_Breast_Cancer", "Recurrent_Breast_Cancer", "Inflammatory_Breast_Cancer"]:
    change[B(c)].append("FIX-4: moved out of Breast_Cancer_Type and removed from the histological-type disjointness axiom; it describes patient sex, disease course or clinical presentation, not histology, and co-occurs with ductal or lobular histology.")
fixlog.append(("FIX-4", "Male, recurrent and inflammatory breast cancer are declared disjoint with invasive ductal carcinoma, although most male and inflammatory breast cancers are ductal and a recurrence keeps its histology.",
               "Kept only histological types (DCIS, IDC, ILC, metaplastic) under Breast_Cancer_Type and mutually disjoint; moved the other three directly under Breast_Cancer.", 3))

# FIX-7 (subtype disjointness) and FIX-8 (top-level disjointness) handled in disjoint sets below
# New subclasses for receptor status
sub[N("Estrogen_Receptor_Status")] = B("Hormone_Receptor_Status_(ER,_PR)")
sub[N("Progesterone_Receptor_Status")] = B("Hormone_Receptor_Status_(ER,_PR)")
# Intrinsic vs IHC-defined subtypes (FIX-7)
sub[N("Intrinsic_Molecular_Subtype")] = B("Breast_Cancer_Subtype")
sub[N("Receptor_Defined_Subtype")] = B("Breast_Cancer_Subtype")
for c in ["Luminal_A", "Luminal_B", "Basal-like", "Claudin-low"]:
    sub[B(c)] = N("Intrinsic_Molecular_Subtype")
    change[B(c)].append("FIX-7: grouped under Intrinsic_Molecular_Subtype; disjoint only with other intrinsic subtypes.")
for c in ["HER2-positive", "Triple-negative"]:
    sub[B(c)] = N("Receptor_Defined_Subtype")
    change[B(c)].append("FIX-7: grouped under Receptor_Defined_Subtype (ER/PR/HER2 immunohistochemistry); no longer disjoint with intrinsic subtypes.")
fixlog.append(("FIX-7", "All six subtypes are mutually disjoint, but HER2-positive and triple-negative are immunohistochemistry categories that overlap the gene-expression (intrinsic) subtypes: Luminal B tumours can be HER2-positive and most basal-like tumours are triple-negative.",
               "Split subtypes into Intrinsic_Molecular_Subtype {Luminal A, Luminal B, Basal-like, Claudin-low} and Receptor_Defined_Subtype {HER2-positive, Triple-negative}, each disjoint only within its own group.", 6))
fixlog.append(("FIX-8", "Breast_Cancer_Type, Breast_Cancer_Subtype and Breast_Cancer_Metastasis are mutually disjoint, so a metastatic invasive ductal carcinoma of luminal A subtype cannot be represented.",
               "Removed the disjointness between these three disease axes; kept disjointness between disease, activities, attributes and anatomy.", 3))

# Patient-data layer
for c in ["Patient", "Case", "Diagnosis", "Biospecimen"]:
    sub[N(c)] = N("Patient_Data_Entity")

# ---------------------------------------------------------- disjointness
dis = []
for s in orig_dis:
    S = set(s)
    if "Breast_Cancer_Biomarker" in S:      # FIX-8 / FIX-2: replaced by upper-level disjointness
        continue
    if "Basal-like" in S:                   # FIX-7
        continue
    if "Surgery" in S:                      # FIX-3
        dis.append([B("Lumpectomy"), B("Mastectomy")]); continue
    if "Invasive_Ductal_Carcinoma" in S:    # FIX-4
        dis.append([B(c) for c in ["Ductal_Carcinoma_In_Situ", "Invasive_Ductal_Carcinoma", "Invasive_Lobular_Carcinoma", "Metaplastic_Breast_Cancer"]]); continue
    dis.append([B(c) for c in s])
dis.append([B(c) for c in ["Luminal_A", "Luminal_B", "Basal-like", "Claudin-low"]])
dis.append([B("HER2-positive"), B("Triple-negative")])
dis.append([N("Estrogen_Receptor_Status"), N("Progesterone_Receptor_Status")])
dis.append([N(c) for c in ["Disease", "Health_Care_Activity", "Clinical_Attribute", "Anatomical_Entity", "Patient_Data_Entity", "Drug", "Biomarker_Target"]])
dis.append([B(c) for c in ["Breast_Cancer_Biomarker", "Breast_Cancer_Stage", "Breast_Cancer_Risk_Factors"]])
dis.append([B(c) for c in ["Breast_Cancer_Treatment", "Breast_Cancer_Screening"]])
dis.append([N(c) for c in ["Patient", "Case", "Diagnosis", "Biospecimen"]])

# --------------------------------------------------------- labels & notes
def clean(n):
    n = n.split("_(")[0]
    return n.replace("_-_", " – ").replace("_", " ")
label = {}
for c in orig_classes: label[B(c)] = clean(c)
label.update({B("Breast_Cancer_Risk_Factors"): "Breast cancer risk factor",
              B("Stage_II_-_Locally_advanced_breast_cancer"): "Stage II breast cancer",
              B("Stage_III_-_Advanced_breast_cancer"): "Stage III (locally advanced) breast cancer",
              B("Stage_I_-_Early-stage_breast_cancer"): "Stage I (early-stage) breast cancer",
              B("Stage_IV_-_Metastatic_breast_cancer"): "Stage IV (metastatic) breast cancer",
              B("Stage_0_-_Carcinoma_in_situ"): "Stage 0 (carcinoma in situ)",
              B("Hormone_Receptor_Status_(ER,_PR)"): "Hormone receptor status",
              B("Genetic_Mutations_(e.g.,_BRCA1,_BRCA2)"): "Germline genetic mutation",
              B("Genomic_Alterations_(e.g.,_TP53_mutation)"): "Tumour genomic alteration",
              B("Hormonal_Factors_(e.g.,_early_menstruation,_late_menopause)"): "Hormonal factor",
              B("Magnetic_Resonance_Imaging_(MRI)"): "Breast MRI",
              B("Invasive_Ductal_Carcinoma"): "Invasive ductal carcinoma (invasive breast carcinoma of no special type)"})
for k, v in [("Genetic_Mutations_(e.g.,_BRCA1,_BRCA2)", "BRCA1, BRCA2"), ("Genomic_Alterations_(e.g.,_TP53_mutation)", "TP53 mutation"),
             ("Hormonal_Factors_(e.g.,_early_menstruation,_late_menopause)", "early menstruation, late menopause"),
             ("Hormone_Receptor_Status_(ER,_PR)", "ER, PR"), ("Magnetic_Resonance_Imaging_(MRI)", "MRI")]:
    change[B(k)].append(f"FIX-6: the example ('{v}') was embedded in the class name; moved to skos:example and a clean rdfs:label added. IRI kept for backward compatibility.")
change[B("Stage_II_-_Locally_advanced_breast_cancer")].append(
    "FIX-5: the original name calls Stage II 'locally advanced'; in AJCC staging, locally advanced breast cancer corresponds mainly to Stage III. Label corrected; IRI kept for backward compatibility.")
change[B("Stage_III_-_Advanced_breast_cancer")].append("FIX-5: label made explicit as locally advanced (Stage III).")
fixlog.append(("FIX-5", "Stage II is named 'Locally advanced breast cancer'; locally advanced disease corresponds mainly to Stage III.",
               "Corrected the rdfs:label of Stage II and Stage III; kept the original IRIs.", 2))
fixlog.append(("FIX-6", "No class has a label, definition or link to a standard terminology; five class names embed examples (e.g. 'Genetic_Mutations_(e.g.,_BRCA1,_BRCA2)').",
               "Added rdfs:label to every class, skos:example for embedded examples, NCIt, SNOMED CT and LOINC mappings and ICD-O-3 morphology codes where verified.", 66))

examples = {"Genetic_Mutations_(e.g.,_BRCA1,_BRCA2)": ["BRCA1 mutation", "BRCA2 mutation"],
            "Genomic_Alterations_(e.g.,_TP53_mutation)": ["TP53 mutation"],
            "Hormonal_Factors_(e.g.,_early_menstruation,_late_menopause)": ["early menstruation", "late menopause"],
            "Hormone_Receptor_Status_(ER,_PR)": ["oestrogen receptor (ER) status", "progesterone receptor (PR) status"]}

# Standards links: ONLY codes verified against NCIt mirrors in this project
exact = {"Invasive_Ductal_Carcinoma": "C4194", "Invasive_Lobular_Carcinoma": "C7950",
         "Ductal_Carcinoma_In_Situ": "C2924", "Inflammatory_Breast_Cancer": "C4001", "Triple-negative": "C71732"}
close = {"Breast_Cancer": "C4872", "Metaplastic_Breast_Cancer": "C5164"}
icdo = {"Invasive_Ductal_Carcinoma": "8500/3", "Invasive_Lobular_Carcinoma": "8520/3", "Ductal_Carcinoma_In_Situ": "8500/2",
        "Inflammatory_Breast_Cancer": "8530/3", "Metaplastic_Breast_Cancer": "8575/3"}
SCT = "http://snomed.info/id/"
sct_exact = {"Breast_Cancer": "254837009", "Invasive_Ductal_Carcinoma": "408643008", "Invasive_Lobular_Carcinoma": "278054005",
             "Ductal_Carcinoma_In_Situ": "109889007", "Inflammatory_Breast_Cancer": "254840009", "Triple-negative": "706970001",
             "Metaplastic_Breast_Cancer": "763479005", "Mammography": "71651007", "Lumpectomy": "392021009",
             "Chemotherapy": "367336001", "Hormone_Therapy": "169413002", "Immunotherapy": "76334006",
             "Breast_Reconstruction": "33496007"}
sct_close = {"Radiation_Therapy": "108290001", "Surgery": "387713003", "Targeted_Therapy": "1255831008",
             "Breast_Cancer_Screening": "268547008", "Family_History": "313102001"}
loinc = {N("Estrogen_Receptor_Status"): "85337-4", N("Progesterone_Receptor_Status"): "85339-0", B("HER2_Expression"): "85319-2"}

new_labels = {N("Disease"): "Disease", N("Health_Care_Activity"): "Health care activity", N("Clinical_Attribute"): "Clinical attribute",
              N("Anatomical_Entity"): "Anatomical entity", N("Patient_Data_Entity"): "Patient data entity", N("Drug"): "Drug",
              N("Biomarker_Target"): "Biomarker target (gene or protein)", N("Patient"): "Patient", N("Case"): "Case",
              N("Diagnosis"): "Diagnosis", N("Biospecimen"): "Biospecimen",
              N("Estrogen_Receptor_Status"): "Oestrogen receptor status", N("Progesterone_Receptor_Status"): "Progesterone receptor status",
              N("Intrinsic_Molecular_Subtype"): "Intrinsic (gene-expression) molecular subtype",
              N("Receptor_Defined_Subtype"): "Receptor-defined (immunohistochemical) subtype"}
new_defs = dict(UPPER)
new_defs.update({"Patient": "A person whose cancer data are recorded.", "Case": "A record grouping the data of one patient episode in a source dataset.",
                 "Diagnosis": "A clinical record stating the cancer diagnosed in a case, with its codes, stage and site.",
                 "Biospecimen": "A sample of tissue or fluid taken from a patient.",
                 "Estrogen_Receptor_Status": "The result of testing a breast tumour for oestrogen receptor expression.",
                 "Progesterone_Receptor_Status": "The result of testing a breast tumour for progesterone receptor expression.",
                 "Intrinsic_Molecular_Subtype": "A breast cancer subtype defined by gene-expression profiling (e.g. PAM50).",
                 "Receptor_Defined_Subtype": "A breast cancer subtype defined by ER, PR and HER2 immunohistochemistry results."})
label.update(new_labels)

# --------------------------------------------------------- properties
obj_props = [  # name, domain (bconx), range (term), label
    ("hasCase", N("Patient"), N("Case"), "has case"),
    ("hasDiagnosis", None, N("Diagnosis"), "has diagnosis"),
    ("hasBiospecimen", None, N("Biospecimen"), "has biospecimen"),
    ("hasStage", None, B("Breast_Cancer_Stage"), "has stage"),
    ("hasCarcinomaType", None, B("Breast_Cancer"), "has carcinoma type"),
    ("hasPrimarySite", None, N("Anatomical_Entity"), "has primary site"),
    ("hasBiomarkerFinding", None, B("Breast_Cancer_Biomarker"), "has biomarker finding"),
    ("aboutBiomarker", B("Breast_Cancer_Biomarker"), N("Biomarker_Target"), "about biomarker"),
    ("hasTreatmentOption", None, B("Breast_Cancer_Treatment"), "has treatment option"),
    ("usesDrug", B("Breast_Cancer_Treatment"), N("Drug"), "uses drug"),
]
data_props = [("patientId", "patient identifier"), ("caseId", "case identifier"), ("ageAtDiagnosis", "age at diagnosis"),
              ("vitalStatus", "vital status"), ("hasMorphologyCode", "ICD-O-3 morphology code"),
              ("hasTopologyCode", "ICD-O-3 topography code"), ("biomarkerStatus", "biomarker status"),
              ("treatmentType", "treatment type"), ("drugName", "drug name"), ("stageLabel", "stage label"),
              ("hasLOINCCode", "LOINC code"), ("specimenType", "specimen type")]

# --------------------------------------------------------- write Turtle
def lit(s): return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
all_classes = sorted(set(sub) | {B(c) for c in orig_classes}, key=lambda t: (t[0], t[1]))

L = ["@prefix owl: <http://www.w3.org/2002/07/owl#> .", "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
     "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .", "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
     "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .", "@prefix dcterms: <http://purl.org/dc/terms/> .",
     "@prefix prov: <http://www.w3.org/ns/prov#> .", f"@prefix bconx: <{X}> .", f"@prefix ncit: <{NCIT}> .", ""]
L += ["<https://daphnem329modise-cmd.github.io/bcon-extended/bcon-ext> a owl:Ontology ;",
      '    dcterms:title "BCON-Extended: a corrected and extended Breast Cancer Ontology for carcinoma data integration"@en ;',
      '    dcterms:description "Derived from BCON v1.0 (Hui Zong, 2024, BioPortal). Keeps all 66 original BCON class IRIs, corrects modelling errors (see skos:changeNote, codes FIX-1 to FIX-8), adds labels, standards mappings (NCIt, SNOMED CT, LOINC, ICD-O-3), an upper level, object and data properties, and a patient-data layer used by the OncoKG knowledge graph."@en ;',
      "    prov:wasDerivedFrom <http://www.semanticweb.org/zonghui/ontologies/2024/0/BCON> ;",
      '    owl:versionInfo "1.1" .', ""]
L += ["bconx:icdo3Morphology a owl:AnnotationProperty ; rdfs:label \"ICD-O-3 morphology code\"@en .", ""]

defs_by = {N(k): v for k, v in new_defs.items()}
for c in all_classes:
    parts = [f"{iri(c)} a owl:Class"]
    p = sub.get(c)
    if p: parts.append(f"rdfs:subClassOf {iri(p)}")
    parts.append(f"rdfs:label {lit(label[c])}@en")
    if c in defs_by: parts.append(f"skos:definition {lit(defs_by[c])}@en")
    if c[0] == "B" and c[1] in examples:
        for e in examples[c[1]]: parts.append(f"skos:example {lit(e)}@en")
    if c[0] == "B" and c[1] in exact: parts.append(f"skos:exactMatch ncit:{exact[c[1]]}")
    if c[0] == "B" and c[1] in close: parts.append(f"skos:closeMatch ncit:{close[c[1]]}")
    if c[0] == "B" and c[1] in icdo: parts.append(f"bconx:icdo3Morphology {lit(icdo[c[1]])}")
    if c[0] == "B" and c[1] in sct_exact: parts.append(f"skos:exactMatch <{SCT}{sct_exact[c[1]]}>")
    if c[0] == "B" and c[1] in sct_close: parts.append(f"skos:closeMatch <{SCT}{sct_close[c[1]]}>")
    if c in loinc: parts.append(f"skos:closeMatch <{LOINC}{loinc[c]}>")
    if c[0] == "B": parts.append(f"rdfs:isDefinedBy <http://www.semanticweb.org/zonghui/ontologies/2024/0/BCON>")
    for note in change[c]: parts.append(f"skos:changeNote {lit(note)}@en")
    L.append(" ;\n    ".join(parts) + " .\n")

for i, s in enumerate(dis):
    L.append("[] a owl:AllDisjointClasses ; owl:members ( " + " ".join(iri(c) for c in s) + " ) .")
L.append("")
for name, d, r, lab in obj_props:
    parts = [f"bconx:{name} a owl:ObjectProperty", f"rdfs:label {lit(lab)}@en"]
    if d: parts.append(f"rdfs:domain {iri(d)}")
    if r: parts.append(f"rdfs:range {iri(r)}")
    L.append(" ;\n    ".join(parts) + " .\n")
for name, lab in data_props:
    L.append(f"bconx:{name} a owl:DatatypeProperty ;\n    rdfs:label {lit(lab)}@en .\n")
open("BCON-Extended.ttl", "w").write("\n".join(L))

# --------------------------------------------------------- alignment file
A = L[:9] + [f"@prefix onco: <{ONCO}> .", "",
     "<https://daphnem329modise-cmd.github.io/bcon-extended/onco-bcon-alignment> a owl:Ontology ;",
     "    owl:imports <https://daphnem329modise-cmd.github.io/bcon-extended/bcon-ext> ;",
     '    rdfs:comment "Aligns the OncoKG pipeline vocabulary (onco:) to BCON-Extended without changing pipeline code or SPARQL queries. Load together with onco_kg_ontology.ttl and BCON-Extended.ttl."@en .', ""]
eq = [("Patient", N("Patient")), ("Case", N("Case")), ("Diagnosis", N("Diagnosis")), ("Biospecimen", N("Biospecimen")),
      ("Drug", N("Drug")), ("Biomarker", N("Biomarker_Target"))]
sc = [("BiomarkerFinding", B("Breast_Cancer_Biomarker")), ("Stage", B("Breast_Cancer_Stage")),
      ("TreatmentOption", B("Breast_Cancer_Treatment")), ("CarcinomaType", B("Breast_Cancer")),
      ("AnatomicalSite", N("Anatomical_Entity"))]
for o, t in eq: A.append(f"onco:{o} owl:equivalentClass {iri(t)} .")
for o, t in sc: A.append(f"onco:{o} rdfs:subClassOf {iri(t)} .")
A.append("")
for name, *_ in obj_props:
    if name == "usesDrug": continue
    A.append(f"onco:{name} rdfs:subPropertyOf bconx:{name} .")
for name, _ in data_props:
    A.append(f"onco:{name} rdfs:subPropertyOf bconx:{name} .")
open("onco_bcon_alignment.ttl", "w").write("\n".join(A) + "\n")

# --------------------------------------------------------- mini reasoner
def ancestors(c, parents):
    out = set()
    stack = [c]
    while stack:
        x = stack.pop()
        if x in out: continue
        out.add(x)
        stack.extend(parents.get(x, []))
    return out

orig_par = defaultdict(list)
for c, p in orig_sub: orig_par[B(c)].append(B(p))
ext_par = defaultdict(list)
for c, p in sub.items():
    if p: ext_par[c].append(p)
orig_dis_t = [[B(c) for c in s] for s in orig_dis]

def clash(types, parents, disjoint):
    anc = set().union(*(ancestors(t, parents) for t in types))
    for s in disjoint:
        hit = [c for c in s if c in anc]
        if len(hit) >= 2: return f"{label.get(hit[0], hit[0][1])} ⊓ {label.get(hit[1], hit[1][1])} disjoint"
    return ""

# every class satisfiable on its own?
for name, par, dj, classes in [("original", orig_par, orig_dis_t, [B(c) for c in orig_classes]),
                               ("extended", ext_par, dis, all_classes)]:
    bad = [c for c in classes if clash([c], par, dj)]
    print(name, "unsatisfiable classes:", bad)

tests = [  # description, types, clinically valid?
    ("Chemotherapy recorded as a breast cancer treatment", ["Chemotherapy", "Breast_Cancer_Treatment"], True),
    ("Targeted therapy (e.g. trastuzumab) recorded as a treatment", ["Targeted_Therapy", "Breast_Cancer_Treatment"], True),
    ("Mastectomy recorded as a surgery", ["Mastectomy", "Surgery"], True),
    ("Male patient with invasive ductal carcinoma", ["Male_Breast_Cancer", "Invasive_Ductal_Carcinoma"], True),
    ("Recurrent invasive lobular carcinoma", ["Recurrent_Breast_Cancer", "Invasive_Lobular_Carcinoma"], True),
    ("Inflammatory breast cancer of ductal histology", ["Inflammatory_Breast_Cancer", "Invasive_Ductal_Carcinoma"], True),
    ("Luminal B tumour that is HER2-positive", ["Luminal_B", "HER2-positive"], True),
    ("Basal-like tumour that is triple-negative", ["Basal-like", "Triple-negative"], True),
    ("Invasive ductal carcinoma of Luminal A subtype", ["Invasive_Ductal_Carcinoma", "Luminal_A"], True),
    ("Metastatic invasive ductal carcinoma", ["Invasive_Ductal_Carcinoma", "Breast_Cancer_Metastasis"], True),
    ("Mammography classified as a breast cancer (should be rejected)", ["Mammography", "Breast_Cancer"], False),
    ("Stage I and Stage IV at once (should be rejected)", ["Stage_I_-_Early-stage_breast_cancer", "Stage_IV_-_Metastatic_breast_cancer"], False),
    ("Lumpectomy and mastectomy at once (should be rejected)", ["Lumpectomy", "Mastectomy"], False),
    ("Ductal and lobular invasive histology at once (should be rejected)", ["Invasive_Ductal_Carcinoma", "Invasive_Lobular_Carcinoma"], False),
    ("Chemotherapy classified as a breast cancer (should be rejected)", ["Chemotherapy", "Breast_Cancer"], False),
]
rows = []
for d, ts, valid in tests:
    T = [B(t) for t in ts]
    o = clash(T, orig_par, orig_dis_t); e = clash(T, ext_par, dis)
    oc = (o == "") == valid; ec = (e == "") == valid
    rows.append([d, "valid" if valid else "invalid", "accepted" if not o else "rejected", "correct" if oc else "WRONG",
                 "accepted" if not e else "rejected", "correct" if ec else "WRONG", o, e])
with open("consistency_tests.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Test case", "Clinically", "BCON v1.0", "BCON verdict", "BCON-Extended", "BCON-Ext verdict", "BCON clash", "BCON-Ext clash"]); w.writerows(rows)
for r in rows: print(r[:6])
print("BCON correct:", sum(r[3] == "correct" for r in rows), "/", len(rows), " BCON-Ext correct:", sum(r[5] == "correct" for r in rows), "/", len(rows))

# --------------------------------------------------------- metrics
txt = open("BCON-Extended.ttl").read()
m = [("Classes", len(orig_classes), len(all_classes)),
     ("SubClassOf axioms", len(orig_sub), sum(1 for c in all_classes if sub.get(c))),
     ("Disjointness axioms", len(orig_dis), len(dis)),
     ("Object properties", 0, len(obj_props)), ("Data properties", 0, len(data_props)),
     ("Classes with rdfs:label", 0, len(all_classes)), ("Classes with definition", 0, len(defs_by)),
     ("NCIt mappings", 0, len(exact) + len(close)), ("SNOMED CT mappings", 0, len(sct_exact) + len(sct_close)), ("LOINC mappings", 0, len(loinc)), ("ICD-O-3 codes", 0, len(icdo)),
     ("Documented corrections (change notes)", 0, txt.count("skos:changeNote"))]
with open("metrics.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Metric", "BCON v1.0", "BCON-Extended"]); w.writerows(m)
for r in m: print(r)
with open("fixlog.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ID", "Problem in BCON v1.0", "Correction in BCON-Extended", "Classes affected"])
    w.writerows(sorted(fixlog))

# --------------------------------------------------------- Protégé demo individuals (valid clinical cases)
T = L[:9] + ["@prefix t: <https://daphnem329modise-cmd.github.io/bcon-extended/bcon-test#> .", "",
     "<https://daphnem329modise-cmd.github.io/bcon-extended/bcon-test> a owl:Ontology ;",
     '    rdfs:comment "Ten clinically valid cases. Load with BCON.owl: HermiT reports the ontology inconsistent. Load with BCON-Extended.ttl: consistent."@en .', ""]
for i, (d, ts, valid) in enumerate(tests, 1):
    if not valid: continue
    types = ", ".join(iri(B(t)) for t in ts)
    T.append(f"t:case{i:02d} a owl:NamedIndividual, {types} ;\n    rdfs:label {lit(d)}@en .\n")
open("test_valid_cases.ttl", "w").write("\n".join(T))
open("catalog-v001.xml", "w").write("""<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<catalog prefer="public" xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <uri name="https://daphnem329modise-cmd.github.io/bcon-extended/bcon-ext" uri="BCON-Extended.ttl"/>
</catalog>
""")
