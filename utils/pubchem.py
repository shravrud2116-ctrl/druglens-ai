"""Look up a molecule by name in PubChem.

PubChem is the US National Institutes of Health chemistry database, and its PUG
REST service answers over plain HTTP. We send only the name the user typed and
read back the structure, so the app never guesses a SMILES for a name.

Every failure is translated into a message that tells the user what happened and
what to try next: unknown name, no internet, or a busy service.
"""

from __future__ import annotations

from urllib.parse import quote

import requests

PUG_PROPERTY = (
    "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{name}"
    "/property/SMILES,ConnectivitySMILES,MolecularFormula,Title/JSON"
)
PUG_SMILES = (
    "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/smiles/{smiles}"
    "/property/Title,IUPACName,MolecularFormula,ConnectivitySMILES/JSON"
)
# PubChem asks API users to identify themselves.
HEADERS = {"User-Agent": "DrugLensAI/1.0 (educational project; local use)"}
TIMEOUT = 15


class PubChemError(RuntimeError):
    """A lookup problem already explained in plain English."""


def lookup_name(name: str) -> dict:
    """Return {'smiles','cid','title','formula'} for a molecule name.

    Raises PubChemError with a friendly message when the name is unknown, the
    network is down, or PubChem is temporarily unavailable.
    """
    cleaned = (name or "").strip()
    if not cleaned:
        raise PubChemError("Type a molecule name first, for example ibuprofen.")

    url = PUG_PROPERTY.format(name=quote(cleaned))
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.exceptions.Timeout as error:
        raise PubChemError(
            "PubChem did not answer in time. Check your internet connection and try again, "
            "or paste the molecule's SMILES instead."
        ) from error
    except requests.exceptions.RequestException as error:
        raise PubChemError(
            "I could not reach PubChem. This usually means there is no internet connection. "
            "You can still paste a SMILES string to analyse the molecule offline."
        ) from error

    if response.status_code == 404:
        raise PubChemError(
            f"PubChem has no compound called “{cleaned}”. Check the spelling, try a different "
            "name (for example the INN name like “paracetamol”), or paste a SMILES string."
        )
    if response.status_code >= 500:
        raise PubChemError(
            "PubChem is busy right now (server error). Please try again in a moment, or paste a "
            "SMILES string to work offline."
        )
    if not response.ok:
        raise PubChemError(
            f"PubChem returned an unexpected answer (HTTP {response.status_code}). Try again, or "
            "paste a SMILES string instead."
        )

    try:
        properties = response.json()["PropertyTable"]["Properties"][0]
    except (KeyError, IndexError, ValueError) as error:
        raise PubChemError(
            "PubChem's answer was not in the expected format. Please try again, or paste a SMILES "
            "string instead."
        ) from error

    smiles = properties.get("SMILES") or properties.get("ConnectivitySMILES")
    if not smiles:
        raise PubChemError(
            f"PubChem found “{cleaned}” but did not return a structure for it. Try another name or "
            "paste a SMILES string."
        )

    return {
        "smiles": smiles,
        "cid": properties.get("CID"),
        "title": properties.get("Title") or cleaned,
        "formula": properties.get("MolecularFormula", ""),
    }


def lookup_smiles(smiles: str) -> dict | None:
    """Ask PubChem for the name of a structure we already have.

    The SMILES comes from the user, so nothing has to be guessed. PubChem's
    answer gives a title, an IUPAC name and a CID. Returns None when PubChem
    does not know the structure or cannot be reached; the caller then keeps its
    own label and the analysis still works offline.
    """
    cleaned = (smiles or "").strip()
    if not cleaned:
        return None

    url = PUG_SMILES.format(smiles=quote(cleaned, safe=""))
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.exceptions.RequestException:
        return None
    if not response.ok:
        return None

    try:
        properties = response.json()["PropertyTable"]["Properties"][0]
    except (KeyError, IndexError, ValueError):
        return None

    title = (properties.get("Title") or "").strip()
    iupac = (properties.get("IUPACName") or "").strip()
    name = title or iupac
    if not name:
        return None
    return {
        "name": name,
        "title": title,
        "iupac": iupac,
        "cid": properties.get("CID"),
        "formula": properties.get("MolecularFormula", ""),
    }
