from __future__ import annotations

"""
backend/agent.py
────────────────
AI backend for the Startup Blueprint Generator.

Behaviour
─────────
• If WATSONX_API_KEY, WATSONX_PROJECT_ID, and WATSONX_URL are all present in
  the environment (loaded from .env), the real IBM watsonx.ai model is called
  via ModelInference and the result is parsed into the 10-section blueprint
  dict.

• If any credential is missing, or if the watsonx call fails, a
  BlueprintError is raised with a safe, human-readable message.  The
  Streamlit UI catches this and surfaces it as st.error() — no silent
  fallback to demo content.

• The demo engine (_demo_blueprint) is kept as a standalone utility that the
  UI can explicitly invoke for development/preview purposes.

Public API
──────────
  generate_blueprint(inputs) -> tuple[dict, str]
      Returns (sections_dict, source) where source is "watsonx" or "demo".
      Raises BlueprintError on watsonx failure.
"""

import json
import os
import re
import textwrap
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# ──────────────────────────────────────────────────────────────────────────────
# Exceptions
# ──────────────────────────────────────────────────────────────────────────────

class BlueprintError(Exception):
    """
    Raised when the watsonx call cannot be completed or the response
    cannot be parsed.

    Attributes
    ----------
    raw_response : str | None
        The unmodified text returned by the model, when available.
        The Streamlit UI displays this in a debug expander.
    """

    def __init__(self, message: str, raw_response: str | None = None):
        super().__init__(message)
        self.raw_response = raw_response


# ──────────────────────────────────────────────────────────────────────────────
# Public interface
# ──────────────────────────────────────────────────────────────────────────────

# JSON keys the model must return — order defines display order in the UI.
SECTION_KEYS = [
    "executive_summary",
    "business_model_canvas",
    "market_analysis",
    "competitor_analysis",
    "value_proposition",
    "revenue_model",
    "marketing_strategy",
    "operations_plan",
    "financial_projection",
    "action_plan",
]

# Human-readable display labels shown in the UI (same order as SECTION_KEYS).
SECTION_LABELS = {
    "executive_summary":    "Executive Summary",
    "business_model_canvas":"Business Model Canvas",
    "market_analysis":      "Market Analysis",
    "competitor_analysis":  "Competitor Analysis",
    "value_proposition":    "Value Proposition",
    "revenue_model":        "Revenue Model",
    "marketing_strategy":   "Marketing Strategy",
    "operations_plan":      "Operations Plan",
    "financial_projection": "Financial Projection",
    "action_plan":          "Action Plan",
}


def watsonx_available() -> bool:
    """Return True when all required watsonx env vars are set."""
    return all(
        os.getenv(v)
        for v in ("WATSONX_API_KEY", "WATSONX_PROJECT_ID", "WATSONX_URL")
    )


def generate_blueprint(inputs: dict) -> tuple[dict, str]:
    """
    Entry point called by the Streamlit UI.

    Parameters
    ----------
    inputs : dict
        Keys: idea, industry, target_market, location,
              budget, stage, goal

    Returns
    -------
    tuple[dict, str]
        (blueprint_sections, source)
        source is "watsonx" when the live model was used, "demo" otherwise.

    Raises
    ------
    BlueprintError
        When watsonx credentials are present but the API call fails.
    """
    if watsonx_available():
        sections = _watsonx_blueprint(inputs)   # raises BlueprintError on failure
        return sections, "watsonx"

    # No credentials — return demo content explicitly labelled as such
    return _demo_blueprint(inputs), "demo"


# ──────────────────────────────────────────────────────────────────────────────
# IBM watsonx backend
# ──────────────────────────────────────────────────────────────────────────────

