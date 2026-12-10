"""The Lab Tools calculators.

Each function takes the numbers the user typed and returns a worked answer with
the arithmetic shown. There are no stored results: if you change an input, the
number changes, because it is calculated every time.

Formula weight uses RDKit's periodic table, so atomic weights are the standard
values the chemistry community uses (not rounded guesses).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from rdkit.Chem import GetPeriodicTable

_PERIODIC_TABLE = GetPeriodicTable()

# Element symbol: capital letter, optional second lowercase letter (Cl, Br, Mg).
_ELEMENT = re.compile(r"^[A-Z][a-z]?")
_NUMBER = re.compile(r"^\d+(?:\.\d+)?")


class FormulaError(ValueError):
    """A formula we could not read, with a message written for a person."""


@dataclass
class ElementShare:
    symbol: str
    name: str
    count: float
    atomic_weight: float
    subtotal: float  # count x atomic weight
    share_percent: float  # subtotal / total x 100


@lru_cache(maxsize=1)
def _valid_symbols() -> set[str]:
    """Every real element symbol RDKit's periodic table knows (1–118)."""
    return {_PERIODIC_TABLE.GetElementSymbol(number) for number in range(1, 119)}


def _element_weight(symbol: str) -> float:
    """Atomic weight from RDKit, or a clear error for unknown symbols."""
    if symbol not in _valid_symbols():
        raise FormulaError(
            f"'{symbol}' is not a chemical element I recognise. Element symbols are one "
            "capital letter and sometimes a lowercase letter, like C, Ca or Cl."
        )
    return float(_PERIODIC_TABLE.GetAtomicWeight(symbol))


def _element_name(symbol: str) -> str:
    try:
        return _PERIODIC_TABLE.GetElementName(symbol)
    except Exception:
        return symbol


def parse_formula(formula: str) -> dict[str, float]:
    """Read a formula into element counts.

    Supports brackets (Ca(OH)2, Al2(SO4)3, K4[Fe(CN)6]) and dot-separated parts
    such as the hydrate CuSO4.5H2O. Brackets must be balanced and every symbol
    must be a real element, otherwise you get a FormulaError explaining why.
    """
    text = (formula or "").replace(" ", "")
    if not text:
        raise FormulaError("Type a formula first, like C9H8O4 or Al2(SO4)3.")

    # Split hydrates on '.' or the middle dot '·'.
    parts = re.split(r"[.·]", text)
    total: dict[str, float] = {}

    for part in parts:
        if not part:
            raise FormulaError("There is an extra '.' in the formula. Join the parts or remove it.")

        # A leading number multiplies the whole part: 5H2O = five water molecules.
        multiplier = 1.0
        number_match = _NUMBER.match(part)
        if number_match:
            multiplier = float(number_match.group())
            part = part[number_match.end():]
            if not part:
                raise FormulaError("A number needs an element after it, like 5H2O.")

        stack: list[dict[str, float]] = [{}]
        index = 0
        while index < len(part):
            character = part[index]

            if character in "([":
                stack.append({})
                index += 1
                continue

            if character in ")]":
                if len(stack) == 1:
                    raise FormulaError(
                        f"The closing bracket '{character}' has no partner. Check that every "
                        "'(' has a ')' and every '[' has a ']'."
                    )
                group = stack.pop()
                index += 1
                number_match = _NUMBER.match(part[index:])
                factor = 1.0
                if number_match:
                    factor = float(number_match.group())
                    index += number_match.end()
                for symbol, count in group.items():
                    stack[-1][symbol] = stack[-1].get(symbol, 0.0) + count * factor
                continue

            element_match = _ELEMENT.match(part[index:])
            if not element_match:
                raise FormulaError(
                    f"I could not read '{character}' at position {index + 1}. Formulas use "
                    "element symbols, numbers and brackets only."
                )
            symbol = element_match.group()
            _element_weight(symbol)  # raises for unknown elements
            index += element_match.end()

            number_match = _NUMBER.match(part[index:])
            count = 1.0
            if number_match:
                count = float(number_match.group())
                index += number_match.end()
            stack[-1][symbol] = stack[-1].get(symbol, 0.0) + count

        if len(stack) > 1:
            raise FormulaError(
                "A bracket is still open at the end of the formula. Add the closing bracket."
            )

        for symbol, count in stack[0].items():
            total[symbol] = total.get(symbol, 0.0) + count * multiplier

    if not total:
        raise FormulaError("That formula does not contain any elements.")
    return total


