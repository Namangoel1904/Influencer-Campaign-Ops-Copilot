from fastapi import FastAPI, Response, Request, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import json
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from pathlib import Path
import csv
from fastapi.responses import HTMLResponse

app = FastAPI()

# -------------------------------------------------------------------
# MODELS
# -------------------------------------------------------------------

class Influencer(BaseModel):
    id: Optional[int] = None
    name: str
    platform: Optional[str] = "Unknown"
    niche: Optional[str] = "Unknown"
    reach: Optional[int] = 0
    estimated_cost: Optional[int] = 0
    role_in_campaign: Optional[str] = "creator"


class CampaignExportRequest(BaseModel):
    campaign_id: str = "UNKNOWN_CAMPAIGN"
    campaign_name: str = "Campaign Report"
    objective: Optional[str] = None
    budget_total: Optional[int] = 0
    currency: Optional[str] = "USD"
    platforms: List[str] = []
    target_audience: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None

    # allow string OR list OR null
    key_messages: Optional[Any] = None
    strategy_notes: Optional[Any] = None

    # allow anything, we normalize later
    influencers: List[Any] = []


class Reminder(BaseModel):
    influencer_name: str
    influencer_email: str
    platform: str
    content_type: str
    days_overdue: int
    message: str


class ReminderRequest(BaseModel):
    campaign_id: str
    reminders: List[Reminder]


class DeliverableUpdateRequest(BaseModel):
    deliverable_id: str
    new_status: str


class DashboardRequest(BaseModel):
    campaign_id: str


class PredictionRequest(BaseModel):
    campaign_id: str
    total_reach: int
    average_engagement_rate: float
    historical_conversion_rate: float


# -------------------------------------------------------------------
# IN-MEMORY "DB" FOR DEMO
# -------------------------------------------------------------------

deliverables_store: Dict[str, str] = {
    "DEL-001": "Pending",
    "DEL-002": "In Progress",
    "DEL-003": "Pending",
    "DEL-004": "Delayed",
    "DEL-005": "Pending",
    "DEL-006": "Completed",
}

REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(exist_ok=True)

# in-memory uploaded datasets
influencer_data_store: List[Dict[str, Any]] = []
deliverables_data_store: List[Dict[str, Any]] = []


# -------------------------------------------------------------------
# 1) EXPORT CAMPAIGN + INFLUENCER PLAN TO PDF (WITH DOWNLOAD LINK)
# -------------------------------------------------------------------