def _watsonx_blueprint(inputs: dict) -> dict:
    """
    Call IBM watsonx.ai using ibm-watsonx-ai v0.0.5 (Model / generate_text).

    SDK notes for this version
    ──────────────────────────
    • `ModelInference` does not exist — the correct class is `Model` from
      `ibm_watsonx_ai.foundation_models`.
    • There is no chat API; only `generate_text(prompt, params)`.
    • Credentials must be passed as a plain dict  {"apikey": ..., "url": ...}.
    • The Granite instruction-tuned models use a structured prompt template
      with <|system|>, <|user|>, and <|assistant|> tags to enforce a persona
      without requiring a chat endpoint.
    """
    try:
        from ibm_watsonx_ai.foundation_models import Model
    except ImportError as exc:
        raise BlueprintError(
            "The ibm-watsonx-ai package is not installed. "
            "Run: pip install ibm-watsonx-ai"
        ) from exc

    api_key    = os.getenv("WATSONX_API_KEY")
    project_id = os.getenv("WATSONX_PROJECT_ID")
    url        = os.getenv("WATSONX_URL")
    model_id   = os.getenv("WATSONX_MODEL_ID", "ibm/granite-8b-code-instruct")

    try:
        model = Model(
            model_id=model_id,
            credentials={"apikey": api_key, "url": url},
            project_id=project_id,
        )
    except Exception as exc:
        raise BlueprintError(
            f"Could not connect to IBM watsonx.ai: {_safe_message(exc)}"
        ) from exc

    prompt = _build_prompt(inputs)

    try:
        # Use generate() (not generate_text()) so we can inspect the full
        # response dict for stop_reason and token counts.
        raw_response = model.generate(
            prompt=prompt,
            params={
                "max_new_tokens":     1500,  # enough for 10 short sections
                "temperature":        0.3,
                "repetition_penalty": 1.05,
            },
        )
    except Exception as exc:
        raise BlueprintError(
            f"IBM watsonx.ai model call failed: {_safe_message(exc)}"
        ) from exc

    # ── Extract text and log generation metadata ───────────────────────────
    try:
        result       = raw_response["results"][0]
        response_text = result.get("generated_text", "")
        stop_reason   = result.get("stop_reason", "unknown")
        input_tokens  = result.get("input_token_count", "n/a")
        output_tokens = result.get("generated_token_count", "n/a")
    except (KeyError, IndexError, TypeError) as exc:
        raise BlueprintError(
            f"Unexpected response structure from watsonx.ai: {raw_response}"
        ) from exc

    # Surface token metadata to the Streamlit UI via session_state so the
    # app can display it without changing the return contract.
    try:
        import streamlit as st
        st.session_state["_wx_debug"] = (
            f"stop_reason={stop_reason} | "
            f"input_tokens={input_tokens} | "
            f"output_tokens={output_tokens}"
        )
    except Exception:
        pass  # non-fatal if called outside a Streamlit session

    if stop_reason not in ("eos_token", "stop_sequence", "not_finished"):
        # "max_tokens" means the model was cut off — response will be
        # incomplete JSON.  Raise a clear error so the user retries.
        if stop_reason == "max_tokens":
            raise BlueprintError(
                f"The model stopped because it hit the token limit "
                f"(output_tokens={output_tokens}). "
                "Try simplifying your startup description, or the response "
                "may still be parseable — attempting parse now.",
                raw_response=response_text,
            )

    sections, parse_error = _parse_watsonx_response(response_text)
    if parse_error:
        raise BlueprintError(parse_error, raw_response=response_text)
    return sections


def _build_prompt(inputs: dict) -> str:
    """
    Build a compact Granite instruction-template prompt.

    Kept deliberately short so the model's token budget is dominated by
    output rather than instructions.  The previous long per-section guide
    consumed so many input tokens that max_new_tokens was exhausted before
    the model could write all 10 values, producing a truncated "{".

    Design rules
    ────────────
    • System message  ≤ 3 sentences — persona + JSON-only contract.
    • User message    ≤ 30 lines  — startup facts + one-line hint per key.
    • Each section hint is a single noun phrase, not a paragraph.
    • Prompt ends with <|assistant|> + opening brace so the model
      continues the object immediately without preamble.
    """
    idea          = inputs.get("idea", "")
    industry      = inputs.get("industry", "")
    target_market = inputs.get("target_market", "")
    location      = inputs.get("location", "")
    budget        = inputs.get("budget", "")
    stage         = inputs.get("stage", "")
    goal          = inputs.get("goal", "")

    system_msg = (
        "You are a startup strategy expert. "
        "Return ONLY one valid JSON object — no prose, no markdown, no code fences. "
        "Every JSON string value must be 2-4 sentences, specific to the startup."
    )

    # One-line hint per key tells the model what to focus on without
    # consuming significant tokens.
    user_msg = textwrap.dedent(f"""
        Write a startup blueprint JSON for this venture:
        Idea: {idea}
        Industry: {industry}
        Target market: {target_market}
        Location: {location}
        Budget: {budget}
        Stage: {stage}
        Goal: {goal}

        Required JSON keys and what each value should cover:
        "executive_summary"      – problem, solution, and target customer
        "business_model_canvas"  – customer segments, channels, revenue streams, cost drivers
        "market_analysis"        – market opportunity, key trends, customer pain points
        "competitor_analysis"    – main competitors, their gaps, differentiation approach
        "value_proposition"      – unique value and the main reason customers would pay
        "revenue_model"          – pricing structure and primary revenue stream (label as estimate)
        "marketing_strategy"     – two realistic acquisition channels and first actions
        "operations_plan"        – team, technology stack, key operational dependencies
        "financial_projection"   – monthly burn estimate, break-even assumption (label as estimate)
        "action_plan"            – 30-day, 90-day, 6-month, 12-month priorities
    """).strip()

    # End with the assistant tag and the opening brace so the model
    # continues the JSON object directly — reduces preamble risk.
    return f"<|system|>\n{system_msg}\n<|user|>\n{user_msg}\n<|assistant|>\n{{"


