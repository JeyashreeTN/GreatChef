from __future__ import annotations

import csv
import unittest
from pathlib import Path

from ingredient_matcher import (
    match_ingredients,
    normalize_ingredient_name,
    parse_ingredient_list,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "data" / "recipes_cleaned.csv"


def load_recipe_ingredients(recipe_id: str) -> str:
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            if row["recipe_id"] == recipe_id:
                return row["ingredients"]
    raise AssertionError(f"Recipe {recipe_id!r} was not found in {CSV_PATH}.")


class IngredientNormalizationTests(unittest.TestCase):
    def test_dataset_aliases_normalize_to_same_names(self):
        self.assertEqual(
            normalize_ingredient_name("Potatoes (Aloo)"),
            normalize_ingredient_name("potato"),
        )
        self.assertEqual(
            normalize_ingredient_name("Coriander (Dhania) Leaves"),
            normalize_ingredient_name("Dhania leaves"),
        )
        self.assertEqual(
            normalize_ingredient_name("Cumin seeds (Jeera)"),
            normalize_ingredient_name("Jeera"),
        )
        self.assertEqual(
            normalize_ingredient_name("Karela (Bitter Gourd/ Pavakkai)"),
            normalize_ingredient_name("Pavakkai"),
        )

    def test_compound_ingredients_are_not_split_into_components(self):
        result = match_ingredients(
            "1 tablespoon Ginger Garlic Paste, 1 teaspoon Garam masala powder",
            ["ginger", "garlic", "garam masala"],
        )
        self.assertEqual(result["matched"], [])
        self.assertEqual(
            [item["canonical_name"] for item in result["missing"]],
            ["ginger garlic paste", "garam masala powder"],
        )

    def test_balanced_parenthetical_comma_is_not_a_separator(self):
        parsed = parse_ingredient_list(
            "1 cup Mixed vegetables (beans, carrots), 1 Onion - chopped"
        )
        self.assertEqual(len(parsed), 2)
        self.assertIn("beans, carrots", parsed[0].raw)
        self.assertEqual(parsed[1].canonical_name, "onion")

    def test_quantity_and_units_are_extracted_conservatively(self):
        parsed = parse_ingredient_list(
            "1-1/2 cups Rice Vermicelli, 1/2 teaspoon Turmeric, "
            "500 grams Chicken, 6 to 8 Spinach Leaves"
        )
        self.assertEqual(
            [(item.quantity, item.unit) for item in parsed],
            [
                ("1-1/2", "cup"),
                ("1/2", "teaspoon"),
                ("500", "gram"),
                ("6 to 8", None),
            ],
        )
        self.assertEqual(parsed[3].canonical_name, "spinach leaves")

    def test_optional_ingredients_are_separate_from_required_score(self):
        result = match_ingredients(
            "1 Tomato (optional), 1 Onion - chopped",
            ["onion"],
        )
        self.assertEqual(len(result["matched"]), 1)
        self.assertEqual(len(result["optional"]), 1)
        self.assertFalse(result["optional"][0]["available"])
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["match_percentage"], 100.0)

    def test_tomato_forms_do_not_match_each_other(self):
        result = match_ingredients(
            "1 Tomato - chopped, 1 cup Homemade tomato puree, "
            "3 tablespoons Tomato Ketchup, 2 Tomatoes - pureed",
            ["tomato"],
        )
        self.assertEqual(
            [item["canonical_name"] for item in result["matched"]],
            ["tomato"],
        )
        self.assertEqual(
            [item["canonical_name"] for item in result["missing"]],
            ["tomato puree", "tomato ketchup", "tomato puree"],
        )
        self.assertAlmostEqual(result["match_percentage"], 25.0)

    def test_alternatives_are_uncertain_not_assumed_available(self):
        result = match_ingredients(
            "1/2 cup Fresh cream - or 1/2 cup milk",
            ["milk"],
        )
        self.assertEqual(result["matched"], [])
        self.assertEqual(result["missing"], [])
        self.assertEqual(len(result["uncertain"]), 1)
        self.assertIsNone(result["match_percentage"])

    def test_explicit_pearl_onion_alternative_matches_generic_onion(self):
        raw_ingredient = (
            "10 Pearl onions (Sambar Onions) - finely chopped or regular onions"
        )
        result = match_ingredients(raw_ingredient, ["onion"])

        self.assertEqual(len(result["matched"]), 1)
        self.assertEqual(result["matched"][0]["raw"], raw_ingredient)
        self.assertEqual(result["matched"][0]["canonical_name"], "onion")
        self.assertFalse(result["matched"][0]["uncertain"])

    def test_pearl_onions_without_explicit_alternative_do_not_match_onion(self):
        result = match_ingredients(
            "10 Pearl onions (Sambar Onions) - finely chopped",
            ["onion"],
        )

        self.assertEqual(result["matched"], [])
        self.assertEqual(len(result["uncertain"]), 1)

    def test_other_ambiguous_parenthetical_remains_uncertain(self):
        result = match_ingredients(
            "1 cup Mixed vegetables (beans, carrots)",
            ["mixed vegetables", "beans"],
        )

        self.assertEqual(result["matched"], [])
        self.assertEqual(len(result["uncertain"]), 1)


class ActualDatasetTests(unittest.TestCase):
    def test_real_karela_alias_and_quantity(self):
        ingredients = load_recipe_ingredients("1")
        result = match_ingredients(ingredients, ["bitter gourd"])
        self.assertTrue(
            any(item["canonical_name"] == "bitter gourd" for item in result["matched"])
        )

    def test_real_ragi_recipe_has_fractional_quantities(self):
        parsed = parse_ingredient_list(load_recipe_ingredients("3"))
        self.assertTrue(any(item.quantity == "1-1/2" and item.unit == "cup" for item in parsed))
        self.assertTrue(any(item.canonical_name == "green peas" for item in parsed))

    def test_real_tomato_puree_stays_distinct(self):
        baked_beans = parse_ingredient_list(load_recipe_ingredients("11"))
        tomato_item = next(
            item for item in baked_beans if "tomato" in item.raw.casefold()
        )
        self.assertEqual(tomato_item.canonical_name, "tomato puree")

        burgers = match_ingredients(load_recipe_ingredients("12"), ["tomato"])
        self.assertTrue(
            any(item["canonical_name"] == "tomato" for item in burgers["matched"])
        )
        self.assertTrue(
            any(item["canonical_name"] == "tomato puree" for item in burgers["missing"])
        )

    def test_real_compound_ingredients_remain_compounds(self):
        burger_items = parse_ingredient_list(load_recipe_ingredients("82"))
        self.assertTrue(
            any(item.canonical_name == "ginger garlic paste" for item in burger_items)
        )
        kari_items = parse_ingredient_list(load_recipe_ingredients("4"))
        self.assertTrue(
            any(item.canonical_name == "garam masala powder" for item in kari_items)
        )

    def test_real_malformed_parentheses_are_flagged_uncertain(self):
        bruschetta_items = parse_ingredient_list(load_recipe_ingredients("31"))
        self.assertTrue(any(item.optional for item in bruschetta_items))
        self.assertTrue(any(item.uncertain for item in bruschetta_items))


if __name__ == "__main__":
    unittest.main()
