# Meetings POC

Small production-style proof-of-concept where MCP tool calls are routed through Zuplo to a FastAPI service that stores extracted action items in HarperDB (managed).

## Layout
- `api/`: FastAPI app
- `.env.example`: HarperDB/API env template
- `README.md`: this guide

## API
- `GET /health` → `{ "status": "ok" }`
- `POST /mcp/meetings.create`
  - input: `{ title?, occurred_at?, raw_notes, source? }`
  - output: `{ meeting_id, actions: [{ id, title, owner?, due_date?, priority?, status, confidence }] }`
  - Extractor is rule-based: bullets/lines starting with `-`, `*`, `1.`, or `action:` become action candidates. Owners are pulled from `@handle`, due dates from `due 2025-01-01`/`by 2025-01-01`, and simple priorities (`high|med|low|p0-p3`).

## Local (Python) quickstart
```bash
cd api
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export HARPERDB_URL=https://<your-instance>.harperdbcloud.com
export HARPERDB_USERNAME=<user>
export HARPERDB_PASSWORD=<password>
export HARPERDB_SCHEMA=actions_app
uvicorn app.main:app --reload --port 8000
```
The service auto-creates schema/tables on startup against your managed HarperDB.

## Deploying to Linode (one-box)
1) Provision a Linode (Ubuntu) with Python 3.11+, git, and SSH access for Fabric.  
2) Clone this repo to `/opt/meetings_poc` (or set `repo_path` in `~/.fabric.yml`).  
3) Copy `.env.example` to `.env` and fill in your HarperDB Cloud URL/creds.  
4) Deploy/start via Fabric: `fab -H user@host deploy` (runs venv install and launches uvicorn with nohup).  
5) Open port `8000` in the Linode firewall/security group as needed.  
6) Zuplo: configure a route/policy to forward MCP tool traffic to the Linode public IP on port `8000`, preserving the path. No special headers required; FastAPI expects the POST body as documented above.

## Fabric deployment
Prereq: `pip install fabric` locally. Update `~/.fabric.yml` to set `repo_path` on the target host if you don’t want the default `/opt/meetings_poc`.
```
fab -H user@linode.example deploy
```
The task pulls the repo on the remote host, installs deps into a venv, and restarts uvicorn (simple `pkill` + `nohup` pattern—swap in systemd for production).

## Environment variables (API)
- `HARPERDB_URL` (required)
- `HARPERDB_USERNAME` (required)
- `HARPERDB_PASSWORD` (required)
- `HARPERDB_SCHEMA` (default: `actions_app`)
- `LOG_LEVEL` (default: `INFO`)

## HarperDB bootstrap
On startup the API:
- creates schema `${HARPERDB_SCHEMA}` if missing
- creates tables `${schema}.meetings` (hash: `meeting_id`) and `${schema}.actions` (hash: `id`) if missing

## Example request
```bash
curl -X POST http://localhost:8000/mcp/meetings.create \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Sprint review",
    "occurred_at": "2025-01-10T10:00:00Z",
    "source": "zoom",
    "raw_notes": "- action: @alex ship release notes by 2025-01-12 (high)\n- @sam set up perf test env"
  }'
```