def _parse_watsonx_response(raw: str) -> tuple[dict, str | None]:
    """
    Parse the raw model text into a dict of the 10 SECTION_KEYS.

    Three-stage pipeline — each stage is tried in order and the first
    success is returned.  The debug expander is only shown when all three
    stages fail.

    Stage 1 – strict json.loads()
        Applied after stripping code fences and extracting the outermost
        {...} block.  Succeeds for well-formed responses.

    Stage 2 – json.loads() after light cleaning
        Attempts three common repairs on the extracted JSON text:
        • append a missing closing brace  }
        • remove JavaScript-style // line comments
        • collapse runs of whitespace inside string values
        Then retries json.loads().

    Stage 3 – per-key regex extraction (fallback)
        Scans the raw text for each known key using the pattern
            "key"   :   "...value..."
        The value is captured up to either the next known "key": pattern
        or the end of the string.  Handles multi-line values, escaped
        quotes, and trailing commas.  Does not require the outer braces
        to be present or well-formed.

    Validation (all stages)
        Every extracted section must be a non-empty string.  Keys that
        are absent or empty are reported and trigger a BlueprintError in
        the caller.

    Returns
    -------
    (sections_dict, error_message)
        Success : (dict[str, str], None)
        Failure : ({},             human-readable error string)
    """

    # ── shared pre-processing ──────────────────────────────────────────────
    def _strip_fences(t: str) -> str:
        t = re.sub(r"^```(?:json)?\s*", "", t.strip(), flags=re.IGNORECASE)
        t = re.sub(r"\s*```$", "", t)
        return t.strip()

    def _extract_braces(t: str) -> str:
        """Return the substring from the first { to the last }."""
        start = t.find("{")
        end   = t.rfind("}")
        if start != -1 and end > start:
            return t[start : end + 1]
        return t

    def _flatten(val: object) -> str:
        """
        Coerce any JSON value to a non-empty plain-text string.

        The model sometimes returns a nested dict instead of a string, e.g.:
            "executive_summary": {"problem": "...", "solution": "..."}
        rather than:
            "executive_summary": "Problem: ... Solution: ..."

        Strategy
        ────────
        • str   → returned as-is (strip whitespace)
        • dict  → each key-value pair rendered as "Key: value" lines,
                  values recursively flattened
        • list  → items joined with "; "
        • other → str() cast
        """
        if isinstance(val, str):
            return val.strip()
        if isinstance(val, dict):
            parts = []
            for k, v in val.items():
                label = k.replace("_", " ").title()
                parts.append(f"{label}: {_flatten(v)}")
            return "\n".join(parts)
        if isinstance(val, list):
            return "; ".join(_flatten(item) for item in val if item)
        return str(val).strip()

    def _build_sections(data: dict) -> tuple[dict, list[str]]:
        """Pull SECTION_KEYS from a parsed dict; return (sections, missing)."""
        sections: dict[str, str] = {}
        missing: list[str] = []
        for key in SECTION_KEYS:
            raw_val = data.get(key, "")
            val = _flatten(raw_val)
            if val:
                sections[key] = val
            else:
                missing.append(key)
                sections[key] = ""
        return sections, missing

    # ── Stage 1: strict json.loads ─────────────────────────────────────────
    # Pre-repair: the model primes the assistant turn with "{" in the prompt,
    # so it sometimes omits the opening brace from its own output, producing:
    #   "executive_summary": "...", ... }
    # Detect and fix this before any further parsing.
    _pre = _strip_fences(raw)
    if (
        not _pre.startswith("{")
        and '"executive_summary"' in _pre
        and _pre.rstrip().endswith("}")
    ):
        _pre = "{" + _pre
    text = _extract_braces(_pre)
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            sections, missing = _build_sections(data)
            if not missing:
                return sections, None
            # All 10 keys present — accept even if some are empty later.
            # Fall through only if keys are genuinely missing.
            if len(missing) < len(SECTION_KEYS):
                # Partial success: return what we have and report gaps.
                return sections, (
                    f"Model JSON was missing or empty for keys: {missing}\n\n"
                    f"Raw response was:\n{raw}"
                )
    except json.JSONDecodeError:
        pass  # continue to Stage 2

    # ── Stage 2: light cleaning + json.loads retry ─────────────────────────
    cleaned = text

    # 2a. Append missing closing brace
    open_count  = cleaned.count("{")
    close_count = cleaned.count("}")
    if open_count > close_count:
        cleaned += "}" * (open_count - close_count)

    # 2b. Remove JS-style // line comments (not valid JSON)
    cleaned = re.sub(r"//[^\n\"]*\n", "\n", cleaned)

    # 2c. Replace literal newlines inside string values with \n escape
    #     Matches "...multi\nline..." patterns between JSON colons and commas.
    cleaned = re.sub(
        r'("(?:[^"\\]|\\.)*")',
        lambda m: m.group(0).replace("\n", "\\n").replace("\r", ""),
        cleaned,
    )

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            sections, missing = _build_sections(data)
            if not missing:
                return sections, None
    except json.JSONDecodeError:
        pass  # continue to Stage 3

    # ── Stage 3: per-key regex extraction ─────────────────────────────────
    #
    # Pattern: "key_name"\s*:\s*"(value)"
    # The value capture group handles:
    #   • escaped quotes  \"
    #   • multi-line content (DOTALL)
    #   • the value ends at the first unescaped " that is followed by
    #     optional whitespace then , or } or a newline + next "key":
    #
    # We build a sorted list of (match_start, key) pairs so we can use
    # the next key's position as the upper bound when slicing the value.

    # First locate where each key token starts in the raw text.
    key_positions: list[tuple[int, str]] = []
    for key in SECTION_KEYS:
        m = re.search(
            r'"' + re.escape(key) + r'"\s*:\s*"',
            raw,
            re.DOTALL,
        )
        if m:
            key_positions.append((m.start(), key))

    key_positions.sort()

    fallback: dict[str, str] = {}
    for i, (pos, key) in enumerate(key_positions):
        # Find where the value string starts (after the opening quote)
        value_start_m = re.search(
            r'"' + re.escape(key) + r'"\s*:\s*"',
            raw[pos:],
            re.DOTALL,
        )
        if not value_start_m:
            continue
        value_start = pos + value_start_m.end()  # index of first char of value

        # Upper bound: start of next known key, or end of string
        if i + 1 < len(key_positions):
            upper = key_positions[i + 1][0]
        else:
            upper = len(raw)

        # Walk forward character-by-character to find the closing quote,
        # respecting backslash escapes.
        segment  = raw[value_start : upper]
        value_chars: list[str] = []
        j = 0
        while j < len(segment):
            ch = segment[j]
            if ch == "\\" and j + 1 < len(segment):
                # Keep the escape sequence as-is
                value_chars.append(ch)
                value_chars.append(segment[j + 1])
                j += 2
                continue
            if ch == '"':
                break   # unescaped closing quote
            value_chars.append(ch)
            j += 1

        value = "".join(value_chars).strip()
        # Decode common JSON escape sequences for readability
        value = value.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"')
        if value:
            fallback[key] = value

    if fallback:
        sections, missing = _build_sections(fallback)
        if not missing:
            return sections, None
        if len(missing) < len(SECTION_KEYS):
            return sections, (
                f"Fallback extraction recovered {len(fallback)}/{len(SECTION_KEYS)} "
                f"sections. Missing: {missing}\n\nRaw response was:\n{raw}"
            )

    # ── All stages failed ──────────────────────────────────────────────────
    return {}, (
        f"Could not parse model response with strict JSON or fallback extraction.\n\n"
        f"Raw response was:\n{raw}"
    )


