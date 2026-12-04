import os
import shutil
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_chroma import Chroma

# 1. Map each file to its security clearance level
FILE_PERMISSIONS = {
    "employee_handbook.md": "public",
    "it_onboarding_guide.md": "public",
    "incident_runbook.md": "engineering",
    "api_architecture_specs.md": "engineering",
    "executive_compensation_2026.md": "confidential",
    "project_apollo_ma_memo.md": "confidential",
}

CHROMA_DIR = "./chroma_db"


def ingest_documents():
    raw_docs = []

    # 2. Load each markdown file and attach RBAC metadata
    for filename, access_level in FILE_PERMISSIONS.items():
        filepath = os.path.join("data", filename)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        if not content.strip():
            raise ValueError(
                f"'{filepath}' is empty! Open it in VS Code, paste its content, and press Ctrl+S."
            )

        doc = Document(
            page_content=content,
            metadata={
                "source": filename,
                "access_level": access_level,
            },
        )
        raw_docs.append(doc)
        print(f"Loaded {filename} ({len(content)} chars) -> access_level='{access_level}'")

    # 3. Split documents into overlapping chunks for accurate retrieval
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=80,
        separators=["\n## ", "\n- ", "\n", " ", ""],
    )
    chunks = splitter.split_documents(raw_docs)
    print(f"\nSplit {len(raw_docs)} documents into {len(chunks)} searchable chunks.")

    # 4. Reset existing database folder so re-running never creates duplicates
    if os.path.exists(CHROMA_DIR):
        shutil.rmtree(CHROMA_DIR)

    # 5. Convert chunks into vector embeddings and save to ChromaDB on disk
    embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")
    Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=CHROMA_DIR,
        collection_name="nexacorp_docs",
    )
    print(f"Successfully indexed {len(chunks)} chunks into '{CHROMA_DIR}'!")


if __name__ == "__main__":
    ingest_documents()