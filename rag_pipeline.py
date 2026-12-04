import os
from dotenv import load_dotenv
from groq import Groq
from flashrank import Ranker  # noqa: F401
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_community.document_compressors.flashrank_rerank import FlashrankRerank
from langchain_classic.retrievers import EnsembleRetriever, ContextualCompressionRetriever
from langchain_chroma import Chroma
from langchain_groq import ChatGroq

# Load GROQ_API_KEY from .env into environment variables
load_dotenv()

# Ensure Pydantic v2 resolves FlashRank's internal model schema cleanly
FlashrankRerank.model_rebuild()

CHROMA_DIR = "./chroma_db"
_ACTIVE_MODEL = None

# 1. Role-Based Access Control (RBAC) Matrix
ROLE_PERMISSIONS = {
    "Intern": ["public"],
    "Software Engineer": ["public", "engineering"],
    "HR / Executive": ["public", "engineering", "confidential"],
}

# 2. Strict Grounded System Prompt (Prevents Hallucinations & Leaks)
SYSTEM_PROMPT = """You are NexaCorp's Enterprise Knowledge Assistant.
You are currently answering a user with the role: {role} (Allowed clearance: {allowed_levels}).

STRICT RULES:
1. Answer ONLY using the provided Context below. Do NOT use outside knowledge or guess.
2. If the Context does not contain the answer:
   - If "{allowed_levels}" includes "confidential", reply clearly: "NexaCorp's internal documents do not contain information on that topic."
   - Otherwise, reply clearly: "I could not find that information in the documents authorized for your current role ({role}). It is either not covered in NexaCorp's policies or requires higher clearance."
3. Always cite the exact source filename in brackets at the end of key facts, e.g., [employee_handbook.md].
4. Keep your answer concise, structured, and professional.

Context:
{context}
"""


def get_active_groq_model() -> str:
    """Queries Groq for currently active chat models and selects the best available one."""
    global _ACTIVE_MODEL
    if _ACTIVE_MODEL:
        return _ACTIVE_MODEL

    client = Groq()
    available_ids = [m.id for m in client.models.list().data]

    # Exclude non-chat models (speech-to-text, text-to-speech, safety guards)
    excluded = ("whisper", "tts", "guard", "playai", "embed")
    chat_models = [
        m for m in available_ids if not any(word in m.lower() for word in excluded)
    ]

    # Prefer capable general-purpose models first
    for keyword in ("70b", "120b", "llama-4", "qwen", "llama-3.1-8b"):
        for model_id in chat_models:
            if keyword in model_id.lower():
                _ACTIVE_MODEL = model_id
                print(f"[Groq] Selected active model: {_ACTIVE_MODEL}")
                return _ACTIVE_MODEL

    if chat_models:
        _ACTIVE_MODEL = chat_models[0]
        print(f"[Groq] Selected active model: {_ACTIVE_MODEL}")
        return _ACTIVE_MODEL

    raise RuntimeError(f"No active chat models found on Groq. Available: {available_ids}")


def get_vectorstore():
    """Connects to the persisted ChromaDB vector store on disk."""
    embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")
    return Chroma(
        persist_directory=CHROMA_DIR,
        embedding_function=embeddings,
        collection_name="nexacorp_docs",
    )


def build_rbac_retriever(role: str):
    """Builds a Role-Filtered Hybrid Search + Cross-Encoder Reranking Retriever."""
    if role not in ROLE_PERMISSIONS:
        raise ValueError(f"Unknown role: {role}")

    allowed_levels = ROLE_PERMISSIONS[role]
    vectorstore = get_vectorstore()

    # A. Dense Vector Retriever with Pre-Retrieval Metadata Filter
    chroma_retriever = vectorstore.as_retriever(
        search_kwargs={
            "k": 5,
            "filter": {"access_level": {"$in": allowed_levels}},
        }
    )

    # B. Sparse Keyword Retriever (BM25) built ONLY from authorized chunks
    raw_filtered = vectorstore.get(where={"access_level": {"$in": allowed_levels}})
    authorized_docs = [
        Document(page_content=text, metadata=meta)
        for text, meta in zip(raw_filtered["documents"], raw_filtered["metadatas"])
    ]

    bm25_retriever = BM25Retriever.from_documents(authorized_docs)
    bm25_retriever.k = 5

    # C. Hybrid Search: Combine 60% Semantic Vector + 40% Exact Keyword Match
    hybrid_retriever = EnsembleRetriever(
        retrievers=[chroma_retriever, bm25_retriever],
        weights=[0.6, 0.4],
    )

    # D. Cross-Encoder Reranker: Re-score top candidates and keep the best 3
    reranker = FlashrankRerank(model="ms-marco-MiniLM-L-12-v2", top_n=3)
    compression_retriever = ContextualCompressionRetriever(
        base_compressor=reranker,
        base_retriever=hybrid_retriever,
    )

    return compression_retriever, allowed_levels


def ask_nexacorp(question: str, role: str) -> dict:
    """Runs the full RBAC RAG pipeline and returns both the answer and trace logs."""
    retriever, allowed_levels = build_rbac_retriever(role)

    # Step 1: Retrieve & rerank authorized chunks
    retrieved_docs = retriever.invoke(question)

    # Step 2: Format chunks with source tags for the LLM
    formatted_chunks = []
    for i, doc in enumerate(retrieved_docs, start=1):
        source = doc.metadata.get("source", "unknown")
        level = doc.metadata.get("access_level", "unknown")
        formatted_chunks.append(
            f"[Chunk {i} | Source: {source} | Clearance: {level}]\n{doc.page_content}"
        )
    context_text = "\n\n---\n\n".join(formatted_chunks)

    # Step 3: Build LCEL Chain (Prompt -> Active Groq LLM -> String Output)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            ("human", "{question}"),
        ]
    )
    model_name = get_active_groq_model()
    llm = ChatGroq(
        model=model_name,
        temperature=0.0,  # 0.0 = deterministic, factual answers with minimal creativity
    )

    chain = prompt | llm | StrOutputParser()
    answer = chain.invoke(
        {
            "role": role,
            "allowed_levels": ", ".join(allowed_levels),
            "context": context_text,
            "question": question,
        }
    )

    # Return structured output so our UI can display both the answer and debug trace
    return {
        "answer": answer,
        "role": role,
        "allowed_levels": allowed_levels,
        "retrieved_docs": retrieved_docs,
        "model_used": model_name,
    }


# Quick terminal test when running `python rag_pipeline.py` directly
if __name__ == "__main__":
    test_question = "What is the salary band for a Senior Software Engineer (L5)?"

    print("=== TEST 1: Asking as INTERN ===")
    res_intern = ask_nexacorp(test_question, role="Intern")
    print("Answer:", res_intern["answer"])
    print("Docs retrieved:", [d.metadata["source"] for d in res_intern["retrieved_docs"]])

    print("\n=== TEST 2: Asking as HR / EXECUTIVE ===")
    res_exec = ask_nexacorp(test_question, role="HR / Executive")
    print("Answer:", res_exec["answer"])
    print("Docs retrieved:", [d.metadata["source"] for d in res_exec["retrieved_docs"]])