@app.post(
    "/export-pdf",
    summary="Export Campaign Pdf",
    operation_id="export_campaign_pdf",
)
def export_campaign_pdf(req: CampaignExportRequest, request: Request):
    # --- Normalize key_messages ---
    key_messages: List[str] = []
    if isinstance(req.key_messages, list):
        key_messages = [str(x) for x in req.key_messages]
    elif isinstance(req.key_messages, str):
        # Sometimes the model sends a string that looks like a JSON list
        try:
            parsed = json.loads(req.key_messages)
            if isinstance(parsed, list):
                key_messages = [str(x) for x in parsed]
            else:
                key_messages = [req.key_messages]
        except Exception:
            key_messages = [req.key_messages]

    # --- Normalize strategy_notes ---
    strategy_notes: List[str] = []
    if isinstance(req.strategy_notes, list):
        strategy_notes = [str(x) for x in req.strategy_notes]
    elif isinstance(req.strategy_notes, str):
        # Try to decode JSON list, else treat as single note
        try:
            parsed = json.loads(req.strategy_notes)
            if isinstance(parsed, list):
                strategy_notes = [str(x) for x in parsed]
            else:
                strategy_notes = [req.strategy_notes]
        except Exception:
            strategy_notes = [req.strategy_notes]

    # --- Normalize influencers (string or dict) ---
    normalized_influencers: List[Influencer] = []
    for idx, raw in enumerate(req.influencers or []):
        if isinstance(raw, dict):
            normalized_influencers.append(Influencer(**raw))
        elif isinstance(raw, str):
            normalized_influencers.append(
                Influencer(
                    id=idx + 1,
                    name=raw,
                    platform="Unknown",
                    niche="Unknown",
                    reach=0,
                    estimated_cost=0,
                    role_in_campaign="creator",
                )
            )
        else:
            continue

    # --- Build PDF in memory ---
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 50

    # Header
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(50, y, f"{req.campaign_name} - Campaign Report")
    y -= 30

    # Campaign meta
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, y, f"Campaign ID: {req.campaign_id}")
    y -= 15
    if req.objective:
        pdf.drawString(50, y, f"Objective: {req.objective}")
        y -= 15
    if req.budget_total is not None:
        pdf.drawString(50, y, f"Budget: {req.budget_total} {req.currency}")
        y -= 15
    if req.platforms:
        pdf.drawString(50, y, f"Platforms: {', '.join(req.platforms)}")
        y -= 15
    if req.target_audience:
        pdf.drawString(50, y, f"Target audience: {req.target_audience}")
        y -= 15
    if req.start_date or req.end_date:
        date_str = f"{req.start_date or ''} to {req.end_date or ''}".strip()
        pdf.drawString(50, y, f"Dates: {date_str}")
        y -= 15

    y -= 10

    # Key messages
    if key_messages:
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(50, y, "Key Messages:")
        y -= 15
        pdf.setFont("Helvetica", 10)
        for msg in key_messages:
            if y < 50:
                pdf.showPage()
                y = height - 50
                pdf.setFont("Helvetica", 10)
            pdf.drawString(60, y, f"- {msg}")
            y -= 12
        y -= 10

    # Strategy notes
    if strategy_notes:
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(50, y, "Strategy Notes:")
        y -= 15
        pdf.setFont("Helvetica", 10)
        for note in strategy_notes:
            if y < 50:
                pdf.showPage()
                y = height - 50
                pdf.setFont("Helvetica", 10)
            pdf.drawString(60, y, f"- {note}")
            y -= 12
        y -= 20

    # Influencer table
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "Influencer Plan:")
    y -= 15
    pdf.setFont("Helvetica", 9)
    pdf.drawString(50, y, "Name")
    pdf.drawString(150, y, "Platform")
    pdf.drawString(220, y, "Niche")
    pdf.drawString(330, y, "Reach")
    pdf.drawString(390, y, "Cost")
    pdf.drawString(450, y, "Role")
    y -= 12

    pdf.setFont("Helvetica", 9)
    for inf in normalized_influencers:
        if y < 50:
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 9)
            pdf.drawString(50, y, "Name")
            pdf.drawString(150, y, "Platform")
            pdf.drawString(220, y, "Niche")
            pdf.drawString(330, y, "Reach")
            pdf.drawString(390, y, "Cost")
            pdf.drawString(450, y, "Role")
            y -= 12

        pdf.drawString(50, y, (inf.name or "")[:20])
        pdf.drawString(150, y, (inf.platform or "")[:15])
        pdf.drawString(220, y, (inf.niche or "")[:20])
        pdf.drawString(330, y, str(inf.reach or 0))
        pdf.drawString(390, y, f"{inf.estimated_cost or 0} {req.currency}")
        pdf.drawString(450, y, (inf.role_in_campaign or "")[:15])
        y -= 12

    pdf.showPage()
    pdf.save()
    buffer.seek(0)

    # --- Save PDF to disk in /reports ---
    filename = f"{req.campaign_id}_campaign_report.pdf"
    file_path = REPORTS_DIR / filename
    with open(file_path, "wb") as f:
        f.write(buffer.getvalue())

    # Build a download URL using FastAPI's url_for
    download_url = str(request.url_for("download_report", filename=filename))

    return {
        "campaign_id": req.campaign_id,
        "filename": filename,
        "download_url": download_url,
    }


# -------------------------------------------------------------------
# 1b) DOWNLOAD ENDPOINT FOR SAVED REPORTS
# -------------------------------------------------------------------

@app.get("/reports/{filename}", name="download_report")
def download_report(filename: str):
    file_path = REPORTS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Report not found")
    return FileResponse(
        path=str(file_path),
        media_type="application/pdf",
        filename=filename,
    )


# -------------------------------------------------------------------
# 2) SEND REMINDER EMAILS (SIMULATED)
# -------------------------------------------------------------------

