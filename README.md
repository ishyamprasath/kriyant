<div align="center">

# Kriyant

**Kriyant helps factory teams turn spoken maintenance knowledge into reviewed monitoring rules and share it across languages and shifts.**

Built by **Team Gravity Surfers** for the **Sarvam AI Year-End Hackathon 2026**

<p>
  <a href="https://kriyant-studio.vercel.app/"><img alt="Live demo" src="https://img.shields.io/badge/Live%20demo-Kriyant%20Studio-006E65?style=for-the-badge"></a>
  <a href="https://kriyant-api.onrender.com/api/health"><img alt="API health" src="https://img.shields.io/badge/API-health-102E39?style=for-the-badge"></a>
  <img alt="23 languages" src="https://img.shields.io/badge/Languages-22%20Indian%20%2B%20English-006E65?style=for-the-badge">
  <img alt="Sarvam AI" src="https://img.shields.io/badge/Built%20with-Sarvam%20AI-FF6B35?style=for-the-badge">
  <img alt="Stack" src="https://img.shields.io/badge/Stack-Next.js%20%C2%B7%20FastAPI%20%C2%B7%20PostgreSQL-102E39?style=for-the-badge">
</p>

**[▶ Try the live demo (no account needed)](https://kriyant-studio.vercel.app/)** · **[Watch the demo videos](#demo-videos)** · **[Run locally](#quick-start)** · **[API health](https://kriyant-api.onrender.com/api/health)**

</div>

![Kriyant 3D factory showing six connected machines, live readings and the voice assistant](docs/assets/readme/factory-3d.jpg)

<p align="center"><em>The 3D factory in the public demo sandbox: connected machines, the selected machine's readings and the Sarvam voice assistant.</em></p>

## Contents

- [The problem](#the-problem)
- [Demo videos](#demo-videos)
- [How it works](#how-it-works)
- [Feature gallery](#feature-gallery)
- [Sarvam AI and languages](#sarvam-ai-and-languages)
- [How to try Kriyant](#how-to-try-kriyant)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Safety and access control](#safety-and-access-control)
- [Quick start](#quick-start)
- [Deployment](#deployment)
- [Repository structure](#repository-structure)
- [Limitations](#limitations)
- [Documentation](#documentation)
- [Team](#team)

## The problem

Factory operators, technicians and supervisors often share what they know about machines by talking to each other. This knowledge can get lost when workers speak different languages, when a shift changes, or when an experienced technician leaves. Kriyant saves this knowledge and keeps open incidents and their owners visible to the next shift.

| Who | What Kriyant gives them |
| --- | --- |
| **Operators** | Speak or type a maintenance instruction, receive alerts in their preferred language and acknowledge incidents. |
| **Technicians** | Record repair lessons and inspection findings so the next person can find them. |
| **Supervisors** | Review tested rules before activation, review shared lessons and follow unresolved work across shifts. |

## Demo videos

Click either image to watch on Google Drive. Both videos show earlier recordings of the project.

<table>
  <tr>
    <td width="50%" align="center"><a href="https://drive.google.com/file/d/1ZKAsCnDrSobHPXz4Ie2hx8zdKzzmYZez/view?usp=drivesdk"><img src="docs/assets/readme/video-demo.jpg" alt="Watch the Kriyant product demo recorded on December 25, 2026"></a></td>
    <td width="50%" align="center"><a href="https://drive.google.com/file/d/1453mNeKtRy93-aWtFoO3_FzwYZ_VOY-t/view?usp=drivesdk"><img src="docs/assets/readme/video-walkthrough.jpg" alt="Watch the Kriyant 3D twin walkthrough recorded on December 27, 2026"></a></td>
  </tr>
  <tr>
    <td align="center"><strong><a href="https://drive.google.com/file/d/1ZKAsCnDrSobHPXz4Ie2hx8zdKzzmYZez/view?usp=drivesdk">▶ Kriyant demo — 25 December 2026</a></strong><br>From a voice instruction and supervisor approval to an incident, shared repair knowledge and a spoken Tamil handover.</td>
    <td align="center"><strong><a href="https://drive.google.com/file/d/1453mNeKtRy93-aWtFoO3_FzwYZ_VOY-t/view?usp=drivesdk">▶ 3D twin walkthrough — 27 December 2026</a></strong><br>A later demonstration of adding equipment, creating machine twins and viewing their readings.</td>
  </tr>
</table>

## How it works

```mermaid
flowchart LR
    A["1. Worker speaks or types<br>a maintenance instruction"] --> B["2. Kriyant drafts<br>a monitoring rule"]
    B --> C["3. Rule is tested<br>on sample readings"]
    C --> D["4. A different supervisor<br>approves the rule"]
    D --> E["5. Approved rule<br>becomes active"]
    E --> F["6. Sustained problem<br>opens an incident"]
    F --> G["7. Next shift receives<br>a cited handover"]
    K["Reviewed maintenance lessons<br>and manuals"] --> G
```

**Example:** "Watch Machine 12 vibration above 7.5 mm/s for 5 continuous minutes. Notify maintenance and open an ERP ticket."

1. **Capture.** A worker speaks or types the instruction. For speech, Sarvam Saaras v3 creates a transcript that the worker can correct.
2. **Draft.** Sarvam 105B turns the instruction into a structured rule: machine, measurement, threshold, duration and allowed actions. If required information is missing, Kriyant asks for clarification.
3. **Test.** Kriyant replays the draft against sample readings, including a brief spike, a gap in data and a sustained problem.
4. **Approve.** A different supervisor approves the exact tested version. Only then does the rule become active. Nobody can approve their own rule.
5. **Monitor.** A background worker evaluates incoming readings even after the browser closes. A short spike does not create a ticket; a sustained problem opens one incident and one demo maintenance ticket.
6. **Hand over.** At shift change, Gemma 4 on Token Factory writes a handover from open incidents and reviewed maintenance lessons. Bulbul v3 reads it aloud.
7. **Explore impact.** In the 3D factory, a user can simulate a machine stopping and see which connected machines are affected.

## Feature gallery

<table>
  <tr>
    <td width="50%"><a href="docs/assets/readme/rule-studio.jpg"><img src="docs/assets/readme/rule-studio.jpg" alt="Agent Studio showing an active vibration rule tested against three scenarios"></a></td>
    <td width="50%"><a href="docs/assets/readme/machine-health.jpg"><img src="docs/assets/readme/machine-health.jpg" alt="Live Machine Twin showing a fleet of six machines and health details for Hydraulic Press 12"></a></td>
  </tr>
  <tr>
    <td><strong>Voice rules in Agent Studio</strong><br>Record or upload an instruction, draft and test the rule, and activate it after supervisor approval. The rule shown here passed the brief-spike, data-gap and sustained-problem tests. <em>(Demo video, 25 Dec)</em></td>
    <td><strong>Machine Twin — machine health</strong><br>See the fleet, inspect a machine's readings and health indicators, and ask Sarvam about it. Machine 12 is marked critical in this simulated example. <em>(Live demo)</em></td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/assets/readme/experience-twin.jpg"><img src="docs/assets/readme/experience-twin.jpg" alt="Experience Twin showing reviewed repair lessons and translation controls"></a></td>
    <td width="50%"><a href="docs/assets/readme/shift-handover.jpg"><img src="docs/assets/readme/shift-handover.jpg" alt="Process Twin showing an open maintenance incident and a Tamil shift handover with audio"></a></td>
  </tr>
  <tr>
    <td><strong>Experience Twin — shared maintenance knowledge</strong><br>Capture lessons with consent, have a supervisor review them, search previous repairs and translate approved lessons. <em>(Demo video, 25 Dec)</em></td>
    <td><strong>Process Twin — incidents and shift handover</strong><br>An open incident keeps its owner and supporting evidence. The next shift receives a Tamil handover that can be played as audio. <em>(Demo video, 25 Dec)</em></td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/assets/readme/machine-overview.jpg"><img src="docs/assets/readme/machine-overview.jpg" alt="Dark-themed home screen with an interactive 3D press and incident summary"></a></td>
    <td width="50%"><a href="docs/assets/readme/process-twin.jpg"><img src="docs/assets/readme/process-twin.jpg" alt="Live Process Twin showing shift schedules and production orders"></a></td>
  </tr>
  <tr>
    <td><strong>Interactive machine overview</strong><br>Explore an interactive 3D machine alongside its vibration reading, open incidents and recent activity. The interface supports light and dark themes. <em>(Demo video, 25 Dec)</em></td>
    <td><strong>Shifts and production orders</strong><br>The Process Twin brings shift schedules, supervisors and production orders together for the factory team. <em>(Live demo)</em></td>
  </tr>
</table>

### More features

| Feature | What it does |
| --- | --- |
| **Three connected twins** | The **Machine Twin** answers what is happening to an asset. The **Experience Twin** answers what the team already knows. The **Process Twin** answers who owns the next step. Workspaces support manufacturing and IT setups. |
| **3D factory walkthrough** | View the factory floor, walk through it, select a machine and ask questions by voice or text. **Advanced · Graph** opens the knowledge graph. A separate 100-machine simulation shows a larger packaged beverage plant. |
| **Failure simulation** | **Simulate failure** marks the stopped station red. Amber stations are expected to wait after their buffers drain and their recorded feeds are blocked. Violet stations remain uncertain. **Reset simulation** restores the flow. |
| **Manual and SOP import** | Upload a maintenance PDF in Experience Twin. Sarvam Document AI extracts text with page references, and a reviewer checks it before it becomes shared knowledge. |
| **Workflow planning and automation** | Review proposed connections between machines before saving them, and use Agent Studio to draft and test monitoring workflows. |
| **Forecasts and diagnostics** | Review readings, trends and forecasts as advisory information. These are not confirmed failure predictions. |
| **Read-only developer access** | A local MCP server exposes machine signals, reviewed repair evidence and open work. It cannot approve rules or operate equipment. |

## Sarvam AI and languages

| Product | Role in Kriyant | Code |
| --- | --- | --- |
| **Saaras v3** | Converts recorded or uploaded speech into text. | [`backend/app/sarvam_client.py`](backend/app/sarvam_client.py) |
| **Sarvam 105B** | Drafts structured monitoring rules from instructions and interprets questions in the 3D factory. | [`backend/app/sarvam_client.py`](backend/app/sarvam_client.py), [`backend/app/assistant_plan.py`](backend/app/assistant_plan.py) |
| **Sarvam Document AI** | Extracts page-attributed text from maintenance manuals and procedures for review. | [`backend/app/document_ai.py`](backend/app/document_ai.py) |
| **Sarvam Translate** | Translates approved lessons and alerts. | [`backend/app/routes/experience.py`](backend/app/routes/experience.py) |
| **Bulbul v3** | Reads rules, alerts, assistant answers and handovers aloud. | [`backend/app/routes/agent.py`](backend/app/routes/agent.py) |
| **Gemma 4 on Token Factory** | Writes shift handovers based on open incidents and reviewed lessons. | [`backend/app/briefing.py`](backend/app/briefing.py) |

All Sarvam calls are made on the server, so the browser never receives the API key. For local development without a key, `DEMO_MOCK_AI=true` enables deterministic demo behavior for speech and rule drafting.

Kriyant supports **22 Indian languages and English (23 total)**. In the core voice flow, English and ten Indian languages use native Bulbul voices. Assamese and Manipuri use a Bengali voice, and the remaining languages use a Hindi voice; the written text stays in the selected language.

<details>
<summary><strong>See all 23 languages</strong></summary>

| Language | Code | Bulbul voice |
| --- | --- | --- |
| English (India) | `en-IN` | Native |
| Hindi · हिन्दी | `hi-IN` | Native |
| Tamil · தமிழ் | `ta-IN` | Native |
| Telugu · తెలుగు | `te-IN` | Native |
| Kannada · ಕನ್ನಡ | `kn-IN` | Native |
| Malayalam · മലയാളം | `ml-IN` | Native |
| Marathi · मराठी | `mr-IN` | Native |
| Gujarati · ગુજરાતી | `gu-IN` | Native |
| Bengali · বাংলা | `bn-IN` | Native |
| Punjabi · ਪੰਜਾਬੀ | `pa-IN` | Native |
| Odia · ଓଡ଼ିଆ | `od-IN` | Native |
| Assamese · অসমীয়া | `as-IN` | Bengali fallback |
| Manipuri · মৈতৈলোন্ | `mni-IN` | Bengali fallback |
| Urdu · اردو | `ur-IN` | Hindi fallback |
| Nepali · नेपाली | `ne-IN` | Hindi fallback |
| Konkani · कोंकणी | `kok-IN` | Hindi fallback |
| Kashmiri · کٲشُر | `ks-IN` | Hindi fallback |
| Sindhi · سنڌي | `sd-IN` | Hindi fallback |
| Sanskrit · संस्कृतम् | `sa-IN` | Hindi fallback |
| Santali · ᱥᱟᱱᱛᱟᱲᱤ | `sat-IN` | Hindi fallback |
| Bodo · बड़ो | `brx-IN` | Hindi fallback |
| Maithili · मैथिली | `mai-IN` | Hindi fallback |
| Dogri · डोगरी | `doi-IN` | Hindi fallback |

The catalog is also available from `GET /api/languages`.

</details>

## How to try Kriyant

### Public demo — no account needed

For a temporary simulation, enter a display name on the sign-in screen and choose **Start with sample data**. Choose a destination and a sample line, or add one machine by name. The isolated sandbox expires after one hour. Leave the name blank to open the original demo below.

Signed-in workspace owners can choose **Starting data** when creating an organization or **Add assets** in Machine Twin later. Food processing includes five stations, assembly includes four and IT includes three. Simulated readings include 30 seconds of history. Persistent workspaces keep the assets when simulation pauses after one hour. Use **Start simulation** in Live signals to resume. Samples never connect to plant equipment.

For public signup on Render Free, enable Gmail API and grant offline access with only the gmail.send scope. Set backend secrets `KRIYANT_GMAIL_CLIENT_ID`, `KRIYANT_GMAIL_CLIENT_SECRET`, `KRIYANT_GMAIL_REFRESH_TOKEN` and `KRIYANT_GMAIL_FROM` (the authorized address). Leave `KRIYANT_SELF_SIGNUP` unset or set it to `1`. Verify delivery and login after deployment. Testing-mode Google grants can expire after seven days.

Try demo creates a browser identity with a 30-day HTTP-only cookie. Invite up to two other browsers from My account. The shared simulation expires one hour after creation. The primary database tracks seats and assistant plan requests by pseudonymous visitor and UTC day across sign-outs. Each visitor gets three requests daily. A fresh browser can start a new organisation. Run a single backend process for the in-memory simulator and use persistent database storage for counters.

For SMTP on a host that allows it, omit all Gmail variables and configure `KRIYANT_SMTP_HOST`, `KRIYANT_SMTP_FROM`, `KRIYANT_SMTP_USER` and `KRIYANT_SMTP_PASSWORD`. Set `KRIYANT_SMTP_PORT` to 465 for implicit TLS (default) or 587 for STARTTLS. Set `KRIYANT_SELF_SIGNUP=0` to disable signup explicitly. Verification codes expire after 15 minutes. Keep credentials in the deployment environment.

1. Open **[Kriyant Studio](https://kriyant-studio.vercel.app/)** and select **Explore demo sandbox**.
2. In **Machine Twin**, select a machine to see its readings.
3. Open **3D factory**, pick a machine and use **Simulate failure** to see which connected machines are affected. Choose **Reset simulation** to restore the flow.
4. Ask the assistant a question such as **"What feeds this machine?"**
5. Open **Process Twin** to see shifts and production orders, and **Experience Twin** to browse reviewed maintenance knowledge.

If the page takes a moment to load data, wait and try again: the free Render backend may be waking up. You can check [API health](https://kriyant-api.onrender.com/api/health). The public demo disables some features, including translation. The full voice-rule, supervisor approval and handover flow requires signed-in accounts.

### Signed-in walkthrough

This full flow can be run locally with the [quick start](#quick-start), which creates an operator and two supervisor accounts.

1. Sign in as an operator and open **Agent Studio**. Choose a language, then record, upload or type a maintenance instruction.
2. Check the transcript and choose **Draft and test rule**. Review the extracted threshold, duration and test results.
3. Sign in as a different supervisor and approve the rule.
4. In **Machine Twin**, run a short spike and then a sustained problem. Only the sustained problem should open an incident.
5. Acknowledge the incident, then generate a handover in the next shift's preferred language and listen to it.

## Architecture

The diagram below shows the local Docker Compose setup in [`docker-compose.yml`](docker-compose.yml). The hosted demo uses the same frontend on Vercel and a single FastAPI service plus PostgreSQL on Render, with the queue worker running inside the API.

```mermaid
flowchart TB
    User["Operator / Technician / Supervisor"] --> FE["frontend/<br>Next.js + React + TypeScript<br>Three.js 3D views"]
    FE -->|"HTTP API"| API["backend/app/main.py<br>FastAPI core API"]

    SIM["machine_simulator/<br>Simulated machine readings<br>HTTP + Modbus TCP"] -->|"Modbus TCP"| EDGE["edge_gateway/<br>Buffered data collection"]
    EDGE --> API

    API <--> AGENT["agent_service/<br>Agent and workflow service"]
    API --> SARVAM["Sarvam AI<br>Saaras, Sarvam 105B, Document AI,<br>Translate, Bulbul"]
    AGENT --> SARVAM
    API --> GEMMA["Gemma 4 on Token Factory<br>Shift handovers"]

    API <--> DB[("PostgreSQL<br>Readings, rules, lessons,<br>incidents, handovers, jobs")]
    WORKER["backend/app/worker.py<br>Evaluate approved rules<br>Open incidents"] <--> DB
    DB <--> RUNTIME["backend/worker/<br>Evidence, alerts and ticket delivery"]
    API <--> ERP["mock-erp/<br>Demo maintenance tickets"]
    RUNTIME --> ERP

```

Monitoring itself is deterministic: once a rule is approved, the worker evaluates readings against that rule and records the result. A durable job queue preserves work across retries and restarts.

Docker Compose also provisions Redis and MinIO for supporting infrastructure.

### Hosted request path

```mermaid
flowchart LR
    B["Browser"] --> V["Vercel<br>frontend/"]
    V -->|"/api/* and /v1/* proxy"| R["Render<br>FastAPI app.main:app<br>+ embedded worker"]
    R --> P[("Render PostgreSQL")]
    R --> S["Sarvam AI APIs<br>and Token Factory"]
```

## Tech stack

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js 15, React 19, TypeScript, Three.js, React Flow (`@xyflow/react`), Lucide |
| Backend | Python 3.11, FastAPI, Uvicorn, SQLAlchemy, Pydantic, HTTPX |
| AI | Sarvam AI, Gemma 4 on Token Factory, LangChain Core |
| Data | PostgreSQL in production, SQLite for local integrated development, Redis and MinIO in Docker Compose |
| Security | Argon2 password hashing, HTTP-only cookie sessions, role and workspace permissions |
| Integrations | Demo ERP, machine simulator with Modbus TCP, edge gateway, read-only MCP server |
| Deployment and testing | Docker Compose, Vercel, Render, pytest |

## Safety and access control

- **Human approval:** a different supervisor approves the exact tested version of a rule.
- **Restricted actions:** Kriyant rejects executable code, raw SQL and commands to start, stop or adjust machinery.
- **Consented knowledge:** lessons are shared after review; retired records are excluded from new retrieval.
- **Permissions:** operators can draft and test rules, capture lessons, acknowledge incidents and prepare handovers. Supervisors can also approve rules, review or retire lessons and resolve incidents.
- **Traceability:** handovers cite their source records, and rule changes and approvals are stored in an audit trail.
- **Secrets:** provider keys stay on the server. Commit only placeholder values from [`.env.example`](.env.example).

See [Security and access](docs/markdown/07_Security_and_access.md) and [AI guardrails](docs/markdown/08_AI_guardrails.md).

## Quick start

### Recommended: integrated local demo

Requires **Python 3.11+** and **Node.js 22+**. This launcher uses SQLite and creates demo accounts automatically, so no separate database setup is needed.

On macOS or Linux:

```bash
git clone -b prod https://github.com/ishyamprasath/kriyant.git
cd kriyant

python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r backend/requirements.txt -r worker/requirements.txt -r mock-erp/requirements.txt
npm --prefix frontend ci

DEMO_MOCK_AI=true python run_dev.py
```

On Windows PowerShell, after cloning and entering the repository:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1

python -m pip install -r backend/requirements.txt -r worker/requirements.txt -r mock-erp/requirements.txt
npm --prefix frontend ci

$env:DEMO_MOCK_AI = "true"
python run_dev.py
```

1. Open **[http://localhost:3022](http://localhost:3022)**.
2. The launcher prints the location of `demo.txt`, which contains the generated local accounts for an operator, three supervisors and a technician. On Windows this is `%LOCALAPPDATA%\Kriyant\dev-integrated\demo.txt`; elsewhere the same folder is under the user's home directory.
3. Keep that file private. Press **Ctrl+C** in the terminal to stop the services.

The integrated launcher starts the API on port **8125**, the demo ERP on **8126**, the workers and the frontend. To enable live Sarvam features, create `backend/.env` with `SARVAM_API_KEY=your_key` and `DEMO_MOCK_AI=false`, clear the shell's `DEMO_MOCK_AI` override, and restart the launcher.

<details>
<summary><strong>Option: Docker Compose</strong></summary>

Requires Docker with Docker Compose.

```bash
cp .env.example .env
# Optional: edit .env to set SARVAM_API_KEY and DEMO_MOCK_AI=false
docker compose up --build
```

In a second terminal, create a supervisor and an operator. Each prompt asks for a password of at least 12 characters.

```bash
docker compose exec api python -m app.provision lead@example.org Lead supervisor
docker compose exec api python -m app.provision operator@example.org Operator operator
```

Open [http://localhost:3000](http://localhost:3000). The API is at [http://localhost:8000/api/health](http://localhost:8000/api/health).

</details>

<details>
<summary><strong>Option: native enterprise stack with simulator</strong></summary>

This starts the core API, demo ERP, agent service, machine simulator and edge gateway using SQLite by default.

```bash
python -m pip install -r backend/requirements.txt -r agent_service/requirements.txt -r machine_simulator/requirements.txt -r edge_gateway/requirements.txt -r mock-erp/requirements.txt
python run_enterprise.py
```

In another terminal, from the repository root:

```bash
cd frontend
npm ci
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run dev
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000) and create an account. See [Live workspaces](docs/live-workspaces.md) for the PowerShell equivalent and additional configuration.

</details>

### Configuration

The root [`.env.example`](.env.example) lists placeholder settings for Docker Compose. Native launchers read `backend/.env`. Never commit real keys.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Database connection string |
| `DEMO_MOCK_AI` | `true` uses demo behavior; `false` enables configured live AI |
| `SARVAM_API_KEY` | Server-side Sarvam API key |
| `CORS_ORIGINS` | Browser origins allowed to call the API |
| `NEXT_PUBLIC_API_BASE_URL` | API base URL for the frontend |
| `EMBEDDED_WORKER` | Runs the queue consumer inside the API process |

### Tests

```bash
cd backend
python -m pytest -q

cd ../frontend
npm run build
```

## Deployment

- **Backend:** deploy [`render.yaml`](render.yaml) as a Render Blueprint. It creates a FastAPI web service and PostgreSQL database on the free plan, with an embedded worker. Set `SARVAM_API_KEY` and `INITIAL_ACCOUNTS` as Render secrets.
- **Frontend:** deploy the `frontend/` directory to Vercel. [`frontend/vercel.json`](frontend/vercel.json) proxies `/api/*` and `/v1/*` to Render. When deploying a separate copy, update these destinations and the backend's `CORS_ORIGINS`.
- **Separate services:** an alternative multi-service blueprint is in [`render.microservices.yaml`](render.microservices.yaml).

See the [deployment and testing runbook](docs/markdown/10_Deployment_and_testing_runbook.md).

## Repository structure

```text
kriyant/
├── frontend/                 Next.js web app, three twins, 3D factory and voice interface
│   └── src/
│       ├── app/              Page routes such as factory, machine-twin and handover
│       ├── components/       Shared UI and 3D walkthrough components
│       └── lib/              API client and frontend utilities
├── backend/
│   ├── app/
│   │   ├── main.py           FastAPI application
│   │   ├── routes/           Voice, rules, machines, knowledge, incidents and handovers
│   │   ├── enterprise/       Enterprise workspaces and connected assets
│   │   ├── v1/               Operations APIs
│   │   ├── engine.py         Rule validation, replay and sustained-signal evaluation
│   │   ├── sarvam_client.py  Sarvam integrations
│   │   ├── document_ai.py    Manual and SOP extraction
│   │   ├── briefing.py       Shift handover generation
│   │   ├── languages.py      Language catalog and voice fallbacks
│   │   ├── auth.py           Authentication and sessions
│   │   ├── models.py         Database models
│   │   └── worker.py         Background monitoring worker
│   ├── worker/               Incident evidence, alerts and ticket delivery
│   └── tests/                Backend pytest suite
├── agent_service/            Separate agent, workflow and 3D model service
├── machine_simulator/        Simulated machine telemetry
├── edge_gateway/             Edge data collection, buffering and synchronization
├── edge/                     Supporting edge gateway material
├── mock-erp/                 Demo ERP and maintenance tickets
├── worker/                   Docker image for the runtime worker
├── db/                       Database migrations and seed data
├── contracts/                Proposed Design 1.0 API contract
├── docs/                     Product, technical and operating documentation
│   └── assets/readme/        Screenshots and video thumbnails used in this README
├── run_dev.py                Integrated signed-in local demo launcher
├── run_enterprise.py         Native enterprise stack launcher
├── kriyant_cli.py            Command-line client
├── docker-compose.yml        Local multi-service Docker setup
├── render.yaml               Hosted Render Blueprint
└── .env.example              Placeholder environment variables
```

## Limitations

Kriyant is a hackathon prototype. Its demonstrations use simulated machine readings, and it does not control real equipment or send commands to machinery. The 3D layouts are illustrative. Forecasts are advisory, and the ERP connection in the demo is simulated. Some spoken languages rely on fallback voices. The public demo is hosted on free infrastructure and has restricted functionality.

## Documentation

| Topic | Documents |
| --- | --- |
| Product and requirements | [Product requirements](docs/markdown/01_Product_requirements_PRD.md) · [Technical requirements](docs/markdown/02_Technical_requirements_TRD.md) · [Application flow](docs/markdown/03_Application_flow.md) |
| Interface and data | [UI and UX design brief](docs/markdown/04_UI_and_UX_design_brief.md) · [Backend schema](docs/markdown/05_Backend_schema.md) · [API integration](docs/markdown/06_API_integration_and_specifications.md) |
| Security | [Security and access](docs/markdown/07_Security_and_access.md) · [AI guardrails](docs/markdown/08_AI_guardrails.md) |
| Current features | [3D factory walkthrough](docs/factory-walkthrough.md) · [Live workspaces](docs/live-workspaces.md) |
| Testing and operations | [Feature tickets](docs/markdown/09_Feature_ticket_list.md) · [Deployment runbook](docs/markdown/10_Deployment_and_testing_runbook.md) · [Operations demo](docs/ops/DEMO.md) |
| Complete design | [Kriyant Design 1.0 PDF](docs/Kriyant_Design_1.0_Complete.pdf) · [API contract](contracts/Kriyant_OpenAPI.yaml) |

## Team

**Team Gravity Surfers**

- [Haresh Sainaath S](https://github.com/haresh-sai06)
- [Shyam Prasath S](https://github.com/ishyamprasath)

Built for the **Sarvam AI Year-End Hackathon 2026**.
