# 🛡️ Role-Based Enterprise Knowledge Assistant (RBAC + Hybrid RAG)

[![Live App](https://img.shields.io/badge/Live%20Demo-Streamlit%20Cloud-FF4B4B?logo=streamlit&logoColor=white)](https://enterprise-rbac-rag-7crexq4xmumgakhyqedtcp.streamlit.app/)
[![GitHub](https://img.shields.io/badge/Source%20Code-GitHub-181717?logo=github)](https://github.com/akhileshbeedarkar-creator/enterprise-rbac-rag)

An enterprise Retrieval-Augmented Generation (RAG) assistant built with **LangChain**, **ChromaDB**, **BM25**, **FlashRank**, and **Streamlit** that enforces **Role-Based Access Control (RBAC)** prior to LLM generation.

## 🔗 Live Demo & Repository
* **Live Application:** [https://enterprise-rbac-rag-7crexq4xmumgakhyqedtcp.streamlit.app/](https://enterprise-rbac-rag-7crexq4xmumgakhyqedtcp.streamlit.app/)
* **Source Code:** [https://github.com/akhileshbeedarkar-creator/enterprise-rbac-rag](https://github.com/akhileshbeedarkar-creator/enterprise-rbac-rag)

## 🚨 Problem Solved
Standard RAG prototypes dump all company documents into a single vector index and rely on prompt instructions to hide sensitive data—making them vulnerable to prompt leaks and keyword misses. This system enforces security at the **retrieval layer** while combining semantic and lexical search.

## 🏗️ Architecture & Key Engineering Patterns
* **Pre-Retrieval RBAC Filtering:** Metadata filters (`access_level: {"$in": allowed_levels}`) are applied inside ChromaDB and the BM25 corpus *before* any chunk reaches the LLM.
* **Hybrid Search (`EnsembleRetriever`):** Blends **60% Dense Vector Search** (`BAAI/bge-small-en-v1.5` via FastEmbed) with **40% Sparse Keyword Search** (`BM25`) to capture both conceptual queries and exact error/policy codes (e.g., `NEXA-503`).
* **Cross-Encoder Reranking (`FlashRank`):** Re-scores top hybrid candidates using `ms-marco-MiniLM-L-12-v2` and passes only the top 3 chunks to reduce noise and token usage.
* **Grounded Citations & Trace Inspector:** Uses `temperature=0.0` with strict grounding rules and exposes a live UI trace showing retrieved chunks, clearance tags, and reranker scores.

## 🔐 Simulated Access Matrix
| Role | Clearance Tiers | Accessible Documents |
| :--- | :--- | :--- |
| **Intern** | `public` | Employee Handbook, IT Onboarding Guide |
| **Software Engineer** | `public`, `engineering` | + Incident Runbooks, API Architecture Specs |
| **HR / Executive** | `public`, `engineering`, `confidential` | + 2026 Compensation Bands, M&A Board Memo |

## 🚀 Run Locally
```bash
git clone [https://github.com/akhileshbeedarkar-creator/enterprise-rbac-rag.git](https://github.com/akhileshbeedarkar-creator/enterprise-rbac-rag.git)
cd enterprise-rbac-rag
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
# Add GROQ_API_KEY=your_key to a .env file
python ingest.py
streamlit run app.py