@app.post(
    "/send-reminders",
    summary="Send Reminder Emails",
    operation_id="send_reminder_emails",
)
def send_reminder_emails(req: ReminderRequest):
    results = []
    for r in req.reminders:
        # In a real system, integrate with email provider here.
        print(f"[EMAIL] To: {r.influencer_email} | Subject: Reminder for {req.campaign_id}")
        print(f"[EMAIL BODY]\n{r.message}\n")
        results.append(
            {
                "influencer_name": r.influencer_name,
                "influencer_email": r.influencer_email,
                "status": "sent",
            }
        )

    return {
        "campaign_id": req.campaign_id,
        "emails_sent": len(results),
        "results": results,
    }


# -------------------------------------------------------------------
# 3) UPDATE DELIVERABLE STATUS
# -------------------------------------------------------------------

@app.post(
    "/update-deliverable",
    summary="Update Deliverable Status",
    operation_id="update_deliverable_status",
)
def update_deliverable_status(req: DeliverableUpdateRequest):
    old_status = deliverables_store.get(req.deliverable_id, "Unknown")
    deliverables_store[req.deliverable_id] = req.new_status

    return {
        "deliverable_id": req.deliverable_id,
        "old_status": old_status,
        "new_status": req.new_status,
        "updated": True,
    }


# -------------------------------------------------------------------
# 4) CAMPAIGN DASHBOARD SUMMARY
# -------------------------------------------------------------------

@app.post(
    "/dashboard",
    summary="Get Campaign Dashboard",
    operation_id="get_campaign_dashboard",
)
def get_campaign_dashboard(req: DashboardRequest):
    # Hard-coded demo metrics – replace with DB logic later if you want
    return {
        "campaign_id": req.campaign_id,
        "budget_total": 60000,
        "budget_used": 38500,
        "budget_used_percent": 64.17,
        "total_influencers": 5,
        "platform_breakdown": {"Instagram": 4, "YouTube": 1},
        "deliverables_total": 12,
        "deliverables_completed": 3,
        "deliverables_overdue": 3,
    }


# -------------------------------------------------------------------
# 5) CAMPAIGN PERFORMANCE PREDICTION (HARDCODED RATES)
# -------------------------------------------------------------------

@app.post(
    "/predict-performance",
    summary="Predict Campaign Performance",
    operation_id="predict_campaign_performance",
)
def predict_campaign_performance(req: PredictionRequest):
    # Ignore incoming rates; use fixed baselines as per behavior prompt
    total_reach = req.total_reach
    engagement_rate = 3.5   # %
    conversion_rate = 0.25  # %

    engagements = total_reach * (engagement_rate / 100.0)
    conversions = engagements * (conversion_rate / 100.0)

    return {
        "campaign_id": req.campaign_id,
        "estimated_reach": total_reach,
        "estimated_engagements": round(engagements),
        "estimated_conversions": round(conversions),
        "assumptions": [
            f"Engagement rate assumed at {engagement_rate}%",
            f"Conversion rate assumed at {conversion_rate}%",
        ],
    }


# -------------------------------------------------------------------
# 6) UPLOAD INFLUENCER CSV
# -------------------------------------------------------------------

@app.post(
    "/upload-influencers-csv",
    summary="Upload Influencer CSV",
    operation_id="upload_influencers_csv",
)
async def upload_influencers_csv(file: UploadFile = File(...)):
    """
    Accepts a CSV file of influencers and stores it in memory.
    Example headers:
    id,name,platform,category,niche,reach,base_cost
    """
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")

    content = await file.read()
    text = content.decode("utf-8", errors="ignore").splitlines()
    reader = csv.DictReader(text)

    global influencer_data_store
    influencer_data_store = []

    for row in reader:
        influencer_data_store.append(row)

    return {
        "status": "ok",
        "rows_loaded": len(influencer_data_store),
        "example_row": influencer_data_store[0] if influencer_data_store else None,
    }


@app.get(
    "/influencers",
    summary="List uploaded influencers",
    operation_id="list_influencers",
)
def list_influencers():
    """
    Returns the in-memory influencer dataset that was last uploaded.
    """
    return {
        "count": len(influencer_data_store),
        "data": influencer_data_store,
    }


# -------------------------------------------------------------------
# 7) UPLOAD DELIVERABLES CSV
# -------------------------------------------------------------------

