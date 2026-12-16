
import os
from urllib.parse import urlparse

import chromadb

from dotenv import load_dotenv
from git import Repo

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_groq import ChatGroq

from sentence_transformers import SentenceTransformer


# Load environment variables
load_dotenv()


# Load embedding model
print("Loading embedding model...")

embedding_model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)


# Relevance threshold
RELEVANCE_THRESHOLD = 0.75


# STEP 1: Download and load GitHub repository

def load_repository(repo_url):

    parsed_url = urlparse(repo_url)

    repo_name = parsed_url.path.strip("/").removesuffix(".git")
    repo_name = repo_name.replace("/", "_")

    repo_dir = os.path.join("repositories", repo_name)

    if not os.path.exists(repo_dir):

        print("\nDownloading repository...")

        os.makedirs("repositories", exist_ok=True)

        Repo.clone_from(
            repo_url,
            repo_dir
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
        "__pycache__"
    }

    for root, dirs, files in os.walk(repo_dir):

        dirs[:] = [
            directory
            for directory in dirs
            if directory not in ignored_directories
        ]

        for file in files:

            if file.endswith(allowed_extensions):

                file_path = os.path.join(root, file)

                try:

                    with open(
                        file_path,
                        "r",
                        encoding="utf-8"
                    ) as f:

                        content = f.read()

                    if content.strip():

                        documents.append(
                            Document(
                                page_content=content,
                                metadata={
                                    "source": file_path
                                }
                            )
                        )

                except Exception as e:

                    print("File reading error:", file_path, e)

    print("Total documents:", len(documents))

    return documents, repo_dir


# STEP 2: Split documents into smaller chunks

def split_documents(documents):

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    chunks = text_splitter.split_documents(documents)

    print("Total chunks:", len(chunks))

    return chunks


# STEP 3: Create embeddings

def create_embeddings(chunks):

    embeddings = []

    for chunk in chunks:

        embedding = embedding_model.encode(
            chunk.page_content
        )

        embeddings.append(
            embedding.tolist()
        )

    print("Total embeddings:", len(embeddings))

    return embeddings


# STEP 4: Store embeddings in ChromaDB

def store_in_chromadb(chunks, embeddings, repo_name):

    db_path = os.path.join(
        "chroma_db",
        repo_name
    )

    client = chromadb.PersistentClient(
        path=db_path
    )

    collection = client.get_or_create_collection(
        name="repository_documents",
        metadata={
            "hnsw:space": "cosine"
        }
    )

    ids = [
        f"chunk_{i}"
        for i in range(len(chunks))
    ]

    documents = [
        chunk.page_content
        for chunk in chunks
    ]

    metadatas = [
        chunk.metadata
        for chunk in chunks
    ]

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas
    )

    print(
        "Total stored in ChromaDB:",
        collection.count()
    )

    print("Indexing completed successfully!")

    return collection


# STEP 5: Index repository

def index_repository(repo_url):

    print("\nStarting repository indexing...")

    documents, repo_dir = load_repository(repo_url)

    if not documents:

        raise ValueError(
            "No supported documents found in this repository."
        )

    chunks = split_documents(documents)

    embeddings = create_embeddings(chunks)

    repo_name = urlparse(
        repo_url.rstrip("/")
    ).path.strip("/").removesuffix(".git")

    repo_name = repo_name.replace("/", "_")

    store_in_chromadb(
        chunks,
        embeddings,
        repo_name
    )


# STEP 6: Search repository using ChromaDB

def search_repository(repo_url, question):

    repo_name = urlparse(
        repo_url.rstrip("/")
    ).path.strip("/").removesuffix(".git")

    repo_name = repo_name.replace("/", "_")

    db_path = os.path.join(
        "chroma_db",
        repo_name
    )

    repo_dir = os.path.join(
        "repositories",
        repo_name
    )

    client = chromadb.PersistentClient(
        path=db_path
    )

    collection = client.get_collection(
        name="repository_documents"
    )

    if collection.count() == 0:

        raise ValueError(
            "No documents found in ChromaDB."
        )

    question_embedding = embedding_model.encode(
        question
    )

    results = collection.query(
        query_embeddings=[
            question_embedding.tolist()
        ],
        n_results=min(3, collection.count())
    )

    # Display ChromaDB distance scores

    print("\nChromaDB Distance Scores:")

    for score in results["distances"][0]:

        print(score)

    # Check relevance threshold

    best_distance = results["distances"][0][0]

    print("\nBest Distance:", best_distance)

    print(
        "Relevance Threshold:",
        RELEVANCE_THRESHOLD
    )

    if best_distance > RELEVANCE_THRESHOLD:

        print("\nNo relevant information found.")

        return [], [], []

    print("\nRelevant information found!")

    # Retrieve relevant documents

    retrieved_documents = results["documents"][0]

    retrieved_metadata = results["metadatas"][0]

    source_files = []

    source_snippets = []

    for document, metadata in zip(
        retrieved_documents,
        retrieved_metadata
    ):

        source_path = metadata.get(
            "source",
            ""
        )

        if source_path:

            relative_path = os.path.relpath(
                source_path,
                repo_dir
            )

            if relative_path not in source_files:

                source_files.append(relative_path)

            source_snippets.append({
                "file": relative_path,
                "code": document
            })

    print("\nRetrieved Documents:")

    for i, document in enumerate(retrieved_documents):

        print(f"\nDocument {i + 1}:")

        print(document[:500])

    return (
        retrieved_documents,
        source_files,
        source_snippets
    )


# STEP 7: Generate answer using Groq LLM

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
