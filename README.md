# Antigravity Workflow Hub 🌌

Antigravity Workflow Hub is a lightweight, fully functional AI-powered web application that turns unstructured incoming work (such as emails, meeting notes, customer requests, or bug reports) into structured, reviewable, and partially automated workflows.

It parses raw texts, extracts key parameters, plans execution paths (routing items automatically or holding them for human review), and runs real-world tools—complete with persistent SQLite state and a visual Activity Trace terminal log.

---

## 🏛️ System Architecture

```mermaid
graph TD
    A[Unstructured Intake: Web UI] -->|POST /api/intake| B[FastAPI Backend]
    B -->|Parse Request| C[LLM Engine: Gemini / OpenAI]
    C -->|Return Structured JSON| B
    B -->|Save State| D[(SQLite Database: workflows.db)]
    B -->|Generate Plan| E[Action Items Queue]
    E -->|Requires Review| F[Web UI: Human Approval Panel]
    F -->|Approve / Reject / Edit| B
    E -->|Execute Automatically| G[Real Tools Engine]
    G -->|Tool 1: Draft Email| H[Save Communication Draft]
    G -->|Tool 2: Website Inspector| I[Fetch & Validate HTML]
    G -->|Tool 3: Persistent Task Creator| J[Store task details]
    G -->|Tool 4: Markdown Generator| K[Create download-ready Brief]
    G -->|Append Logs| L[(SQLite Log Table)]
    L -->|Real-Time Feed| M[Web UI: Activity Trace Console]
```

### Agent Workflow Stages

1. **Intake**: User submits raw, unstructured text via the web interface or API payload.
2. **Interpretation**: The LLM parses the input against a strict Pydantic schema to extract title, summary, priority, deadlines, and missing information.
3. **Planning**: Action items are generated and routed as `automatic` (runs instantly), `review` (holds for human approval), `cannot_execute` (flagged unsupported), or `clarification` (flagged due to missing details).
4. **Tools**: Runs real tools: drafting communication templates, performing HTTP website parsing (SSL/headings check), logging DB tasks, and compiling project briefs.
5. **Approval (Human-in-the-Loop)**: Held actions present a review panel in the UI allowing the operator to **Approve & Run**, **Reject**, or **Edit Arguments** before execution.
6. **Persistence**: Every intake stage, action status, tool output, and system trace is committed to SQLite.
7. **Completion**: Once all actions are resolved, the system generates a final project brief and updates the request status to completed.

---

## ⚙️ Setup & Execution Guide

### Prerequisite
- **Python 3.11+** installed and available on `PATH`.

### Terminal Commands

#### 1. Clone & Navigate
Navigate to the directory where you extracted the project:
```powershell
cd c:\Users\harih\Downloads\workagent
```

#### 2. Install Dependencies
Install all required libraries using pip:
```powershell
pip install -r requirements.txt
```

#### 3. Configure API Credentials
Copy the environment template:
```powershell
copy .env.example .env
```
Open `.env` in your text editor and paste your API key:
```ini
GEMINI_API_KEY=AIzaSy...
```
*(Alternatively, you can launch the app and paste the API key directly on the **API Settings** tab in the web UI. The backend will save it to `.env` for you).*

#### 4. Run the Web Application
Start the FastAPI server:
```powershell
python app.py
```
After running, open your web browser and navigate to:
**[http://127.0.0.1:8000](http://127.0.0.1:8000)**

#### 5. Run Offline Scenario Tests
You can run verification scenario tests from the command line:
```powershell
python test_scenarios.py
```
This runs Scenarios 1, 2, and 3, executes the website checks, and saves the resulting JSON outputs to `test_outputs/` and Markdown briefs to `briefs/`.

---

## 🔧 Environment Variables

Define these in the local `.env` file:
```ini
GEMINI_API_KEY=your_gemini_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
```

---

## 🧠 Design Decisions

1. **FastAPI & Native SQLite**: Keeps the application lightweight and single-process. State is preserved natively across reboots with zero external dependencies (no docker required).
2. **Dual-Model LLM Support**: Designed to check `GEMINI_API_KEY` first (calling `gemini-1.5-flash`), with automated fallback to `OPENAI_API_KEY` (`gpt-4o-mini`). This prevents single-point failure if rate limits are hit.
3. **Structured JSON Output Constraints**: Implements Pydantic schema validation directly in Gemini's `response_schema` parameter and OpenAI's `chat.completions.parse` method. This guarantees the LLM outputs valid JSON schemas with no conversational prose.
4. **Real HTTP Crawler**: The `run_website_check` uses `requests` and `BeautifulSoup4` to fetch and parse actual live pages (like `hedamo.com`), inspecting page titles, headings, and SSL configurations rather than simulating mock results.
5. **Interactive UI Presets**: Provides quick-load test panels for the three required evaluation scenarios directly in the intake dashboard, minimizing manual copy-pasting for examiners.

---

## ⚠️ Limitations & Future Roadmap

### Current Limitations
- Single-user local setup: SQLite does not support highly concurrent multi-user write scaling.
- Text-only input: Cannot ingest raw PDFs or email file format types directly (requires copy-pasting text).
- Simple tools sandbox: Tool execution is run in-process, which limits long-running heavy processes.

### Top 5 Next Items
1. **Tool Sandbox Isolation**: Run website crawlers and draft compilations in isolated container environments (like Docker) to avoid backend resource pollution or security issues.
2. **Email Server Integrations**: Bind actual IMAP/SMTP hooks to parse incoming emails automatically and draft replies as ready-to-send draft folders (G-Suite/Office 365).
3. **Advanced RAG Engine**: Index previous briefs and workflow data to let the planning agent query historical records before routing decisions.
4. **Multi-turn Clarification Chat**: Allow the agent to text chat directly with the user within the ambiguous request block to resolve missing data step-by-step.
5. **Scheduled CRON Triggers**: Run recurring automated site checkups or scheduled email summaries based on crontab specs.

---

## 🤖 How I Used AI

- **Tools Used**: Antigravity IDE (Gemini 3.5 Flash).
- **What I Used Them For**: Code generation for SQLite database schemas, crafting dark-mode glassmorphic CSS styling, setting up FastAPI routers, and assembling the front-end JS timeline trackers.
- **AI Mistakes & Resolutions**:
  1. *Mistake 1 (Protobuf Schema Conflicts)*: The AI initially declared nested `Dict` fields and optional parameters in the Pydantic parser model (`InterpretationModel`). 
     - *Identification*: The SDK crashed on initialization with `ValueError: Protocol message Schema has no "default" field` and `ValueError: Protocol message Schema has no "additionalProperties" field` when generating schemas.
     - *Resolution*: Flattened the schema into required basic string parameters, mapping empty/optional arguments to `"none"`, and reconstituted them into dictionaries in the backend prior to DB operations.
  2. *Mistake 2 (Legacy Model Reference & SDK conversion failures)*: The AI hardcoded the legacy `"gemini-1.5-flash"` model identifier and relied on passing the Pydantic class to `response_schema`.
     - *Identification*: The server logs showed a `NotFound: 404 models/gemini-1.5-flash is not found` error because the model has been retired in this environment. Additionally, passing the schema object caused formatting errors in the output where the model placed JSON blocks inside single fields.
     - *Resolution*: Ran a diagnostic script to query `list_models()`, which showed `gemini-3.5-flash` was available. Updated the model to `"gemini-3.5-flash"` and refactored the pipeline to use Gemini's raw JSON mode (`response_mime_type="application/json"`) with the structure described explicitly in the system instruction. This bypassed SDK schema translation bugs completely and guaranteed stable parsing.

