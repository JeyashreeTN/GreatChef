# GreatChef

GreatChef is a recipe preparation agent project. The initial structure separates
the React frontend, Flask backend, recipe data, and project documentation.

## Project structure

```text
GreatChef/
├── backend/
│   ├── app.py
│   ├── build_vector_db.py
│   ├── prepare_dataset.py
│   └── requirements.txt
├── data/
│   ├── IndianFoodDatasetXLS.xlsx
│   ├── excluded_recipes.csv
│   └── recipes_cleaned.csv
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

## Components

- `frontend/` contains the Vite-powered React application.
- `backend/` contains the Flask application, dataset preparation script, and
  Python dependencies.
- `data/` contains the original recipe workbook and generated CSV files.
- `docs/` contains the dataset inspection and cleaning reports.

Local ChromaDB vector indexing is available through `backend/build_vector_db.py`.
IBM Granite through watsonx.ai is planned for a later step and is not connected.

The Flask backend exposes `GET /api/health`, which returns a JSON status
response for a basic health check.

## Run locally

### Backend

From the project root, create and activate a Python virtual environment, install
the dependencies, and run the Flask development server:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
python backend\app.py
```

Check the health endpoint at `http://127.0.0.1:5000/api/health`.

### Prepare the recipe dataset

After installing the backend dependencies, run this from the project root:

```powershell
python backend\prepare_dataset.py
```

The script leaves `data/IndianFoodDatasetXLS.xlsx` unchanged and writes
`data/recipes_cleaned.csv`, `data/excluded_recipes.csv`, and
`docs/data_cleaning_report.md`.

### Build the local recipe vector database

From the project root, install the backend dependencies and build the ChromaDB
index:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe backend\build_vector_db.py
```

The index is persisted under `data/chroma_db/`. Rerunning the script updates
existing recipe chunks and removes stale ones.

### Frontend

In a separate terminal, install the Node.js dependencies and start Vite:

```powershell
cd frontend
npm install
npm run dev
```

`.env.example` lists variable names without credentials; copy it to `.env` only
when configuring integrations later. No API keys, secrets, or recipe
recommendation logic are included.