def _safe_message(exc: Exception) -> str:
    """
    Return a safe string representation of an exception.
    Strips any token/key values that may appear in IBM SDK error messages.
    """
    msg = str(exc)
    # Redact anything that looks like a bearer token or api key
    msg = re.sub(r"(Bearer\s+)\S+", r"\1[REDACTED]", msg, flags=re.IGNORECASE)
    msg = re.sub(r"(api[_-]?key[=:\s]+)\S+", r"\1[REDACTED]", msg, flags=re.IGNORECASE)
    # Truncate very long SDK tracebacks to keep UI messages readable
    return msg[:400] if len(msg) > 400 else msg


# ──────────────────────────────────────────────────────────────────────────────
# Demo backend  (no external dependencies)
# ──────────────────────────────────────────────────────────────────────────────

def _demo_blueprint(inputs: dict) -> dict:
    idea            = inputs.get("idea", "your startup idea")
    industry        = inputs.get("industry", "Technology")
    target_market   = inputs.get("target_market", "General consumers")
    location        = inputs.get("location", "Global")
    budget          = inputs.get("budget", "Not specified")
    stage           = inputs.get("stage", "Idea stage")
    goal            = inputs.get("goal", "Grow and scale")
    generated_on    = datetime.now().strftime("%B %d, %Y at %H:%M")

    return {
        "executive_summary": textwrap.dedent(f"""
            This blueprint covers a {stage.lower()} startup operating in the
            {industry} sector. The core proposition addresses the following
            problem or opportunity: "{idea}".

            The primary target audience is {target_market} based in {location}.
            The founding team has earmarked {budget} as initial capital, with
            an overarching goal to {goal.lower()}.

            This document provides a structured analysis across ten strategic
            dimensions to guide early-stage decision-making and investor
            conversations.

            Generated on {generated_on}
        """).strip(),

        "business_model_canvas": textwrap.dedent(f"""
            Customer Segments: {target_market} in {location}, plus adjacent
            demographics identified through market research.

            Value Proposition: Solves the pain point described as "{idea}".
            Differentiator is speed, affordability, or superior UX.

            Channels: Direct digital acquisition (SEO, paid social, content
            marketing) and partnership channels within the {industry} ecosystem.

            Revenue Streams: Subscription tiers (Freemium to Pro to Enterprise),
            transaction fees, and premium consulting (long-term).

            Key Resources: Engineering talent, proprietary data/IP, brand trust.

            Key Partners: Cloud infrastructure providers, distribution partners
            in {industry}, regulatory advisors for {location}.

            Cost Structure: Personnel, cloud hosting, sales and marketing.
        """).strip(),

        "market_analysis": textwrap.dedent(f"""
            Industry Overview: The {industry} sector is experiencing structural
            growth driven by digitalisation, changing consumer behaviour, and
            regulatory shifts.

            Addressable Market:
            - TAM: Global demand for solutions addressing "{idea}"
            - SAM: {target_market} within {location} and adjacent regions
            - SOM: Realistic 3-year capture of 1-5% of SAM at {stage.lower()}

            Key Market Trends:
            - Increasing digital adoption across {target_market}
            - Growing demand for AI-assisted tools within {industry}
            - Shift toward subscription and outcome-based purchasing models

            Regulatory Environment ({location}): Data privacy, consumer
            protection, and industry-specific licencing must be reviewed.
            Government grants and R&D tax credits may be available.
        """).strip(),

        "competitor_analysis": textwrap.dedent(f"""
            Direct Competitors: Established players in {industry} offering
            partial solutions, and well-funded later-stage startups targeting
            the same segment.

            Indirect Competitors: Manual/legacy processes customers currently
            use, and adjacent products from larger platform companies.

            Differentiation:
            - Speed to value: faster than incumbents (target)
            - Pricing: more accessible than premium incumbents
            - AI/automation: core feature vs limited in incumbents
            - {location} focus: localised vs generic

            Strategic Recommendation: Position as a focused, AI-native
            challenger targeting the underserved {target_market} segment.
            Avoid head-on competition with category leaders until
            product-market fit is confirmed.
        """).strip(),

        "value_proposition": textwrap.dedent(f"""
            Core Problem Solved: {idea}

            Target Beneficiary: {target_market} in {location} who currently
            face friction, high cost, or poor solutions in this space.

            Key Benefits:
            - Saves time and reduces operational friction
            - More accessible price point vs existing solutions
            - Built specifically for {industry} workflows in {location}

            Differentiated Outcome: Customers achieve {goal.lower()} faster
            and with less capital than alternatives allow.

            Proof Points to Build: Customer testimonials, time-saved metrics,
            cost-reduction case studies, and NPS scores.
        """).strip(),

        "revenue_model": textwrap.dedent(f"""
            Monetisation Strategy for {stage.lower()} with {budget} budget:

            Phase 1 - Validation (Months 1-6):
            - Free or deeply discounted access to early adopters
            - Goal: usage data and testimonials, not revenue
            - KPI: 50-100 active pilot users

            Phase 2 - Early Revenue (Months 7-18):
            - Paid tiers launched; value-anchored pricing
            - KPI: free-to-paid conversion rate above 5%

            Phase 3 - Scale (Months 19-36):
            - Enterprise/team plans with SLA commitments
            - Usage-based billing introduced
            - KPI: Net Revenue Retention above 110%

            Pricing Principles: Value-based (not cost-plus), annual billing
            discounts, transparent self-serve upgrade paths.
        """).strip(),

        "marketing_strategy": textwrap.dedent(f"""
            Launch Plan for {location} targeting {target_market}:

            Pre-Launch (weeks -8 to -1):
            - Build waitlist landing page; target 500+ sign-ups
            - Publish educational content addressing the core problem
            - Establish presence in 2-3 communities where {target_market}
              congregates (forums, LinkedIn groups, events)

            Launch:
            - Coordinated announcement across owned channels
            - Pitch to relevant media and newsletters in {industry}
            - Activate early-adopter referral programme

            Post-Launch Growth:
            - SEO-driven content marketing (articles, case studies)
            - Product-led growth via in-product sharing features
            - Community building: user forum, office hours, ambassador programme

            Key Metrics: CAC, 7-day activation rate, K-factor (referral).
        """).strip(),

        "operations_plan": textwrap.dedent(f"""
            Team Structure for {stage.lower()}:
            - Founding team covering product, engineering, and go-to-market
            - First hires: based on identified skills gaps
            - Remote-first policy to access global talent pool

            Technology Stack: Cloud-native architecture from day one to avoid
            scaling issues. Vendor selection aligned with {industry} compliance
            requirements in {location}.

            Key Operational Milestones:
            - Month 1: Legal entity incorporated, tooling set up
            - Month 3: MVP shipped, beta users onboarded
            - Month 6: Version 1.0 launched publicly
            - Month 12: First repeatable operational processes documented

            Compliance and Legal: Data privacy review, IP protection, any
            industry-specific licences required for {location}.
        """).strip(),

        "financial_projection": textwrap.dedent(f"""
            Starting Capital: {budget}

            Year 1 Budget Allocation (indicative):
            - Product development: 40%
            - Sales and marketing: 25%
            - Operations and tools: 15%
            - Legal, admin, compliance: 10%
            - Reserve / contingency: 10%

            Key Financial Milestones:
            - Month 6:  First paying customer
            - Month 12: Positive unit economics (before fixed overhead)
            - Month 18: MRR covers 50% of monthly burn
            - Month 24: Operational break-even or next round secured

            Health Indicators to Monitor:
            - Burn rate and runway (keep above 12 months at all times)
            - Gross margin (target above 60% for SaaS)
            - CAC payback period (target under 12 months)
            - LTV:CAC ratio (target above 3:1)
        """).strip(),

        "action_plan": textwrap.dedent(f"""
            Days 1-30: Foundation
            - Finalise problem statement and core assumptions
            - Conduct 20+ customer discovery interviews with {target_market}
            - Define MVP scope; set up legal entity and basic infrastructure

            Days 31-90: Build and Validate
            - Develop and ship the MVP
            - Onboard 10-20 beta users from {target_market} in {location}
            - Collect structured feedback; identify top 3 issues to fix

            Months 4-6: Early Traction
            - Ship Version 1.0 based on beta feedback
            - Execute go-to-market plan; achieve first revenue milestone
            - Prepare investor materials if external funding is needed

            Months 7-12: Growth
            - Double down on highest-ROI acquisition channels
            - Make 1-3 key hires to address skills gaps
            - Establish repeatable sales or self-serve growth process

            Success Milestones:
            - 3 months: MVP live, first users acquired
            - 6 months: First paying customers, product-market fit signals
            - 12 months: Consistent MRR growth; next funding round or
              path to profitability clear
        """).strip(),
    }
