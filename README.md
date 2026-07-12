# Startup Blueprint Generator Agent

> Transform your startup idea into an actionable business blueprint with AI — powered by IBM watsonx.

---

## Overview

The **Startup Blueprint Generator Agent** is an AI-powered web application built with Python and Streamlit. It takes a raw startup idea and a handful of contextual inputs, then produces a comprehensive, structured business blueprint across ten strategic dimensions.

This project is designed for:
- Aspiring entrepreneurs who need a fast, structured starting point
- College project demonstrations
- GitHub portfolio showcasing agentic AI + IBM watsonx integration

**Current state:** A fully functional demo mode generates rich, structured blueprint content from user inputs without any external API calls. The IBM watsonx backend integration point is clearly marked and ready to be connected.

---

## Features

- Professional multi-section blueprint output
  - Executive Summary, Business Model Canvas, Market Analysis, Competitor Analysis
  - Revenue Model, Go-to-Market Strategy, Funding Recommendations
  - Financial Planning, Risk Assessment, Implementation Roadmap
- Clean IBM-inspired UI built with Streamlit
- Modular backend — swap the demo engine for IBM watsonx in one function call
- No credentials required to run in demo mode

---

## Project Structure

```
startup-blueprint-generator/
├── app.py                  # Streamlit UI (entry point)
├── backend/
│   ├── __init__.py
│   └── agent.py            # AI backend: demo stub + watsonx integration hook
├── requirements.txt
├── .env.example            # Environment variable template
├── .gitignore
└── README.md
```

---

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/your-username/startup-blueprint-generator.git
cd startup-blueprint-generator
```

### 2. Create and activate a virtual environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables (optional for demo mode)

```bash
cp .env.example .env
# Edit .env and add your IBM watsonx credentials if you have them
```

### 5. Run the application

```bash
streamlit run app.py
```

The app will open automatically in your browser at `http://localhost:8501`.

---

## Connecting IBM watsonx (Future)

1. Obtain credentials from [IBM Cloud](https://cloud.ibm.com):
   - `WATSONX_API_KEY`
   - `WATSONX_PROJECT_ID`
   - `WATSONX_URL`
2. Add them to your `.env` file (see `.env.example`)
3. In `backend/agent.py`:
   - Uncomment the `ibm-watsonx-ai` import block
   - Uncomment `_watsonx_blueprint()` and implement response parsing
   - In `generate_blueprint()`, replace `_demo_blueprint(inputs)` with `_watsonx_blueprint(inputs)`
4. Uncomment `ibm-watsonx-ai>=1.0.0` in `requirements.txt` and run `pip install -r requirements.txt`

---

## Technology Stack

| Layer          | Technology                        |
|----------------|-----------------------------------|
| Frontend       | Python, Streamlit                 |
| AI Backend     | IBM watsonx (Granite / LLM)       |
| AI Architecture| Agentic AI, RAG (planned)         |
| Config         | python-dotenv                     |
| Deployment     | Streamlit Community Cloud / Docker|

---

## Disclaimer

AI-generated business information is provided for planning and educational purposes only. All recommendations should be independently validated with domain experts, legal counsel, and financial advisors before making business decisions.

---

## License

MIT — see `LICENSE` for details.
