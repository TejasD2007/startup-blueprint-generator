"""
app.py – Startup Blueprint Generator Agent
Streamlit UI entry point.
"""

import streamlit as st
from backend.agent import (
    BlueprintError,
    SECTION_LABELS,
    generate_blueprint,
    watsonx_available,
)

# ──────────────────────────────────────────────────────────────────────────────
# Page configuration
# ──────────────────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Startup Blueprint Generator Agent",
    page_icon="assets/favicon.png" if False else "🧩",  # swap for real icon
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────────────────────────────────────
# Global CSS
# ──────────────────────────────────────────────────────────────────────────────

st.markdown(
    """
    <style>
    /* ── Typography & base ── */
    html, body, [class*="css"] {
        font-family: -apple-system, "Segoe UI", system-ui, sans-serif;
    }

    /* ── Header banner ── */
    .hero-banner {
        background: #0f3460;
        border-radius: 10px;
        padding: 2.4rem 2.8rem 2rem 2.8rem;
        margin-bottom: 2rem;
        color: #ffffff;
    }
    .hero-banner h1 {
        font-size: 2.1rem;
        font-weight: 700;
        margin: 0 0 0.45rem 0;
        letter-spacing: -0.3px;
        color: #ffffff;
    }
    .hero-banner p.subtitle {
        font-size: 1.08rem;
        opacity: 0.88;
        margin: 0 0 0.8rem 0;
        color: #cdd9f0;
    }
    .hero-banner .powered-by {
        display: inline-block;
        background: rgba(255,255,255,0.12);
        border: 1px solid rgba(255,255,255,0.25);
        border-radius: 20px;
        padding: 3px 14px;
        font-size: 0.78rem;
        letter-spacing: 0.4px;
        color: #dce8ff;
    }

    /* ── Form card ── */
    .form-card {
        background: #f7f8fa;
        border: 1px solid #e5e7eb;
        border-radius: 10px;
        padding: 1.6rem 2rem 1.2rem 2rem;
        margin-bottom: 1.6rem;
    }
    .form-card h3 {
        font-size: 1.05rem;
        font-weight: 600;
        color: #1f2328;
        margin-top: 0;
        margin-bottom: 1.1rem;
        padding-bottom: 0.55rem;
        border-bottom: 2px solid #3b82d4;
        display: inline-block;
    }

    /* ── Demo banner ── */
    .demo-notice {
        background: #fffbeb;
        border-left: 4px solid #f59e0b;
        border-radius: 0 6px 6px 0;
        padding: 0.75rem 1.1rem;
        margin-bottom: 1.8rem;
        font-size: 0.87rem;
        color: #92400e;
    }

    /* ── Blueprint section card ── */
    .bp-card {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 10px;
        padding: 1.4rem 1.8rem 1.2rem 1.8rem;
        margin-bottom: 1.2rem;
    }
    .bp-card h2 {
        font-size: 1rem;
        font-weight: 700;
        color: #0f3460;
        margin: 0 0 0.9rem 0;
        padding-bottom: 0.5rem;
        border-bottom: 1px solid #e5e7eb;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .bp-card .content {
        font-size: 0.91rem;
        color: #374151;
        line-height: 1.7;
        white-space: pre-wrap;
    }

    /* ── Section number badge ── */
    .sec-badge {
        display: inline-block;
        background: #3b82d4;
        color: #fff;
        border-radius: 50%;
        width: 22px;
        height: 22px;
        line-height: 22px;
        text-align: center;
        font-size: 0.72rem;
        font-weight: 700;
        margin-right: 8px;
        vertical-align: middle;
    }

    /* ── Sidebar ── */
    section[data-testid="stSidebar"] {
        background: #f0f4fa;
    }
    .sidebar-section {
        background: #ffffff;
        border: 1px solid #dde3ed;
        border-radius: 8px;
        padding: 1rem 1.1rem;
        margin-bottom: 1rem;
        font-size: 0.86rem;
        color: #374151;
        line-height: 1.65;
    }
    .sidebar-section h4 {
        font-size: 0.82rem;
        font-weight: 700;
        color: #0f3460;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin: 0 0 0.6rem 0;
    }
    .tag {
        display: inline-block;
        background: #e8f0fd;
        color: #1e4ea6;
        border-radius: 4px;
        padding: 2px 8px;
        font-size: 0.75rem;
        margin: 2px 3px 2px 0;
        font-weight: 500;
    }

    /* ── Generate button ── */
    div[data-testid="stButton"] > button {
        background: #0f3460 !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 6px !important;
        padding: 0.65rem 2.2rem !important;
        font-size: 1rem !important;
        font-weight: 600 !important;
        letter-spacing: 0.2px !important;
        width: 100%;
    }
    div[data-testid="stButton"] > button:hover {
        background: #16213e !important;
    }

    /* ── Divider ── */
    hr { border-color: #e5e7eb; }

    /* ── Hide Streamlit default chrome ── */
    #MainMenu { visibility: hidden; }
    footer    { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ──────────────────────────────────────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        """
        <div style="text-align:center; padding:0.8rem 0 1.2rem 0;">
            <span style="font-size:1.6rem; font-weight:800; color:#0f3460;
                         letter-spacing:-0.5px;">Blueprint</span>
            <span style="font-size:1.6rem; font-weight:300; color:#3b82d4;">Gen</span>
            <div style="font-size:0.7rem; color:#57606a; margin-top:2px;
                        text-transform:uppercase; letter-spacing:1px;">
                Startup Intelligence
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="sidebar-section">
            <h4>About</h4>
            The Startup Blueprint Generator Agent turns a raw idea into a
            structured, investor-ready business plan in seconds — powered by
            IBM watsonx agentic AI.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="sidebar-section">
            <h4>How It Works</h4>
            <ol style="margin:0; padding-left:1.1rem;">
                <li>Fill in your startup details</li>
                <li>Click <strong>Generate Blueprint</strong></li>
                <li>The AI agent analyses your inputs</li>
                <li>A structured 10-section blueprint is produced</li>
                <li>Use it as a foundation for pitch decks &amp; planning</li>
            </ol>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="sidebar-section">
            <h4>Technology Stack</h4>
            <span class="tag">IBM watsonx</span>
            <span class="tag">Agentic AI</span>
            <span class="tag">RAG</span>
            <span class="tag">Python</span>
            <span class="tag">Streamlit</span>
            <span class="tag">Granite LLM</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="sidebar-section" style="border-left: 3px solid #f59e0b;">
            <h4>Disclaimer</h4>
            AI-generated business information is for planning and educational
            purposes only. Always validate recommendations with qualified legal,
            financial, and domain experts before making business decisions.
        </div>
        """,
        unsafe_allow_html=True,
    )

    _mode_label = "Live · IBM watsonx" if watsonx_available() else "Demo Mode"
    st.markdown(
        f"<div style='text-align:center; font-size:0.72rem; color:#9ca3af;"
        f" margin-top:1.5rem;'>v1.0 · {_mode_label} · MIT License</div>",
        unsafe_allow_html=True,
    )

# ──────────────────────────────────────────────────────────────────────────────
# Hero header
# ──────────────────────────────────────────────────────────────────────────────

st.markdown(
    """
    <div class="hero-banner">
        <h1>Startup Blueprint Generator Agent</h1>
        <p class="subtitle">
            Transform your startup idea into an actionable business blueprint with AI
        </p>
        <span class="powered-by">Powered by IBM watsonx</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ──────────────────────────────────────────────────────────────────────────────
# Input form
# ──────────────────────────────────────────────────────────────────────────────

st.markdown(
    '<div class="form-card"><h3>Your Startup Details</h3>',
    unsafe_allow_html=True,
)

idea = st.text_area(
    "Startup idea / problem statement",
    placeholder=(
        "Describe your startup idea or the problem you are solving. "
        "Be as specific as possible — e.g. 'An AI-powered platform that helps "
        "small restaurants reduce food waste by predicting daily demand.'"
    ),
    height=130,
    key="idea",
)

col1, col2 = st.columns(2)

with col1:
    industry = st.selectbox(
        "Industry or sector",
        [
            "Technology / SaaS",
            "FinTech",
            "HealthTech",
            "EdTech",
            "E-Commerce / Retail",
            "Food & Beverage",
            "AgriTech",
            "CleanTech / Sustainability",
            "Logistics & Supply Chain",
            "Media & Entertainment",
            "Real Estate / PropTech",
            "Legal / LegalTech",
            "HR / Future of Work",
            "Travel & Hospitality",
            "Other",
        ],
        key="industry",
    )
    location = st.text_input(
        "Location / country",
        placeholder="e.g. India, United States, Nigeria, UK",
        key="location",
    )
    stage = st.selectbox(
        "Current startup stage",
        [
            "Idea / Pre-Validation",
            "MVP / Prototype",
            "Early Traction (< 100 users)",
            "Growth Stage (100 – 10k users)",
            "Scale Stage (10k+ users)",
        ],
        key="stage",
    )

with col2:
    target_market = st.text_input(
        "Target market",
        placeholder="e.g. Small business owners aged 25–45, university students",
        key="target_market",
    )
    budget = st.selectbox(
        "Available budget",
        [
            "Under $5,000",
            "$5,000 – $25,000",
            "$25,000 – $100,000",
            "$100,000 – $500,000",
            "$500,000+",
            "Not yet determined",
        ],
        key="budget",
    )
    goal = st.text_input(
        "Main business goal",
        placeholder="e.g. Reach 1,000 paying customers in 12 months",
        key="goal",
    )

st.markdown("</div>", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────────
# Generate button
# ──────────────────────────────────────────────────────────────────────────────

generate_clicked = st.button("Generate Startup Blueprint", key="generate")

# ──────────────────────────────────────────────────────────────────────────────
# Blueprint output
# ──────────────────────────────────────────────────────────────────────────────

SECTION_ICONS = {
    "executive_summary":    "01",
    "business_model_canvas":"02",
    "market_analysis":      "03",
    "competitor_analysis":  "04",
    "value_proposition":    "05",
    "revenue_model":        "06",
    "marketing_strategy":   "07",
    "operations_plan":      "08",
    "financial_projection": "09",
    "action_plan":          "10",
}

if generate_clicked:
    # Validation
    missing = []
    if not idea.strip():
        missing.append("Startup idea / problem statement")
    if not location.strip():
        missing.append("Location / country")
    if not target_market.strip():
        missing.append("Target market")
    if not goal.strip():
        missing.append("Main business goal")

    if missing:
        st.error(
            "Please fill in the following required fields before generating: "
            + ", ".join(f"**{m}**" for m in missing)
        )
        st.stop()

    inputs = {
        "idea":          idea.strip(),
        "industry":      industry,
        "target_market": target_market.strip(),
        "location":      location.strip(),
        "budget":        budget,
        "stage":         stage,
        "goal":          goal.strip(),
    }

    with st.spinner("Calling IBM watsonx.ai — this may take 15–30 seconds…"
                    if watsonx_available()
                    else "Generating demo blueprint…"):
        try:
            blueprint, source = generate_blueprint(inputs)
        except BlueprintError as err:
            st.error(f"**Blueprint generation failed:** {err}")
            if err.raw_response:
                with st.expander("Raw model response (debug)"):
                    st.code(err.raw_response, language="text")
            st.stop()

    # ── Source notice ──
    if source == "demo":
        st.markdown(
            """
            <div class="demo-notice">
                <strong>Demo Output</strong> — This blueprint was generated in
                demo mode without calling an external AI model. Add your IBM
                watsonx credentials to <code>.env</code> to enable AI-powered
                generation.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div style="background:#f0fdf4; border-left:4px solid #22c55e;
                        border-radius:0 6px 6px 0; padding:0.75rem 1.1rem;
                        margin-bottom:1.8rem; font-size:0.87rem; color:#14532d;">
                <strong>AI-Generated Output</strong> — This blueprint was
                produced by IBM watsonx.ai. Review all recommendations with
                qualified advisors before making business decisions.
            </div>
            """,
            unsafe_allow_html=True,
        )
        # Show token/stop-reason debug info when available (written by backend)
        _wx_debug = st.session_state.pop("_wx_debug", None)
        if _wx_debug:
            with st.expander("Generation metadata (debug)", expanded=False):
                st.code(_wx_debug, language="text")

    # ── Blueprint header ──
    st.markdown(
        f"""
        <div style="margin-bottom:1.4rem;">
            <div style="font-size:1.4rem; font-weight:700; color:#0f3460;
                        margin-bottom:0.25rem;">
                Blueprint: {idea[:72] + ('…' if len(idea) > 72 else '')}
            </div>
            <div style="font-size:0.85rem; color:#57606a;">
                {industry} &nbsp;·&nbsp; {location} &nbsp;·&nbsp;
                {stage} &nbsp;·&nbsp; Budget: {budget}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Render sections ──
    for key, content in blueprint.items():
        badge = SECTION_ICONS.get(key, "")
        label = SECTION_LABELS.get(key, key.replace("_", " ").title())
        st.markdown(
            f"""
            <div class="bp-card">
                <h2>
                    <span class="sec-badge">{badge}</span>
                    {label}
                </h2>
                <div class="content">{content}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ── Footer actions ──
    st.markdown("<hr style='margin:2rem 0 1rem 0;'>", unsafe_allow_html=True)
    _footer_note = (
        "Generated by IBM watsonx.ai."
        if source == "watsonx"
        else "Demo blueprint — connect IBM watsonx for AI-powered analysis."
    )
    st.markdown(
        f"""
        <div style="font-size:0.82rem; color:#57606a; text-align:center;
                    padding-bottom:0.5rem;">
            {_footer_note} Always validate with qualified advisors before
            acting on any business recommendations.
        </div>
        """,
        unsafe_allow_html=True,
    )

else:
    # ── Empty state ──
    st.markdown(
        """
        <div style="text-align:center; padding:3.5rem 1rem 3rem 1rem;
                    color:#9ca3af;">
            <div style="font-size:2.8rem; margin-bottom:0.8rem;
                        color:#dde3ed;">&#9783;</div>
            <div style="font-size:1.05rem; font-weight:600; color:#6b7280;
                        margin-bottom:0.4rem;">
                Your blueprint will appear here
            </div>
            <div style="font-size:0.88rem;">
                Fill in your startup details above and click
                <strong>Generate Startup Blueprint</strong>.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
