# Dataset inspection report

## Scope and file

Inspected the file present in `data/` without modifying it:

- `data/IndianFoodDatasetXLS.xlsx` (Excel workbook; worksheet `IndianFoodDataset8`)

There is no `.csv` file in `data/` at the time of inspection. The workbook contains
6,872 worksheet rows including its header, for **6,871 recipe records**. Findings
below refer to the workbook as provided, not to a converted or cleaned dataset.

## Columns and missing values

The workbook has 15 columns:

| Column | Missing records |
| --- | ---: |
| `Srno` | 0 |
| `RecipeName` | 0 |
| `TranslatedRecipeName` | 0 |
| `Ingredients` | 6 |
| `TranslatedIngredients` | 6 |
| `PrepTimeInMins` | 0 |
| `CookTimeInMins` | 0 |
| `TotalTimeInMins` | 0 |
| `Servings` | 0 |
| `Cuisine` | 0 |
| `Course` | 0 |
| `Diet` | 0 |
| `Instructions` | 0 |
| `TranslatedInstructions` | 0 |
| `URL` | 0 |

The six records with blank `Ingredients` and `TranslatedIngredients` are:
`Pear And Walnut Salad Recipe` (Srno 306), `Spinach and Cottage Cheese Eggless
Ravioli Recipe` (1413), `Thai Jasmine Sticky Rice Recipe` (2072), `Classic
Pavakkai Stir Fry Recipe (Bitter Gourd Fry)` (2098), `Urulaikizhangu Puli Thokku
Recipe (South Indian Style Potatoes with Tamarind)` (7894), and `Mashed Peas
Recipe` (8388).

## Five sample records

These are the first five recipe records in the workbook. Names and values are
shown as stored; no recipe details have been inferred.

| Srno | Recipe name | Cuisine | Diet | Prep (min) | Cook (min) | Servings |
| ---: | --- | --- | --- | ---: | ---: | ---: |
| 1 | Masala Karela Recipe | Indian | Diabetic Friendly | 15 | 30 | 6 |
| 2 | टमाटर पुलियोगरे रेसिपी - Spicy Tomato Rice (Recipe In Hindi) | South Indian Recipes | Vegetarian | 5 | 10 | 3 |
| 3 | Ragi Semiya Upma Recipe - Ragi Millet Vermicelli Breakfast | South Indian Recipes | High Protein Vegetarian | 20 | 30 | 4 |
| 4 | Gongura Chicken Curry Recipe - Andhra Style Gongura Chicken | Andhra | Non Vegeterian | 15 | 30 | 4 |
| 5 | आंध्रा स्टाइल आलम पचड़ी रेसिपी - Adrak Chutney (Recipe In Hindi) | Andhra | Vegetarian | 10 | 20 | 4 |

## Requested field availability

The requested columns are present:

| Information | Dataset column(s) | Availability |
| --- | --- | --- |
| Ingredients | `Ingredients` | Present; 6 blank records |
| Cooking instructions | `Instructions` | Present; no blank records |
| Cuisine | `Cuisine` | Present; no blank records (82 distinct labels) |
| Preparation time | `PrepTimeInMins` | Present; no blank records |
| Cooking time | `CookTimeInMins` | Present; no blank records |
| Servings | `Servings` | Present; no blank records |

## Dietary information

`Diet` is populated in all records. The values and record counts are:

| Existing `Diet` value | Records |
| --- | ---: |
| Vegetarian | 4,712 |
| High Protein Vegetarian | 705 |
| Non Vegeterian | 427 |
| Eggetarian | 344 |
| Diabetic Friendly | 260 |
| High Protein Non Vegetarian | 225 |
| No Onion No Garlic (Sattvic) | 73 |
| Vegan | 61 |
| Gluten Free | 50 |
| Sugar Free Diet | 14 |

The spelling `Non Vegeterian` is preserved as present in the workbook.

## Duplicates

- **Exact recipe-content duplicates:** none found when comparing normalized
  `RecipeName`, `Ingredients`, and `Instructions` together.
- **Repeated recipe name:** one pair, `Roasted Vegetable Pasta Primavera Recipe`
  (Srno 329 and 2924). The ingredient lists and instructions differ, so this is
  a repeated title, not an exact duplicate under the comparison above. The two
  rows have different source URLs.
- All 6,871 `Srno` values are unique. No source URL is repeated.

## Data quality notes

- Six recipes have no ingredient text; both the source and translated ingredient
  fields are blank for those records.
- Time fields are numeric and non-negative, and servings are numeric. No rows
  were missing those fields. However, the data contains zero values: 127
  `PrepTimeInMins`, 235 `CookTimeInMins`, and 3 `TotalTimeInMins`. These may be
  valid for some entries or may represent unspecified values; they should not
  be silently interpreted as missing or corrected.
- Numeric ranges are `PrepTimeInMins` 0–2,880, `CookTimeInMins` 0–900,
  `TotalTimeInMins` 0–2,925, and `Servings` 1–1,000. The large duration and
  serving values are candidates for review, not confirmed errors.
- For records with numeric time fields, `TotalTimeInMins` equals preparation
  plus cooking time.
- The dietary label `Non Vegeterian` contains a spelling inconsistency. Cuisine
  labels also include formatting variation, so category normalization may need
  review before using them as exact filters.
- Recipe names and content include more than one language, as illustrated by
  the Hindi/English sample records.

## Source and license attribution

Every record has a `URL`, and all 6,871 URLs point to
`www.archanaskitchen.com`. These per-recipe links make recipe-level source
references recordable. The workbook does not state the dataset download page,
dataset-level attribution text, or a license. Its workbook properties contain
an editor name and timestamps, but no source or license statement.

**Conclusion:** recipe URLs can be retained as source references, but the
dataset's original distribution source and license cannot be established from
this file alone. Record and verify those details from the original download
page/provider before redistribution or other use that depends on licensing; do
not infer a license from the recipe URLs.

## Processing status

The original workbook was only read for this inspection. No CSV was created,
and no records were edited, deleted, cleaned, embedded, or loaded into ChromaDB.
No recommendations or cooking tips were generated.
