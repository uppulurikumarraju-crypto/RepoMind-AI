
import os
import re
import time
from urllib.parse import urlparse

import psycopg2
from psycopg2.extras import execute_values, Json

from dotenv import load_dotenv
from git import Repo

from google import genai
from google.genai import types

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_groq import ChatGroq


# -----------------------------------------
# STEP 1: Load environment variables
# -----------------------------------------

load_dotenv()

GEMINI_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768

RELEVANCE_THRESHOLD = 0.75

BATCH_SIZE = 10
MAX_RETRIES = 5


# -----------------------------------------
# STEP 2: Common helper functions
# -----------------------------------------

def get_repo_name(repo_url):

    name = urlparse(
        repo_url.rstrip("/")
    ).path.strip("/").removesuffix(".git")

    return name.replace("/", "_")


def get_database_connection():

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL is missing.")

    return psycopg2.connect(
        database_url,
        sslmode="require"
    )


def get_gemini_client():

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing.")

    return genai.Client(api_key=api_key)


def is_rate_limit_error(error):

    message = str(error).upper()

    return (
        "429" in message
        or "RESOURCE_EXHAUSTED" in message
        or "RATE LIMIT" in message
        or "QUOTA EXCEEDED" in message
    )


def get_retry_delay(error, attempt):

    message = str(error)

    # Read retry delay if the API provides one.
    match = re.search(
        r"retryDelay['\"]?\s*:\s*['\"](\d+)s",
        message,
        re.IGNORECASE
    )

    if match:
        return min(int(match.group(1)) + 5, 300)

    # Otherwise use exponential backoff.
    return min(30 * (2 ** attempt), 300)


def generate_embedding_request(client, contents, task_type):

    for attempt in range(MAX_RETRIES):

        try:

            response = client.models.embed_content(
                model=GEMINI_MODEL,
                contents=contents,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=EMBEDDING_DIMENSIONS
                )
            )

            if not response.embeddings:
                raise RuntimeError(
                    "Gemini returned no embeddings."
                )

            return response

        except Exception as error:

            if not is_rate_limit_error(error):
                raise

            if attempt == MAX_RETRIES - 1:
                raise

            wait_time = get_retry_delay(
                error,
                attempt
            )

            print(
                f"\nGemini quota limit reached."
                f"\nWaiting {wait_time} seconds before retry..."
            )

            time.sleep(wait_time)

    raise RuntimeError(
        "Gemini embedding request failed after retries."
    )


# -----------------------------------------
# STEP 3: Download and load GitHub repository
# -----------------------------------------

def load_repository(repo_url):

    repo_name = get_repo_name(repo_url)

    repo_dir = os.path.join(
        "repositories",
        repo_name
    )

    if not os.path.exists(repo_dir):

        print("\nDownloading repository...")

        os.makedirs("repositories", exist_ok=True)

        Repo.clone_from(
            repo_url,
            repo_dir,
            multi_options=["--depth", "1"]
        )

    else:

        print("\nUsing previously downloaded repository...")

    documents = []

    allowed_extensions = (
        ".py",
        ".js",
        ".html",
        ".css",
        ".java",
        ".sql",
        ".md",
        ".txt"
    )

    ignored_directories = {
        ".git",
        "node_modules",
        "venv",
        "__pycache__",
        ".venv",
        "dist",
        "build"
    }

    for root, dirs, files in os.walk(repo_dir):

        dirs[:] = [
            directory
            for directory in dirs
            if directory not in ignored_directories
        ]

        for file in files:

            if not file.lower().endswith(allowed_extensions):
                continue

            file_path = os.path.join(root, file)

            try:

                with open(
                    file_path,
                    "r",
                    encoding="utf-8"
                ) as f:

                    content = f.read()

                if content.strip():

                    relative_path = os.path.relpath(
                        file_path,
                        repo_dir
                    )

                    documents.append(
                        Document(
                            page_content=content,
                            metadata={
                                "source": relative_path
                            }
                        )
                    )

            except Exception as error:

                print(
                    "File reading error:",
                    file_path,
                    error
                )

    print("Total documents:", len(documents))

    return documents, repo_dir


# -----------------------------------------
# STEP 4: Split documents into chunks
# -----------------------------------------

def split_documents(documents):

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    chunks = text_splitter.split_documents(documents)

    print("Total chunks:", len(chunks))

    return chunks


# -----------------------------------------
# STEP 5: Generate Gemini embeddings
# -----------------------------------------

def create_embeddings(chunks):

    client = get_gemini_client()

    embeddings = []

    texts = [
        chunk.page_content
        for chunk in chunks
    ]

    total_batches = (
        len(texts) + BATCH_SIZE - 1
    ) // BATCH_SIZE

    for start in range(0, len(texts), BATCH_SIZE):

        batch = texts[start:start + BATCH_SIZE]

        batch_number = (
            start // BATCH_SIZE
        ) + 1

        print(
            f"\nGenerating batch {batch_number}/{total_batches}: "
            f"chunks {start + 1} to {start + len(batch)}"
        )

        response = generate_embedding_request(
            client,
            batch,
            "RETRIEVAL_DOCUMENT"
        )

        for item in response.embeddings:

            vector = item.values

            if len(vector) != EMBEDDING_DIMENSIONS:

                raise ValueError(
                    "Unexpected embedding dimensions: "
                    f"{len(vector)}"
                )

            embeddings.append(vector)

        # Small pause between batches.
        if start + BATCH_SIZE < len(texts):

            time.sleep(2)

    if len(embeddings) != len(chunks):

        raise RuntimeError(
            "Embedding count does not match chunk count."
        )

    print("\nTotal embeddings:", len(embeddings))

    return embeddings


