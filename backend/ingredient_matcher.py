"""Conservative parsing and matching for GreatChef's flat ingredient strings."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Iterable


# Deliberately small and explicit; unknown transliterations are left unchanged.
ALIASES = {
    "aloo": "potato",
    "potatoes": "potato",
    "dhania": "coriander",
    "jeera": "cumin seeds",
    "matar": "green peas",
    "karela": "bitter gourd",
    "pavakkai": "bitter gourd",
    "haldi": "turmeric",
    "hing": "asafoetida",
    "gajjar": "carrot",
    "palak": "spinach",
    "methi": "fenugreek",
    "amchur": "dry mango powder",
    "capsicum": "bell pepper",
    "dahi": "curd",
    "yogurt": "curd",
    "vellai poosanikai": "ash gourd",
    "white pumpkin": "ash gourd",
    "ash gourd": "ash gourd",
    "tomatoes": "tomato",
    "onions": "onion",
    "chillies": "chilli",
    "chilies": "chilli",
}

_DESCRIPTORS = {
    "black",
    "chopped",
    "coarsely chopped",
    "dried",
    "dry",
    "finely chopped",
    "fresh",
    "homemade",
    "peeled",
    "roughly chopped",
    "split",
    "thin",
    "thinly sliced",
    "unsalted",
    "white",
    "whole",
}

_NOTE_STARTS = (
    "adjust",
    "as needed",
    "as required",
    "as per",
    "boiled",
    "chopped",
    "coarsely",
    "crushed",
    "cut ",
    "deseeded",
    "finely",
    "for cooking",
    "for frying",
    "for garnish",
    "for smearing",
    "grated",
    "halved",
    "minced",
    "peeled",
    "pressure cooked",
    "roughly",
    "sliced",
    "slit",
    "soaked",
    "steamed",
    "to taste",
    "to fry",
    "to garnish",
)

_QUANTITY_RE = re.compile(
    r"^\s*(?P<quantity>"
    r"\d+\s*-\s*\d+\s*/\s*\d+"
    r"|\d+\s+\d+\s*/\s*\d+"
    r"|\d+\s+to\s+\d+"
    r"|\d+\s*-\s*\d+"
    r"|\d+\s*/\s*\d+"
    r"|\d+(?:\.\d+)?"
    r")(?P<rest>\s+.*|\s*)$",
    re.IGNORECASE,
)

_UNIT_ALIASES = {
    "tablespoons": "tablespoon",
    "tablespoon": "tablespoon",
    "tbsp": "tablespoon",
    "teaspoons": "teaspoon",
    "teaspoon": "teaspoon",
    "tsp": "teaspoon",
    "kilograms": "kilogram",
    "kilogram": "kilogram",
    "kg": "kilogram",
    "grams": "gram",
    "gram": "gram",
    "g": "gram",
    "milliliters": "milliliter",
    "millilitres": "milliliter",
    "milliliter": "milliliter",
    "millilitre": "milliliter",
    "ml": "milliliter",
    "liters": "liter",
    "litres": "liter",
    "liter": "liter",
    "litre": "liter",
    "l": "liter",
    "cups": "cup",
    "cup": "cup",
    "cloves": "clove",
    "clove": "clove",
    "sprigs": "sprig",
    "sprig": "sprig",
    "inches": "inch",
    "inch": "inch",
    "pieces": "piece",
    "piece": "piece",
    "slices": "slice",
    "slice": "slice",
    "stalks": "stalk",
    "stalk": "stalk",
    "leaves": "leaf",
    "leaf": "leaf",
    "pinches": "pinch",
    "pinch": "pinch",
    "sticks": "stick",
    "stick": "stick",
    "pods": "pod",
    "pod": "pod",
    "bunches": "bunch",
    "bunch": "bunch",
}
_UNIT_RE = re.compile(
    r"^(?P<unit>" + "|".join(
        re.escape(unit) for unit in sorted(_UNIT_ALIASES, key=len, reverse=True)
    ) + r")\b(?:\s+(?P<name>.*))?$",
    re.IGNORECASE,
)

_OPTIONAL_RE = re.compile(r"\boptional\b", re.IGNORECASE)
_TOMATO_PUREE_RE = re.compile(
    r"^(?:homemade\s+)?tomatoes?\s*-\s*"
    r"(?:(?:made\s+into)\s+)?(?:a\s+)?puree(?:d)?$",
    re.IGNORECASE,
)
_PEARL_ONION_ALTERNATIVE_RE = re.compile(
    r"pearl onions?\s*\(\s*sambar onions?\s*\)\s*-\s*"
    r"finely chopped\s+or\s+regular onions?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedIngredient:
    raw: str
    name: str
    canonical_name: str
    quantity: str | None = None
    unit: str | None = None
    optional: bool = False
    uncertain: bool = False
    uncertainty_reason: str | None = None


def _normalize_plain_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().replace("&", " and ")
    for alias in sorted(ALIASES, key=len, reverse=True):
        normalized = re.sub(
            rf"(?<!\w){re.escape(alias)}(?!\w)",
            ALIASES[alias],
            normalized,
            flags=re.UNICODE,
        )
    normalized = re.sub(r"[^\w]+", " ", normalized, flags=re.UNICODE)
    return " ".join(normalized.split())


def normalize_ingredient_name(value: str) -> str:
    """Return a cautious canonical phrase; compound forms remain distinct."""
    name, canonical, _, _ = _clean_ingredient_name(value)
    return canonical or _normalize_plain_name(name)


def _extract_quantity(value: str) -> tuple[str | None, str | None, str]:
    match = _QUANTITY_RE.match(value)
    if not match:
        return None, None, value.strip()

    quantity = " ".join(match.group("quantity").split())
    remainder = match.group("rest").strip()
    unit_match = _UNIT_RE.match(remainder)
    if unit_match:
        unit = _UNIT_ALIASES[unit_match.group("unit").casefold()]
        name = (unit_match.group("name") or "").strip()
        return quantity, unit, name
    return quantity, None, remainder


def _starts_with_new_item(value: str) -> bool:
    _, _, name = _extract_quantity(value.strip())
    return bool(name)


def _split_ingredient_entries(value: str) -> list[tuple[str, bool]]:
    suffix_balance = [0] * (len(value) + 1)
    for index in range(len(value) - 1, -1, -1):
        delta = 1 if value[index] == "(" else -1 if value[index] == ")" else 0
        suffix_balance[index] = suffix_balance[index + 1] + delta

    entries = []
    start = 0
    depth = 0
    uncertain_segment = False
    for index, character in enumerate(value):
        if character == "(":
            depth += 1
        elif character == ")":
            if depth:
                depth -= 1
            else:
                uncertain_segment = True
        elif character == ",":
            if depth == 0:
                entry = value[start:index].strip()
                if entry:
                    entries.append((entry, uncertain_segment))
                start = index + 1
                uncertain_segment = False
            elif (
                depth + suffix_balance[index + 1] > 0
                and _starts_with_new_item(value[index + 1 :])
            ):
                entry = value[start:index].strip()
                if entry:
                    entries.append((entry, True))
                start = index + 1
                depth = 0
                uncertain_segment = True

    final_entry = value[start:].strip()
    if final_entry:
        entries.append((final_entry, uncertain_segment or depth > 0))
    return entries


def _strip_preparation_note(value: str) -> tuple[str, bool, list[str]]:
    if " - " not in value:
        if re.search(r"\bor\b", value, re.IGNORECASE) and not re.search(
            r"\bor\s+more\b", value, re.IGNORECASE
        ):
            return value, True, ["contains an ingredient alternative"]
        return value, False, []

    ingredient_name, note = value.split(" - ", 1)
    note_folded = note.casefold().strip()
    if note_folded.startswith("or more"):
        return ingredient_name.strip(), False, []
    if re.match(r"^or\b", note_folded):
        return ingredient_name.strip(), True, ["contains an ingredient alternative"]
    if "to taste" in note_folded or "as required" in note_folded:
        return ingredient_name.strip(), False, []
    if any(note_folded.startswith(prefix) for prefix in _NOTE_STARTS):
        return ingredient_name.strip(), False, []
    if note_folded in {"few", "a few", "a small bunch", "small bunch"}:
        return ingredient_name.strip(), False, []
    return ingredient_name.strip(), True, ["has an unrecognized preparation note"]


def _canonicalize_parentheses(value: str) -> tuple[str, list[str]]:
    groups = re.findall(r"\(([^()]*)\)", value)
    if not groups:
        return _normalize_plain_name(value), []

    base = re.sub(r"\([^()]*\)", " ", value)
    canonical_base = _normalize_plain_name(base)
    base_tokens = set(canonical_base.split())
    uncertain_groups = []

    for group in groups:
        group_folded = " ".join(group.casefold().split())
        if group_folded in _DESCRIPTORS:
            continue
        if "," in group:
            uncertain_groups.append(group)
            continue

        alternatives = [part.strip() for part in group.split("/")]
        normalized_alternatives = [_normalize_plain_name(part) for part in alternatives]
        if not normalized_alternatives or any(not part for part in normalized_alternatives):
            uncertain_groups.append(group)
            continue
        if all(
            alternative == canonical_base
            or set(alternative.split()).issubset(base_tokens)
            for alternative in normalized_alternatives
        ):
            continue
        uncertain_groups.append(group)

    if not uncertain_groups:
        return canonical_base, []

    preserved = _normalize_plain_name(value)
    return preserved, ["has an unrecognized or compound parenthetical"]


def _clean_ingredient_name(
    value: str,
) -> tuple[str, str, bool, list[str]]:
    name = " ".join(unicodedata.normalize("NFKC", value).split())
    optional = bool(_OPTIONAL_RE.search(name))
    name = _OPTIONAL_RE.sub(" ", name)
    name = re.sub(r"\(\s*\)", " ", name)
    name = " ".join(name.split())

    if _PEARL_ONION_ALTERNATIVE_RE.fullmatch(name):
        return name, "onion", optional, []
    if _TOMATO_PUREE_RE.match(name):
        return name, "tomato puree", optional, []
    if _normalize_plain_name(name) in {
        "tomato puree",
        "homemade tomato puree",
    }:
        return name, "tomato puree", optional, []
    if _normalize_plain_name(name) == "tomato ketchup":
        return name, "tomato ketchup", optional, []

    name, note_uncertain, reasons = _strip_preparation_note(name)
    canonical, parenthetical_reasons = _canonicalize_parentheses(name)
    reasons.extend(parenthetical_reasons)
    if note_uncertain:
        reasons.append("has an alternative or unrecognized note")
    return (
        name,
        canonical,
        optional,
        reasons,
    )


def parse_ingredient_entry(
    value: str, *, boundary_uncertain: bool = False
) -> ParsedIngredient:
    raw = " ".join(str(value).split())
    optional = bool(_OPTIONAL_RE.search(raw))
    quantity, unit, name = _extract_quantity(raw)
    if not name:
        return ParsedIngredient(
            raw=raw,
            name="",
            canonical_name="",
            quantity=quantity,
            unit=unit,
            optional=optional,
            uncertain=True,
            uncertainty_reason="quantity has no identifiable ingredient name",
        )

    cleaned_name, canonical_name, cleaned_optional, reasons = _clean_ingredient_name(
        name
    )
    if boundary_uncertain:
        reasons.append("comma boundary inferred inside unbalanced parentheses")
    if not canonical_name:
        reasons.append("ingredient name could not be normalized")

    return ParsedIngredient(
        raw=raw,
        name=cleaned_name,
        canonical_name=canonical_name,
        quantity=quantity,
        unit=unit,
        optional=optional or cleaned_optional,
        uncertain=bool(reasons),
        uncertainty_reason="; ".join(dict.fromkeys(reasons)) or None,
    )


def parse_ingredient_list(
    value: str | Iterable[str],
) -> list[ParsedIngredient]:
    """Parse comma-separated ingredient text without splitting balanced parentheses."""
    if isinstance(value, str):
        segments = _split_ingredient_entries(value)
    else:
        segments = []
        for item in value:
            segments.extend(_split_ingredient_entries(str(item)))
    return [
        parse_ingredient_entry(segment, boundary_uncertain=uncertain)
        for segment, uncertain in segments
    ]


def match_ingredients(
    recipe_ingredients: str | Iterable[str],
    available_ingredients: str | Iterable[str],
) -> dict[str, object]:
    """Compare exact canonical names; ambiguous and optional items do not lower score."""
    recipe_items = parse_ingredient_list(recipe_ingredients)
    available_items = parse_ingredient_list(available_ingredients)
    available_names = {
        item.canonical_name
        for item in available_items
        if item.canonical_name and not item.optional and not item.uncertain
    }

    matched = []
    missing = []
    optional = []
    uncertain = []
    for item in recipe_items:
        result_item = asdict(item)
        if item.uncertain or not item.canonical_name:
            uncertain.append(result_item)
        elif item.optional:
            result_item["available"] = item.canonical_name in available_names
            optional.append(result_item)
        elif item.canonical_name in available_names:
            matched.append(result_item)
        else:
            missing.append(result_item)

    score_basis = len(matched) + len(missing)
    percentage = (
        round(100.0 * len(matched) / score_basis, 2) if score_basis else None
    )
    return {
        "matched": matched,
        "missing": missing,
        "optional": optional,
        "uncertain": uncertain,
        "match_percentage": percentage,
        "score_basis": {
            "matched_required": len(matched),
            "required_counted": score_basis,
        },
    }
