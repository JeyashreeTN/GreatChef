from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any

import chromadb
from sentence_transformers import SentenceTransformer


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "chroma_db"
CSV_PATH = PROJECT_ROOT / "data" / "recipes_cleaned.csv"
COLLECTION_NAME = "greatchef_recipes"
MODEL_NAME = "intfloat/multilingual-e5-small"
QUERY_PREFIX = "query: "
TOP_K = 5
INITIAL_CANDIDATES = 20

TEST_QUERIES = (
    "rice, tomato, onion",
    "ragi, onion",
    "potato, green peas",
)


def load_ingredients_by_recipe() -> dict[str, str]:
    if not CSV_PATH.is_file():
        raise FileNotFoundError(f"Recipe CSV not found: {CSV_PATH}")

    ingredients_by_id = {}
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        required_columns = {"recipe_id", "ingredients"}
        missing_columns = required_columns.difference(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(
                "Recipe CSV is missing required columns: "
                + ", ".join(sorted(missing_columns))
            )

        for row_number, row in enumerate(reader, start=2):
            recipe_id = (row.get("recipe_id") or "").strip()
            if not recipe_id:
                raise ValueError(f"Blank recipe_id in CSV record {row_number}.")
            if recipe_id in ingredients_by_id:
                raise ValueError(
                    f"Duplicate recipe_id {recipe_id!r} in CSV record {row_number}."
                )
            ingredients_by_id[recipe_id] = row.get("ingredients") or ""

    if not ingredients_by_id:
        raise ValueError("Recipe CSV contains no recipes.")
    return ingredients_by_id


def group_results_by_recipe(
    results: dict[str, Any], ingredients_by_id: dict[str, str]
) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    result_ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for chunk_id, document, metadata, raw_distance in zip(
        result_ids, documents, metadatas, distances
    ):
        if metadata is None or document is None or raw_distance is None:
            raise RuntimeError(f"Chroma returned incomplete data for chunk {chunk_id!r}.")

        recipe_id = metadata.get("recipe_id")
        if not recipe_id:
            raise RuntimeError(f"Chunk {chunk_id!r} has no recipe_id metadata.")
        if recipe_id not in ingredients_by_id:
            raise RuntimeError(
                f"Chunk {chunk_id!r} references recipe_id {recipe_id!r}, "
                "which is absent from the source CSV."
            )

        distance = float(raw_distance)
        existing = grouped.get(recipe_id)
        if existing is None:
            grouped[recipe_id] = {
                "recipe_id": recipe_id,
                "metadata": metadata,
                "ingredients": ingredients_by_id[recipe_id],
                "chunk_id": chunk_id,
                "document": document,
                "distance": distance,
                "matched_chunk_count": 1,
            }
            continue

        existing["matched_chunk_count"] += 1
        if distance < existing["distance"]:
            existing.update(
                {
                    "metadata": metadata,
                    "chunk_id": chunk_id,
                    "document": document,
                    "distance": distance,
                }
            )

    return sorted(grouped.values(), key=lambda result: result["distance"])


def retrieve_top_recipes(
    collection: Any,
    query_embedding: list[float],
    ingredients_by_id: dict[str, str],
) -> list[dict[str, Any]]:
    collection_count = collection.count()
    if collection_count == 0:
        raise ValueError(f"Collection {COLLECTION_NAME!r} is empty.")

    candidate_count = min(INITIAL_CANDIDATES, collection_count)
    while True:
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=candidate_count,
            include=["documents", "metadatas", "distances"],
        )
        grouped = group_results_by_recipe(results, ingredients_by_id)
        if len(grouped) >= TOP_K or candidate_count >= collection_count:
            return grouped[:TOP_K]
        candidate_count = min(candidate_count * 2, collection_count)


def display_result(rank: int, result: dict[str, Any]) -> None:
    metadata = result["metadata"]
    distance = result["distance"]
    similarity = 1.0 - distance

    print(f"\n{rank}. {metadata.get('recipe_name') or '(name not recorded)'}")
    print(f"   Recipe ID: {result['recipe_id']}")
    print(f"   Ingredients: {result['ingredients'] or '(not recorded)'}")
    print(f"   Cuisine: {metadata.get('cuisine') or '(not recorded)'}")
    print(f"   Dietary type: {metadata.get('dietary_type') or '(not recorded)'}")
    print(f"   Source URL: {metadata.get('source_url') or '(not recorded)'}")
    print(f"   Cosine distance: {distance:.4f}; similarity: {similarity:.4f}")
    print(
        f"   Best chunk: {result['chunk_id']} "
        f"(type={metadata.get('chunk_type', 'unknown')}; "
        f"{result['matched_chunk_count']} matching chunk(s) grouped)"
    )
    print(f"   Matched document: {result['document']}")


def run_retrieval_tests() -> bool:
    if not DATABASE_PATH.is_dir():
        raise FileNotFoundError(f"Persistent ChromaDB directory not found: {DATABASE_PATH}")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    print(f"Loading read-only collection {COLLECTION_NAME!r} from {DATABASE_PATH}")
    client = chromadb.PersistentClient(path=str(DATABASE_PATH))
    collection = client.get_collection(name=COLLECTION_NAME, embedding_function=None)

    collection_metadata = collection.metadata or {}
    if collection_metadata.get("embedding_model") != MODEL_NAME:
        raise ValueError(
            f"Collection embedding model is {collection_metadata.get('embedding_model')!r}, "
            f"expected {MODEL_NAME!r}."
        )
    if collection_metadata.get("hnsw:space") != "cosine":
        raise ValueError("Collection is not configured for cosine distance.")

    ingredients_by_id = load_ingredients_by_recipe()
    print(f"Loaded {collection.count()} chunks; loading the query embedding model on CPU.")
    model = SentenceTransformer(MODEL_NAME, device="cpu")
    queries = [QUERY_PREFIX + query for query in TEST_QUERIES]
    query_embeddings = model.encode(
        queries,
        batch_size=len(queries),
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    all_queries_returned_results = True
    for query, embedding in zip(TEST_QUERIES, query_embeddings):
        print(f"\n=== Query: {query} ===")
        results = retrieve_top_recipes(
            collection,
            embedding.tolist(),
            ingredients_by_id,
        )
        if not results:
            all_queries_returned_results = False
            print("No matching recipe chunks returned.")
            continue
        for rank, result in enumerate(results, start=1):
            display_result(rank, result)
        print(f"\nReturned {len(results)} distinct recipe result(s).")

    if all_queries_returned_results:
        print("\nResult: all three queries returned recipe results.")
    else:
        print("\nResult: one or more queries returned no recipe results.")
    return all_queries_returned_results


def main() -> int:
    try:
        return 0 if run_retrieval_tests() else 1
    except (FileNotFoundError, ImportError, OSError, ValueError, RuntimeError) as error:
        print(f"Retrieval test failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
