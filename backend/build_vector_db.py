from __future__ import annotations

import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "data" / "recipes_cleaned.csv"
DATABASE_PATH = PROJECT_ROOT / "data" / "chroma_db"
COLLECTION_NAME = "greatchef_recipes"
MODEL_NAME = "intfloat/multilingual-e5-small"
PASSAGE_PREFIX = "passage: "
EMBEDDING_BATCH_SIZE = 32
CHROMA_BATCH_SIZE = 128
TOKEN_RESERVE = 48
TOKEN_OVERLAP = 32

REQUIRED_COLUMNS = (
    "recipe_id",
    "recipe_name",
    "cuisine",
    "dietary_type",
    "ingredients",
    "instructions",
    "prep_time_minutes",
    "cook_time_minutes",
    "total_time_minutes",
    "servings",
    "source_url",
)

REQUIRED_RECIPE_TEXT = ("recipe_name", "ingredients", "instructions")
TEXT_METADATA_FIELDS = ("recipe_name", "cuisine", "dietary_type", "source_url")
NUMERIC_METADATA_FIELDS = (
    "prep_time_minutes",
    "cook_time_minutes",
    "total_time_minutes",
    "servings",
)


def normalize_text(value: object) -> str:
    if pd.isna(value):
        return ""
    return " ".join(str(value).split())


def load_recipes() -> pd.DataFrame:
    if not CSV_PATH.is_file():
        raise FileNotFoundError(f"Cleaned recipe CSV not found: {CSV_PATH}")

    frame = pd.read_csv(
        CSV_PATH,
        dtype={"recipe_id": "string"},
        keep_default_na=False,
    )
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_columns:
        raise ValueError(
            "Cleaned recipe CSV is missing required columns: "
            + ", ".join(missing_columns)
        )
    if frame.empty:
        raise ValueError("Cleaned recipe CSV contains no records.")

    for column in TEXT_METADATA_FIELDS + ("ingredients", "instructions", "recipe_id"):
        frame[column] = frame[column].map(normalize_text)

    missing_ids = [
        row_number
        for row_number, recipe_id in enumerate(frame["recipe_id"], start=2)
        if not recipe_id
    ]
    if missing_ids:
        raise ValueError(
            "Blank recipe_id values in CSV records: "
            + ", ".join(str(row_number) for row_number in missing_ids[:20])
        )

    id_rows: dict[str, list[int]] = defaultdict(list)
    for row_number, recipe_id in enumerate(frame["recipe_id"], start=2):
        id_rows[recipe_id].append(row_number)
    duplicate_ids = {
        recipe_id: rows for recipe_id, rows in id_rows.items() if len(rows) > 1
    }
    if duplicate_ids:
        details = "; ".join(
            f"{recipe_id!r} in CSV records {rows}"
            for recipe_id, rows in list(duplicate_ids.items())[:10]
        )
        raise ValueError(
            "Duplicate recipe_id values would make Chroma IDs ambiguous: " + details
        )

    return frame


def parse_optional_number(value: object, field: str, recipe_id: str) -> int | float | None:
    if pd.isna(value) or normalize_text(value) == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Recipe {recipe_id!r} has a non-numeric {field}: {value!r}"
        ) from error
    if not math.isfinite(number) or number < 0:
        raise ValueError(
            f"Recipe {recipe_id!r} has an invalid {field}: {value!r}"
        )
    if number.is_integer():
        return int(number)
    return number


def token_count(tokenizer: Any, text: str) -> int:
    encoded = tokenizer(text, add_special_tokens=True, truncation=False)
    return len(encoded["input_ids"])