@app.post(
    "/upload-deliverables-csv",
    summary="Upload Deliverables CSV",
    operation_id="upload_deliverables_csv",
)
async def upload_deliverables_csv(file: UploadFile = File(...)):
    """
    Accepts a CSV file of deliverables and stores it in memory.
    Example headers:
    deliverable_id,campaign_id,influencer_name,platform,content_type,due_date,status
    """
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")

    content = await file.read()
    text = content.decode("utf-8", errors="ignore").splitlines()
    reader = csv.DictReader(text)

    global deliverables_data_store
    deliverables_data_store = []

    for row in reader:
        deliverables_data_store.append(row)

    return {
        "status": "ok",
        "rows_loaded": len(deliverables_data_store),
        "example_row": deliverables_data_store[0] if deliverables_data_store else None,
    }


@app.get(
    "/deliverables",
    summary="List uploaded deliverables",
    operation_id="list_deliverables",
)
def list_deliverables():
    """
    Returns the in-memory deliverables dataset that was last uploaded.
    """
    return {
        "count": len(deliverables_data_store),
        "data": deliverables_data_store,
    }

@app.get("/", response_class=HTMLResponse)
def index():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1.0" />
        <title>Influencer Campaign Copilot</title>
        <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600&display=swap" rel="stylesheet">

        <style>
            body {
                font-family: "Poppins", sans-serif;
                background: #f7f9fc;
                margin: 0;
                padding: 0;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                text-align: center;
            }

            .container {
                max-width: 700px;
                background: white;
                padding: 40px;
                border-radius: 16px;
                box-shadow: 0 8px 25px rgba(0,0,0,0.08);
            }

            h1 {
                font-size: 2.3rem;
                color: #1e293b;
                margin-bottom: 10px;
            }

            p {
                font-size: 1rem;
                color: #475569;
                line-height: 1.6;
            }

            .how-to {
                margin-top: 25px;
                text-align: left;
            }

            .how-to h2 {
                font-size: 1.3rem;
                color: #0f172a;
                margin-bottom: 10px;
            }

            .how-to ul {
                padding-left: 20px;
                color: #475569;
                line-height: 1.6;
            }

            footer {
                margin-top: 30px;
                font-size: 0.9rem;
                color: #94a3b8;
            }
        </style>
    </head>

    <body>
        <div class="container">
            <h1>Influencer Campaign Copilot 🤝</h1>
            <p>
                Meet your AI assistant for discovering influencers, planning campaigns,
                generating deliverables, and exporting insights — all in one place.
                Just start chatting and let the Copilot do the work!
            </p>

            <div class="how-to">
                <h2>How to Use</h2>
                <ul>
                    <li>Click the chat button at the bottom right</li>
                    <li>Tell the Copilot about your campaign goals</li>
                    <li>Upload CSVs (influencers or deliverables) if needed</li>
                    <li>Ask the Copilot to analyze, suggest, or generate PDFs</li>
                    <li>Download results and use them in your campaign</li>
                </ul>
            </div>

            <footer>Powered by IBM watsonx Orchestrate 🚀</footer>
        </div>

        <div id="root"></div>

        <!-- IBM watsonx Orchestrate embedded chat -->
        <script>
          window.wxOConfiguration = {
            orchestrationID: "a78bdd5dc9cf461498ab53b6a91ec062_dca1c23f-8a29-498a-9442-5037caa50661",
            hostURL: "https://us-south.watson-orchestrate.cloud.ibm.com",
            rootElementID: "root",
            deploymentPlatform: "ibmcloud",
            crn: "crn:v1:bluemix:public:watsonx-orchestrate:us-south:a/a78bdd5dc9cf461498ab53b6a91ec062:dca1c23f-8a29-498a-9442-5037caa50661::",
            chatOptions: {
                agentId: "e24521e2-1990-4b86-80bf-6451a0c3568f", 
                agentEnvironmentId: "6010ab33-a551-416e-b254-f969af4d6075"
            }
          };
          setTimeout(function () {
            const script = document.createElement('script');
            script.src = `${window.wxOConfiguration.hostURL}/wxochat/wxoLoader.js?embed=true`;
            script.addEventListener('load', function () {
                wxoLoader.init();
            });
            document.head.appendChild(script);
          }, 0);
        </script>
    </body>
    </html>
    """
