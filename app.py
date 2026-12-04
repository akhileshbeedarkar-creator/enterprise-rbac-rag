import os
import streamlit as st
from rag_pipeline import ask_nexacorp, ROLE_PERMISSIONS

# 1. Configure page title, icon, and wide layout
st.set_page_config(
    page_title="NexaCorp | Role-Based Enterprise RAG",
    page_icon="🛡️",
    layout="wide",
)

# 2. Load API key from Streamlit Cloud Secrets when deployed online
try:
    if "GROQ_API_KEY" in st.secrets and not os.getenv("GROQ_API_KEY"):
        os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
except Exception:
    pass

# 3. Auto-build ChromaDB if running on a fresh cloud container
if not os.path.exists("./chroma_db") or not os.listdir("./chroma_db"):
    with st.spinner("Indexing NexaCorp knowledge base for the first time..."):
        from ingest import ingest_documents
        ingest_documents()

# Map each clearance tier to readable document names for the sidebar
CLEARANCE_DOCS = {
    "public": ["employee_handbook.md", "it_onboarding_guide.md"],
    "engineering": ["incident_runbook.md", "api_architecture_specs.md"],
    "confidential": ["executive_compensation_2026.md", "project_apollo_ma_memo.md"],
}

# 4. Sidebar: Role-Based Access Control (RBAC) Simulator
with st.sidebar:
    st.header("🔐 Access Control Simulator")
    selected_role = st.selectbox(
        "Active User Role:",
        options=list(ROLE_PERMISSIONS.keys()),
        index=0,
        help="Switch roles to test pre-retrieval metadata filtering in real time.",
    )

    allowed_levels = ROLE_PERMISSIONS[selected_role]
    st.markdown(f"**Clearance Tiers:** `{', '.join(allowed_levels)}`")

    st.divider()
    st.subheader("📂 Document Permissions")
    for tier, docs in CLEARANCE_DOCS.items():
        is_allowed = tier in allowed_levels
        icon = "✅" if is_allowed else "🔒"
        status = "Unlocked" if is_allowed else "Restricted"
        st.markdown(f"**{icon} {tier.upper()} ({status})**")
        for doc_name in docs:
            st.caption(f"• {doc_name}")

    st.divider()
    st.subheader("⚙️ RAG Architecture")
    st.caption(
        "• **Vector Store:** ChromaDB (`bge-small-en-v1.5`)\n"
        "• **Retrieval:** Hybrid (60% Vector + 40% BM25)\n"
        "• **Reranker:** FlashRank (`MiniLM-L-12-v2`)\n"
        "• **Guardrail:** Pre-Retrieval Metadata Filter"
    )

    if st.button("🗑️ Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# 5. Main Header & 1-Click Recruiter Test Prompts
st.title("🛡️ NexaCorp Enterprise Knowledge Assistant")
st.markdown(
    f"Currently logged in as **{selected_role}** | "
    f"Authorized Clearance: **`{', '.join(allowed_levels)}`**"
)

st.markdown("**⚡ Try a 1-Click Test Scenario (switch roles in the sidebar and compare):**")
col1, col2, col3, col4 = st.columns(4)

sample_prompts = [
    ("💰 L5 Salary Band", "What is the salary band and bonus for a Senior Software Engineer (L5)?"),
    ("🚨 Fix Error NEXA-503", "How do I mitigate production error code NEXA-503?"),
    ("🤝 Project Apollo M&A", "What company is NexaCorp acquiring in Project Apollo and for how much?"),
    ("🏖️ PTO & Sick Leave", "How many PTO and sick leave days do full-time employees get?"),
]

clicked_prompt = None
for col, (label, full_question) in zip([col1, col2, col3, col4], sample_prompts):
    with col:
        if st.button(label, use_container_width=True):
            clicked_prompt = full_question

st.divider()

# 6. Initialize Chat History in Session State
if "messages" not in st.session_state:
    st.session_state.messages = []

# Render previous messages on screen
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("trace"):
            with st.expander("🔍 Under the Hood: RBAC Filter & Reranked Chunks"):
                trace = msg["trace"]
                st.markdown(
                    f"**Role Tested:** `{trace['role']}` | "
                    f"**Allowed Tiers:** `{', '.join(trace['allowed_levels'])}` | "
                    f"**LLM:** `{trace['model_used']}`"
                )
                for idx, chunk in enumerate(trace["chunks"], start=1):
                    score_txt = (
                        f" | Relevance Score: `{chunk['score']:.4f}`"
                        if chunk["score"] is not None
                        else ""
                    )
                    st.markdown(
                        f"**Chunk {idx}:** `{chunk['source']}` "
                        f"(Clearance: `{chunk['access_level']}`{score_txt})"
                    )
                    st.code(chunk["text"], language="markdown")

# 7. Handle New User Input (either typed or clicked from sample buttons)
user_question = st.chat_input("Ask a question about NexaCorp policies, runbooks, or executive memos...")
active_query = clicked_prompt or user_question

if active_query:
    # Show user message
    st.session_state.messages.append({"role": "user", "content": active_query})
    with st.chat_message("user"):
        st.markdown(active_query)

    # Generate & display assistant response + RAG trace
    with st.chat_message("assistant"):
        with st.spinner(f"Searching `{', '.join(allowed_levels)}` docs & reranking..."):
            result = ask_nexacorp(active_query, role=selected_role)

        st.markdown(result["answer"])

        # Prepare lightweight trace dictionary for session state
        trace_data = {
            "role": result["role"],
            "allowed_levels": result["allowed_levels"],
            "model_used": result["model_used"],
            "chunks": [
                {
                    "source": d.metadata.get("source", "unknown"),
                    "access_level": d.metadata.get("access_level", "unknown"),
                    "score": d.metadata.get("relevance_score"),
                    "text": d.page_content,
                }
                for d in result["retrieved_docs"]
            ],
        }

        with st.expander("🔍 Under the Hood: RBAC Filter & Reranked Chunks"):
            st.markdown(
                f"**Role Tested:** `{trace_data['role']}` | "
                f"**Allowed Tiers:** `{', '.join(trace_data['allowed_levels'])}` | "
                f"**LLM:** `{trace_data['model_used']}`"
            )
            for idx, chunk in enumerate(trace_data["chunks"], start=1):
                score_txt = (
                    f" | Relevance Score: `{chunk['score']:.4f}`"
                    if chunk["score"] is not None
                    else ""
                )
                st.markdown(
                    f"**Chunk {idx}:** `{chunk['source']}` "
                    f"(Clearance: `{chunk['access_level']}`{score_txt})"
                )
                st.code(chunk["text"], language="markdown")

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result["answer"],
            "trace": trace_data,
        }
    )