def chunk_section(
    context: str,
    label: str,
    text: str,
    tokenizer: Any,
    max_sequence_length: int,
) -> list[str]:
    section_prefix = f"{context}\n{label}: "
    complete_document = section_prefix + text
    if token_count(tokenizer, PASSAGE_PREFIX + complete_document) <= max_sequence_length:
        return [complete_document]

    prefix_tokens = token_count(tokenizer, PASSAGE_PREFIX + section_prefix)
    content_budget = max_sequence_length - prefix_tokens - TOKEN_RESERVE
    if content_budget < 1:
        raise ValueError(
            f"Recipe context is too long to fit the model input: {context!r}"
        )

    try:
        tokenized_text = tokenizer(
            text,
            add_special_tokens=False,
            truncation=False,
            return_offsets_mapping=True,
        )
    except (NotImplementedError, TypeError) as error:
        raise ValueError(
            "The selected model tokenizer must support offset mappings for safe "
            "long-recipe chunking."
        ) from error

    offsets = tokenized_text["offset_mapping"]
    if not offsets:
        raise ValueError(
            f"Tokenizer returned no offsets for the long {label.lower()} field "
            f"in {context!r}."
        )

    overlap = min(TOKEN_OVERLAP, max(1, content_budget // 8))
    chunks = []
    start = 0
    while start < len(offsets):
        end = min(start + content_budget, len(offsets))
        chunk_document = ""
        while end > start:
            char_start = offsets[start][0]
            char_end = offsets[end - 1][1]
            content = text[char_start:char_end].strip()
            if content:
                candidate = section_prefix + content
                if (
                    token_count(tokenizer, PASSAGE_PREFIX + candidate)
                    <= max_sequence_length
                ):
                    chunk_document = candidate
                    break
            end -= 1

        if end <= start or not chunk_document:
            raise ValueError(
                f"Unable to split a long {label.lower()} field into model-sized "
                f"chunks for {context!r}."
            )

        chunks.append(chunk_document)
        if end == len(offsets):
            break
        start = max(start + 1, end - overlap)

    return chunks


def prepare_chunks(frame: pd.DataFrame, tokenizer: Any, max_sequence_length: int):
    chunks: list[dict[str, Any]] = []
    indexed_recipe_ids = set()
    skipped_records = 0
    seen_chunk_ids = set()

    for row_number, (_, row) in enumerate(frame.iterrows(), start=2):
        recipe_id = row["recipe_id"]
        missing_fields = [
            field for field in REQUIRED_RECIPE_TEXT if not row[field]
        ]
        if missing_fields:
            skipped_records += 1
            print(
                f"Skipping CSV record {row_number} (recipe_id={recipe_id!r}): "
                f"missing {', '.join(missing_fields)}."
            )
            continue

        context_lines = [f"Recipe: {row['recipe_name']}"]
        if row["cuisine"]:
            context_lines.append(f"Cuisine: {row['cuisine']}")
        if row["dietary_type"]:
            context_lines.append(f"Dietary type: {row['dietary_type']}")
        context = "\n".join(context_lines)

        metadata: dict[str, str | int | float] = {"recipe_id": recipe_id}
        for field in TEXT_METADATA_FIELDS:
            if row[field]:
                metadata[field] = row[field]
        for field in NUMERIC_METADATA_FIELDS:
            value = parse_optional_number(row[field], field, recipe_id)
            if value is not None:
                metadata[field] = value

        for section_key, label, text in (
            ("ingredients", "Ingredients", row["ingredients"]),
            ("instructions", "Instructions", row["instructions"]),
        ):
            section_chunks = chunk_section(
                context,
                label,
                text,
                tokenizer,
                max_sequence_length,
            )
            for chunk_index, document in enumerate(section_chunks, start=1):
                chunk_id = (
                    f"{recipe_id}::{section_key}::chunk:{chunk_index:04d}"
                )
                if chunk_id in seen_chunk_ids:
                    raise ValueError(f"Generated duplicate chunk ID: {chunk_id!r}")
                seen_chunk_ids.add(chunk_id)
                chunk_metadata = dict(metadata)
                chunk_metadata.update(
                    {
                        "chunk_id": chunk_id,
                        "chunk_type": section_key,
                        "chunk_index": chunk_index,
                        "chunk_count": len(section_chunks),
                    }
                )
                chunks.append(
                    {
                        "id": chunk_id,
                        "document": document,
                        "passage": PASSAGE_PREFIX + document,
                        "metadata": chunk_metadata,
                    }
                )

        indexed_recipe_ids.add(recipe_id)
        if len(indexed_recipe_ids) % 1000 == 0:
            print(
                f"Prepared chunks for {len(indexed_recipe_ids)} "
                f"of {len(frame)} CSV records."
            )

    if not indexed_recipe_ids:
        raise ValueError(
            "No complete recipes are available to index; existing database was not changed."
        )
    return chunks, indexed_recipe_ids, skipped_records


def build_vector_database() -> None:
    try:
        import chromadb
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise ImportError(
            "ChromaDB and Sentence Transformers are required. Install "
            "backend\\requirements.txt in the project virtual environment."
        ) from error

    print(f"Reading recipes from {CSV_PATH}")
    frame = load_recipes()
    print(f"Loaded {len(frame)} recipe rows; loading {MODEL_NAME} on CPU.")
    print("The first run may download model files from Hugging Face.")

    model = SentenceTransformer(MODEL_NAME, device="cpu")
    tokenizer = model.tokenizer
    if tokenizer is None:
        raise RuntimeError(f"The embedding model has no tokenizer: {MODEL_NAME}")
    max_sequence_length = int(model.max_seq_length)

    chunks, recipe_ids, skipped_records = prepare_chunks(
        frame, tokenizer, max_sequence_length
    )
    print(
        f"Prepared {len(recipe_ids)} recipes as {len(chunks)} chunks; "
        f"skipped {skipped_records} incomplete records."
    )

    all_embeddings = []
    for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
        batch = chunks[start : start + EMBEDDING_BATCH_SIZE]
        embeddings = model.encode(
            [chunk["passage"] for chunk in batch],
            batch_size=EMBEDDING_BATCH_SIZE,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        if len(embeddings) != len(batch):
            raise RuntimeError("Embedding model returned an unexpected batch size.")
        all_embeddings.extend(embeddings.tolist())
        end = start + len(batch)
        print(f"Embedded chunks {start + 1}-{end} of {len(chunks)}.")

    DATABASE_PATH.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(DATABASE_PATH))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            "embedding_model": MODEL_NAME,
        },
        embedding_function=None,
    )
    collection_metadata = collection.metadata or {}
    if collection_metadata.get("embedding_model") != MODEL_NAME:
        raise ValueError(
            f"Collection {COLLECTION_NAME!r} does not use {MODEL_NAME}; "
            "refusing to mix embeddings."
        )
    if collection_metadata.get("hnsw:space") != "cosine":
        raise ValueError(
            f"Collection {COLLECTION_NAME!r} does not use cosine distance."
        )

    existing_ids = set(collection.get(include=["metadatas"])["ids"])
    desired_ids = {chunk["id"] for chunk in chunks}

    for start in range(0, len(chunks), CHROMA_BATCH_SIZE):
        end = min(start + CHROMA_BATCH_SIZE, len(chunks))
        batch = chunks[start:end]
        collection.upsert(
            ids=[chunk["id"] for chunk in batch],
            documents=[chunk["document"] for chunk in batch],
            embeddings=all_embeddings[start:end],
            metadatas=[chunk["metadata"] for chunk in batch],
        )
        print(f"Stored chunks {start + 1}-{end} of {len(chunks)}.")

    stale_ids = sorted(existing_ids - desired_ids)
    for start in range(0, len(stale_ids), CHROMA_BATCH_SIZE):
        collection.delete(ids=stale_ids[start : start + CHROMA_BATCH_SIZE])
    if stale_ids:
        print(f"Removed {len(stale_ids)} stale chunks from the collection.")

    stored_count = collection.count()
    if stored_count != len(chunks):
        raise RuntimeError(
            f"Collection count validation failed: expected {len(chunks)}, "
            f"found {stored_count}."
        )

    print(f"Indexed recipes: {len(recipe_ids)}")
    print(f"Indexed chunks: {stored_count}")
    print(f"Skipped incomplete records: {skipped_records}")
    print(f"Chroma collection: {COLLECTION_NAME}")
    print(f"Persistent database: {DATABASE_PATH}")


def main() -> int:
    try:
        build_vector_database()
    except (
        FileNotFoundError,
        ImportError,
        OSError,
        ValueError,
        RuntimeError,
    ) as error:
        print(f"Vector database build failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
