# Influencer Campaign Ops Copilot

An AI-powered, multi-model Copilot that helps brands plan, run, and track influencer campaigns end-to-end.

Built for the IBM watsonx hackathon, this project combines:

- **IBM watsonx Orchestrate Agents** (chat-based Copilot)
- **FastAPI backend on Google Cloud Run** (PDF export + analytics)
- Optional **CSV ingestion** for influencer & deliverables data

---

## 🚀 What It Does

The Copilot helps marketers:

- Create campaigns from natural-language briefs  
- Select influencers and build an allocation plan within budget  
- Predict expected reach, engagements, and conversions  
- Track deliverables and overdue items  
- Draft & send reminder emails to overdue influencers  
- Generate a 1-page campaign health summary  
- Export a **downloadable PDF report** of the campaign + influencer plan  

All via **simple chat**, powered by watsonx Agents.

---

## 🧠 Architecture Overview

- **Frontend / UX**
  - Static `index.html` page
  - Embedded IBM watsonx Orchestrate chat using `wxoLoader.js`
  - Chat talks to your configured **Influencer Campaign Ops Copilot** agent

- **Backend (this repo)**
  - `FastAPI` app exposed via `app.py`
  - Deployed to **Google Cloud Run**
  - Implements API endpoints:
    - `POST /export-pdf` – generate campaign PDF (and return downloadable file)
    - `POST /send-reminders` – simulate sending reminder emails
    - `POST /update-deliverable` – update deliverable status (in-memory store)
    - `POST /dashboard` – return campaign dashboard metrics (demo data)
    - `POST /predict-performance` – return forecast for reach/engagements/conversions

- **Agent (configured in watsonx Orchestrate)**
  - Behavior prompt wired to:
    - Call the backend for PDFs, reminders, dashboard & predictions
    - Simulate influencers, deliverables & performance when backend data is missing
    - Use **LLM reasoning + simple math** for forecasting

---

## 📁 Project Structure

```text
.
├── app.py                 # FastAPI backend (Cloud Run)
├── requirements.txt       # Python dependencies
├── Dockerfile             # Container definition for Cloud Run
├── sample_data/
│   ├── influencers_sample.csv
│   └── deliverables_sample.csv
├── docs/
│   ├── behavior_prompt.md # Full behavior prompt used in watsonx agent
│   └── test_prompts.md    # Demo/test prompts for judges
└── .gitignore