# -----------------------------------------
# STEP 6: Store embeddings in Supabase
# -----------------------------------------

def store_in_supabase(chunks, embeddings, repo_name):

    connection = get_database_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM public.repository_embeddings
            WHERE repo_name = %s
            """,
            (repo_name,)
        )

        rows = []

        for chunk, embedding in zip(chunks, embeddings):

            vector_string = (
                "[" +
                ",".join(
                    str(float(value))
                    for value in embedding
                ) +
                "]"
            )

            metadata = chunk.metadata or {}

            rows.append(
                (
                    repo_name,
                    chunk.page_content,
                    vector_string,
                    Json(metadata)
                )
            )

        if rows:

            execute_values(
                cursor,
                """
                INSERT INTO public.repository_embeddings
                (
                    repo_name,
                    chunk_text,
                    embedding,
                    metadata
                )
                VALUES %s
                """,
                rows,
                template=(
                    "(%s, %s, %s::extensions.vector, %s)"
                ),
                page_size=100
            )

        connection.commit()

        print(
            "\nTotal stored in Supabase:",
            len(rows)
        )

        print("Indexing completed successfully!")

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# -----------------------------------------
# STEP 7: Index repository
# -----------------------------------------

def index_repository(repo_url):

    print("\nStarting repository indexing...")

    documents, repo_dir = load_repository(repo_url)

    if not documents:

        raise ValueError(
            "No supported documents found in this repository."
        )

    chunks = split_documents(documents)

    if not chunks:

        raise ValueError(
            "No text chunks were generated."
        )

    embeddings = create_embeddings(chunks)

    repo_name = get_repo_name(repo_url)

    store_in_supabase(
        chunks,
        embeddings,
        repo_name
    )


# -----------------------------------------
# STEP 8: Check repository indexing
# -----------------------------------------

def is_repository_indexed(repo_url):

    repo_name = get_repo_name(repo_url)

    connection = get_database_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM public.repository_embeddings
                WHERE repo_name = %s
            )
            """,
            (repo_name,)
        )

        result = cursor.fetchone()[0]

        cursor.close()

        return result

    finally:

        connection.close()


# -----------------------------------------
# STEP 9: Generate query embedding
# -----------------------------------------

def create_query_embedding(question):

    client = get_gemini_client()

    response = generate_embedding_request(
        client,
        question,
        "RETRIEVAL_QUERY"
    )

    embedding = response.embeddings[0].values

    if len(embedding) != EMBEDDING_DIMENSIONS:

        raise ValueError(
            "Unexpected query embedding dimensions."
        )

    return embedding


# -----------------------------------------
# STEP 10: Search repository using Supabase
# -----------------------------------------

def search_repository(repo_url, question):

    repo_name = get_repo_name(repo_url)

    question_embedding = create_query_embedding(question)

    vector_string = (
        "[" +
        ",".join(
            str(float(value))
            for value in question_embedding
        ) +
        "]"
    )

    connection = get_database_connection()

    try:

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                chunk_text,
                metadata,
                embedding OPERATOR(extensions.<=>)
                    %s::extensions.vector AS distance
            FROM public.repository_embeddings
            WHERE repo_name = %s
            ORDER BY embedding OPERATOR(extensions.<=>)
                %s::extensions.vector
            LIMIT 3
            """,
            (
                vector_string,
                repo_name,
                vector_string
            )
        )

        results = cursor.fetchall()

    finally:

        connection.close()

    if not results:

        print("No indexed documents found.")

        return [], [], []

    best_distance = float(results[0][2])

    print("\nBest Distance:", best_distance)

    print(
        "Relevance Threshold:",
        RELEVANCE_THRESHOLD
    )

    if best_distance > RELEVANCE_THRESHOLD:

        print("\nNo relevant information found.")

        return [], [], []

    retrieved_documents = []

    source_files = []

    source_snippets = []

    for document, metadata, distance in results:

        retrieved_documents.append(document)

        source_path = (
            metadata.get("source", "")
            if metadata else ""
        )

        if source_path:

            if source_path not in source_files:

                source_files.append(source_path)

            source_snippets.append(
                {
                    "file": source_path,
                    "code": document
                }
            )

    print("\nRelevant information found!")

    print("\nRetrieved Documents:")

    for i, document in enumerate(retrieved_documents):

        print(f"\nDocument {i + 1}:")

        print(document[:500])

    return (
        retrieved_documents,
        source_files,
        source_snippets
    )


# -----------------------------------------
# STEP 11: Generate answer using Groq
# -----------------------------------------

def generate_answer(question, context):

    llm = ChatGroq(
        model="openai/gpt-oss-20b",
        temperature=0
    )

    prompt = f"""
You are RepoMind AI, a GitHub repository assistant.

Answer the user's question using ONLY the information
provided in the repository context.

If the context does not contain relevant information,
clearly say that you could not find the answer
in the provided repository.

Do not invent information.

Repository Context:
{context}

User Question:
{question}

Answer:
"""

    response = llm.invoke(prompt)

    return response.content
