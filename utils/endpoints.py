"""Plain-English descriptions of the 12 Tox21 endpoints.

Tox21 is a US government programme (NIH, EPA, FDA) that ran the same 12 lab
assays on thousands of chemicals. Each endpoint is one assay. These are
explanations of what the assay measures — not results. Every probability shown
in the app is computed by the trained model.

"NR-" means nuclear receptor (a protein that switches genes on or off).
"SR-" means stress response (how a cell reacts to chemical stress).
"""

from __future__ import annotations

ENDPOINTS: list[str] = [
    "NR-AR",
    "NR-AR-LBD",
    "NR-AhR",
    "NR-Aromatase",
    "NR-ER",
    "NR-ER-LBD",
    "NR-PPAR-gamma",
    "SR-ARE",
    "SR-ATAD5",
    "SR-HSE",
    "SR-MMP",
    "SR-p53",
]

# short_label is what we show on charts; title and meaning are for the reader.
ENDPOINT_INFO: dict[str, dict[str, str]] = {
    "NR-AR": {
        "title": "Androgen receptor",
        "meaning": "Signals through the androgen receptor. Interference can disturb hormone signalling.",
    },
    "NR-AR-LBD": {
        "title": "Androgen receptor, ligand-binding domain",
        "meaning": "A narrower assay that looks only at the part of the androgen receptor where molecules bind.",
    },
    "NR-AhR": {
        "title": "Aryl hydrocarbon receptor",
        "meaning": "A sensor for certain pollutants. Switching it on can trigger detoxifying enzymes.",
    },
    "NR-Aromatase": {
        "title": "Aromatase",
        "meaning": "The enzyme that makes oestrogen. Blocking it changes hormone levels.",
    },
    "NR-ER": {
        "title": "Oestrogen receptor",
        "meaning": "Signals through the oestrogen receptor. Hormone-active chemicals can switch it on or off.",
    },
    "NR-ER-LBD": {
        "title": "Oestrogen receptor, ligand-binding domain",
        "meaning": "Looks only at the oestrogen receptor's binding pocket.",
    },
    "NR-PPAR-gamma": {
        "title": "PPAR-gamma",
        "meaning": "A receptor that controls fat and sugar metabolism. It is the target of diabetes drugs.",
    },
    "SR-ARE": {
        "title": "Antioxidant response element",
        "meaning": "A cell's defence switch against oxidative stress; it turns on protective enzymes.",
    },
    "SR-ATAD5": {
        "title": "ATAD5",
        "meaning": "A marker of DNA-damage response and genome instability.",
    },
    "SR-HSE": {
        "title": "Heat shock response",
        "meaning": "The cell's alarm when proteins misfold, for example after heat or chemical stress.",
    },
    "SR-MMP": {
        "title": "Mitochondrial membrane potential",
        "meaning": "A sign of mitochondrial health. Losing it can mean the cell is heading for death.",
    },
    "SR-p53": {
        "title": "p53 tumour suppressor",
        "meaning": "The cell's DNA-damage guard. Activation can stop the cell cycle or trigger cell death.",
    },
}
