# GreatChef

GreatChef is a full-stack recipe preparation application. It accepts a list of
ingredients, uses a local semantic recipe index to recommend matching Indian
recipes, compares the user's pantry with each recipe, and optionally uses IBM
watsonx.ai Granite to create beginner-friendly cooking guidance.

GreatChef contains:

- A React and Vite frontend.
- A Flask backend and JSON API.
- A cleaned recipe dataset.
- A local ChromaDB vector database for semantic retrieval.
- Exact, conservative pantry and ingredient matching.
- On-demand IBM Granite 4 recipe guidance.

## Project structure

```text
GreatChef/
├── backend/
│   ├── app.py
│   ├── build_vector_db.py
│   ├── prepare_dataset.py
│   ├── granite_client.py
│   ├── ingredient_matcher.py
│   └── requirements.txt
├── data/
│   ├── IndianFoodDatasetXLS.xlsx
│   ├── excluded_recipes.csv
│   ├── recipes_cleaned.csv
│   └── chroma_db/
├── docs/
│   ├── data_cleaning_report.md
│   └── dataset_inspection.md
├── frontend/
│   ├── index.html
│   ├── package.json
│   └── src/
│       ├── App.jsx
│       ├── main.jsx
│       └── style.css
├── .env.example
├── .gitignore
└── README.md
```

## How it works

1. The React frontend sends comma-separated pantry ingredients to
   `POST /api/recommend`.
2. The backend converts the ingredient query into an embedding using
   `intfloat/multilingual-e5-small`.
3. ChromaDB searches the local recipe index for candidate passages.
4. Results are grouped by recipe and sorted using cosine distance and ingredient
   match percentage.
5. The backend compares confirmed, optional, missing, and uncertain ingredients
   against the supplied pantry.
6. The user selects a recommendation and requests guidance.
7. The backend sends the selected recipe data and pantry classification to
   IBM Granite through watsonx.ai.
8. The frontend renders the returned text as a formatted, numbered cooking
   procedure.

The application does not invent recipe quantities or steps. Recipe facts come
from `data/recipes_cleaned.csv`, and Granite is instructed to preserve the
supplied recipe instructions.

## Requirements

- Windows PowerShell
- Python 3.10 or later
- Node.js and npm
- IBM watsonx.ai credentials for `/api/generate`
- Internet access while installing dependencies or when Granite is used

The frontend runs at `http://localhost:5173`. The Flask backend runs at
`http://127.0.0.1:5000`.

## Run locally

### Backend

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
python backend\app.py
```

The backend loads the Chroma collection and recipe CSV only when a recommendation
or generation request is made.

Health check:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:5000/api/health"
```

The `/api/*` Flask routes allow the React origin
`http://localhost:5173` and support GET, POST, and OPTIONS requests.

### Prepare the recipe dataset

```powershell
python backend\prepare_dataset.py
```

The script leaves `data/IndianFoodDatasetXLS.xlsx` unchanged and writes
`data/recipes_cleaned.csv`, `data/excluded_recipes.csv`, and
`docs/data_cleaning_report.md`.

It retains records that have a recipe name, ingredients, and instructions. See
[docs/dataset_inspection.md](docs/dataset_inspection.md) and
[docs/data_cleaning_report.md](docs/data_cleaning_report.md) for source quality,
field availability, exclusions, duplicates, and attribution details.

### Build the local recipe vector database

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\build_vector_db.py
```

The collection name is `greatchef_recipes`. The persisted database is stored at
`data/chroma_db/`.

The build script creates recipe and instruction chunks, generates embeddings
with `intfloat/multilingual-e5-small`, and stores them in ChromaDB. Rebuilding
updates existing recipe chunks and removes stale ones.

Test retrieval:

```powershell
.\.venv\Scripts\python.exe backend\test_retrieval.py
```

This validates collection metadata and tests ingredient searches such as rice,
tomato, and onion.

Inspect ChromaDB in Python:

```powershell
cd backend
python -c "import chromadb; c=chromadb.PersistentClient(path=r'..\data\chroma_db'); print(c.list_collections()); x=c.get_collection('greatchef_recipes'); print('Record count:', x.count()); print(x.peek(5))"
```

ChromaDB is not a SQL database with normal tables. A collection contains recipe
documents, embeddings, IDs, and metadata. Use `data/recipes_cleaned.csv` for
easier inspection of the recipe records.

### Frontend

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

Build the frontend:

```powershell
cd frontend
npx vite build
```

## Configure IBM Granite

Copy `.env.example` to `.env` in the project root:

```powershell
Copy-Item .env.example .env
```

Set:

```dotenv
WATSONX_API_KEY=your_api_key
WATSONX_URL=your_watsonx_url
WATSONX_PROJECT_ID=your_project_id
```

The API loads these values with `python-dotenv` through
`backend/granite_client.py`. It uses the model
`ibm/granite-4-h-small`.

Do not commit `.env` or any credentials. Granite generation is unavailable if
these values are missing or invalid.

### Test the Granite connection

From the project root:

```powershell
.\.venv\Scripts\python.exe backend\test_granite.py
```

## API reference

### `GET /api/health`

Response:

```json
{
  "status": "ok"
}
```

### `POST /api/recommend`

Request:

```json
{
  "ingredients": ["rice", "tomato", "onion"]
}
```

Example response:

```json
{
  "ingredients": ["rice", "tomato", "onion"],
  "count": 5,
  "recommendations": [
    {
      "recipe_id": "123",
      "recipe_name": "Tomato Rice Recipe",
      "cuisine": "South Indian Recipes",
      "dietary_type": "Vegetarian",
      "preparation_time_minutes": 10,
      "cooking_time_minutes": 30,
      "servings": 4,
      "matched_ingredients": [],
      "missing_ingredients": [],
      "optional_ingredients": [],
      "uncertain_ingredients": [],
      "ingredient_match_percentage": 75.0
    }
  ]
}
```

Recommendation fields in the actual response come from the cleaned recipe CSV and
ingredient matcher. Array values and match percentages depend on the selected
recipe and pantry.

PowerShell example:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:5000/api/recommend" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"ingredients":["rice","tomato","onion"]}'
```