def formula_weight(formula: str) -> dict:
    """Total molecular weight plus the contribution of each element."""
    counts = parse_formula(formula)
    total = sum(_element_weight(symbol) * count for symbol, count in counts.items())
    shares = [
        ElementShare(
            symbol=symbol,
            name=_element_name(symbol),
            count=count,
            atomic_weight=_element_weight(symbol),
            subtotal=_element_weight(symbol) * count,
            share_percent=(_element_weight(symbol) * count / total) * 100,
        )
        for symbol, count in counts.items()
    ]
    shares.sort(key=lambda share: share.subtotal, reverse=True)
    return {
        "formula": (formula or "").strip(),
        "total": total,
        "elements": shares,
        "element_count": len(shares),
    }


# ---------------------------------------------------------------------------
# Dilution calculator: C1 x V1 = C2 x V2
# ---------------------------------------------------------------------------
CONCENTRATION_UNITS = {"µM": 1e-6, "mM": 1e-3, "M": 1.0}
VOLUME_UNITS = {"µL": 1e-3, "mL": 1.0, "L": 1000.0}


def dilution_solve(
    c1: float | None,
    v1: float | None,
    c2: float | None,
    v2: float | None,
    concentration_unit: str = "mM",
    volume_unit: str = "mL",
) -> tuple[dict | None, str | None]:
    """Solve C1V1 = C2V2 for whichever box the user left empty.

    Returns (result, error). Exactly three values must be given.
    """
    values = {"C1": c1, "V1": v1, "C2": c2, "V2": v2}
    filled = {name: value for name, value in values.items() if value is not None}
    missing = [name for name, value in values.items() if value is None]

    if len(missing) != 1:
        return None, (
            "Leave exactly one box empty so I know what to calculate: C1, V1, C2 or V2. "
            "Three boxes must be filled."
        )

    for name, value in filled.items():
        if value is not None and value <= 0:
            return None, f"{name} must be greater than zero."

    target = missing[0]
    c_factor = CONCENTRATION_UNITS[concentration_unit]
    v_factor = VOLUME_UNITS[volume_unit]

    if target == "V2":
        answer = (c1 * c_factor * v1 * v_factor) / (c2 * c_factor) / v_factor
        equation = f"V2 = (C1 × V1) ÷ C2 = ({c1:g} × {v1:g}) ÷ {c2:g}"
    elif target == "C2":
        answer = (c1 * c_factor * v1 * v_factor) / (v2 * v_factor) / c_factor
        equation = f"C2 = (C1 × V1) ÷ V2 = ({c1:g} × {v1:g}) ÷ {v2:g}"
    elif target == "V1":
        answer = (c2 * c_factor * v2 * v_factor) / (c1 * c_factor) / v_factor
        equation = f"V1 = (C2 × V2) ÷ C1 = ({c2:g} × {v2:g}) ÷ {c1:g}"
    else:  # C1
        answer = (c2 * c_factor * v2 * v_factor) / (v1 * v_factor) / c_factor
        equation = f"C1 = (C2 × V2) ÷ V1 = ({c2:g} × {v2:g}) ÷ {v1:g}"

    unit = concentration_unit if target.startswith("C") else volume_unit
    result = {
        "solved_for": target,
        "answer": answer,
        "unit": unit,
        "equation": equation,
        "concentration_unit": concentration_unit,
        "volume_unit": volume_unit,
    }

    # If we now know both volumes, tell the user how much solvent to add.
    final_v = answer if target == "V2" else v2
    stock_v = answer if target == "V1" else v1
    if final_v is not None and stock_v is not None and final_v >= stock_v:
        result["solvent_to_add"] = final_v - stock_v
        result["solvent_unit"] = volume_unit
    return result, None


# ---------------------------------------------------------------------------
# Solution maker: grams = molarity x molar mass x litres
# ---------------------------------------------------------------------------
def solution_mass(molarity: float, molar_mass: float, volume_ml: float) -> tuple[dict | None, str | None]:
    """Mass to weigh out for a target molarity and volume."""
    if molarity <= 0:
        return None, "Target concentration must be greater than zero."
    if molar_mass <= 0:
        return None, "Molar mass must be greater than zero."
    if volume_ml <= 0:
        return None, "Volume must be greater than zero."

    litres = volume_ml / 1000.0
    moles = molarity * litres
    grams = moles * molar_mass
    return (
        {
            "grams": grams,
            "milligrams": grams * 1000.0,
            "moles": moles,
            "litres": litres,
            "molarity": molarity,
            "molar_mass": molar_mass,
            "volume_ml": volume_ml,
        },
        None,
    )
