"""Plain-word explanations for the hard words and lab tests used in the app.

The app shows each term with a dotted underline. A hover, a keyboard focus or a
tap shows the explanation in a small box; moving away or tapping elsewhere hides
it. The code is in app.py (`_GLOSSARY_JS`); this file only holds the words.

Rules for a new entry
---------------------
* The key is the exact text on screen; matching ignores case.
* Write the meaning for a first-year student: one or two short sentences, no
  new hard words.
* Keep it honest: say what the test measures, not what it proves.
"""

from __future__ import annotations

TERMS: dict[str, str] = {
    # --- the data and the lab tests ---
    "Tox21": "A US government programme that tested thousands of chemicals in lab tests. Its public results trained this app.",
    "assay": "A lab test that measures what a chemical does to a cell or a protein.",
    "assays": "Lab tests that measure what a chemical does to a cell or a protein.",
    "endpoint": "One lab test in Tox21, for example a receptor switch or a cell stress signal.",
    "endpoints": "The lab tests in Tox21, for example receptor switches or cell stress signals.",
    "activity": "The strength of the effect a chemical has in a lab test. Active means the test reacted.",
    "hit": "A chemical that made a lab test react. It is a lab signal, not proof of harm.",
    # --- the app itself ---
    "Large screen mode": "Bigger text and a simpler layout. It is on at the start; switch it off if you like the smaller view.",
    # --- model scores ---
    "ROC-AUC": "A score from 0.5 to 1. It says how well the model sorts active from inactive molecules. 0.5 is a coin toss; 1 is perfect.",
    "F1": "A score from 0 to 1 that balances two things: finding the active molecules, and not marking inactive ones as active.",
    "accuracy": "The share of test molecules the model labelled correctly. A lazy model can score high, so read ROC-AUC too.",
    "median": "The middle value when the numbers are put in order. Half are above it and half are below.",
    "calibration": "A check that a stated chance matches real life: of the molecules the model calls 70% likely, about 70 in 100 should be active.",
    "probability": "The model's estimated chance, from 0 to 1, that a molecule is active in that lab test.",
    "confidence": "How sure the model is about its own answer. It is not a guarantee.",
    "baseline": "A simple reference answer to beat, such as always guessing the most common result.",
    # --- chemistry ---
    "SMILES": "A line of text that describes a molecule's structure, like a recipe of atoms and bonds.",
    "fingerprint": "A long list of yes/no facts about a molecule's structure. The models read this list, not the picture.",
    "fingerprints": "Long lists of yes/no facts about a molecule's structure. The models read these lists, not the picture.",
    "drug-likeness": "How much a molecule looks like a known oral drug, judged by simple rules on size, grease and bonds.",
    "Lipinski": "The Rule of 5: four simple cut-offs (size, grease, two bond counts) that many oral drugs pass.",
    "Rule of 5": "Four simple cut-offs (size, grease, two bond counts) that many oral drugs pass. It is a guide, not a law.",
    "Veber": "Two simple rules on flexibility and polarity that many oral drugs pass.",
    "QED": "Quantitative Estimate of Drug-likeness: a score from 0 to 1 built from eight simple properties.",
    "PAINS": "Structure patterns that often make a chemical give false signals in lab tests.",
    "logP": "How much a molecule prefers oil over water. High means greasy, low means water-loving.",
    "conformer": "One possible 3D shape of a molecule. Real molecules bend and move between many shapes.",
    "conformers": "Possible 3D shapes of a molecule. Real molecules bend and move between many shapes.",
    "scaffold": "The core ring shape of a molecule, without its outer branches.",
    "scaffolds": "Core ring shapes of molecules, without their outer branches.",
    "scaffold split": "A test where molecules with a new core shape are kept out of training, so the model meets truly new chemistry.",
    "hydrogen bond": "A weak link between a hydrogen atom and a nearby oxygen or nitrogen. It holds molecules and drugs to targets.",
    "solubility": "How well a molecule dissolves in water. Poor solubility can stop a drug from working.",
    "false positive": "A lab signal that looks active but is not real, often caused by the test itself.",
    "false negatives": "Active molecules that the model marks as inactive. They are missed hits.",
    # --- the method ---
    "Random Forest": "A model made of many decision trees. Each tree votes and the average vote is the answer.",
    "training set": "The molecules the model learned from. The test set is different and is used only to check it.",
    "test set": "Molecules kept out of training, used once to measure how well the model works.",
    "overfitting": "When a model memorises the training molecules and fails on new ones.",
    "seed": "A fixed number that makes a random choice repeatable, so anyone can get the same result.",
}

__all__ = ["TERMS"]