### `POST /api/generate`

Request:

```json
{
  "recipe_id": "123",
  "ingredients": ["rice", "tomato", "onion"]
}
```

Response:

```json
{
  "recipe_id": "123",
  "recipe_name": "Tomato Rice Recipe",
  "ingredient_match": {},
  "generated_guidance": "Formatted cooking guidance"
}
```

PowerShell example:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:5000/api/generate" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"recipe_id":"123","ingredients":["rice","tomato","onion"]}'
```

Generation fails with HTTP 500 if Granite credentials or the Granite request are
unavailable. An unknown recipe ID returns HTTP 404.

## Frontend behavior

- The user enters pantry ingredients separated by commas.
- Recommendations remain on-screen as cards.
- Card details include recipe name, cuisine, dietary type, preparation time,
  cooking time, and servings.
- Each card has an independent Generate Cooking Procedure action.
- Procedure generation does not run automatically.
- Granite text is rendered as Markdown while preserving numbered steps and line
  breaks.
- The interface omits a Recipe Description section when no verified description
  is available.
- Images of recipes are not generated or displayed.
- Loading and API errors are shown to the user.

The frontend uses React hooks and no external UI or Markdown packages.

## Testing

Run backend component tests from the project root:

```powershell
.\.venv\Scripts\python.exe backend\test_ingredient_matcher.py
.\.venv\Scripts\python.exe backend\test_retrieval.py
.\.venv\Scripts\python.exe backend\test_granite.py
```

`test_granite.py` requires valid IBM watsonx.ai credentials.

## Troubleshooting

### ChromaDB or recommendation data unavailable

- Confirm `data/chroma_db/` exists.
- Confirm `data/recipes_cleaned.csv` exists.
- Rebuild the database with `backend/build_vector_db.py`.
- Run `backend/test_retrieval.py`.

### CORS preflight error

The Flask backend allows only `http://localhost:5173` for `/api/*`. If Vite uses
a different host or port, update the CORS origin in `backend/app.py`.

### Granite generation fails

- Confirm `.env` is at the project root.
- Confirm `WATSONX_API_KEY`, `WATSONX_URL`, and `WATSONX_PROJECT_ID` are set.
- Confirm the project and API credentials are valid.
- Restart the Flask server after changing `.env`.

### Missing PostCSS or frontend packages

Restore frontend dependencies:

```powershell
cd frontend
Remove-Item -Recurse -Force node_modules -ErrorAction SilentlyContinue
npm install
npm run dev
```

Output:

<img width="1353" height="636" alt="Screenshot 2026-12-14 222553" src="https://github.com/user-attachments/assets/354e0c22-833b-4c6b-abdf-3e3932f61b3c" />

<img width="1333" height="635" alt="Screenshot 2026-12-14 222722" src="https://github.com/user-attachments/assets/01b14007-8652-455f-90ad-db81fef7fab7" />


<img width="1313" height="550" alt="Screenshot 2026-12-14 222905" src="https://github.com/user-attachments/assets/5cf869cd-8b86-48cc-91c2-93bf0df6c323" />


<img width="1319" height="456" alt="Screenshot 2026-12-14 223038" src="https://github.com/user-attachments/assets/00db29e5-7887-41ec-9c5d-064b42da1ec7" />





Video Demonstration:

https://drive.google.com/file/d/1evSUpGdvwru9ewT1IXOFMEUE4LcWKMg9/view?usp=sharing

