# CareFlow – Deployment guide (stage 6)

How to move CareFlow from the developer's computer to a server in the cloud, so that anyone can open it in a browser.
Based on the course guide "מדריך לפריסת מערכת תוכנה" (recommended path: one Ubuntu virtual machine on Azure for Students, running both containers).

## Development vs. production

| | Development (`docker-compose.yml`) | Production (`compose.prod.yaml`) |
|---|---|---|
| Frontend | Vite dev server, port 5173, code mounted from disk | React built into static files, served by **Caddy** on ports 80/443 |
| Backend | `uvicorn --reload`, port 8000 open, code mounted | `uvicorn` without reload, code baked into the image, port 8000 **not** open to the internet |
| API address in the browser | `http://localhost:8000/...` | same site, `/api/...` (Caddy forwards to `backend:8000` and removes `/api`) |
| HTTPS | no | automatic certificate (Let's Encrypt) when `SITE_ADDRESS` is a domain name |
| Database | Supabase (shared cloud) | the same Supabase project |

```
browser ──HTTPS──> Caddy (frontend container, 80/443)
                     ├── /api/*  ──> backend:8000 (FastAPI, internal network only) ──> Supabase
                     └── /*      ──> React static files
```

Files: `compose.prod.yaml`, `frontend/Dockerfile.prod`, `frontend/Caddyfile`. The development files are unchanged.

## 1. Create the server (Azure for Students)
1. Sign up at https://azure.microsoft.com/en-us/free/students (student credit, no credit card), then open https://portal.azure.com.
2. **Create a resource → Virtual machine**: image **Ubuntu Server 24.04 LTS**, a small size (e.g. `Standard_B1s` / `B2s`), authentication **SSH public key**, user `azureuser`. Check the estimated cost.
3. **Networking → inbound ports**: allow **22 (SSH)** – preferably only from your own IP – and **80 (HTTP)**, **443 (HTTPS)**. Do **not** open 8000.
4. Note the VM's public IP address (`SERVER_IP`).

## 2. Install Docker and get the code
```bash
ssh -i <your-key>.pem azureuser@SERVER_IP
```
```bash
sudo apt update && sudo apt install -y git ca-certificates curl
curl -fsSL https://get.docker.com | sudo sh
sudo docker version && sudo docker compose version
```
```bash
git clone https://github.com/matanel24/careflow.git
cd careflow
```
(If the repository is private, use a read-only **deploy key**, never a token inside the URL.)

## 3. Secrets (.env on the server only)
```bash
cp .env.example .env
chmod 600 .env
nano .env
```
Fill in `SUPABASE_URL`, `SUPABASE_KEY` (service_role – stays on the server, never in the browser), `GEMINI_API_KEY`, and:
- `SITE_ADDRESS=SERVER_IP.sslip.io` (e.g. `20.30.40.50.sslip.io`) – a free host name that points to the IP, so Caddy can get a real HTTPS certificate, **or** your own domain whose A record points to `SERVER_IP`.
- Leave `SITE_ADDRESS` empty only for a quick plain-HTTP test (no real data, no passwords).

Any key that was ever shared in chat/WhatsApp or committed should be rotated before going live.

## 4. Start
```bash
sudo docker compose -f compose.prod.yaml config --quiet
sudo docker compose -f compose.prod.yaml up -d --build
sudo docker compose -f compose.prod.yaml ps
```

## 5. Check after deployment (from another computer)
```bash
curl -I https://SERVER_IP.sslip.io
curl https://SERVER_IP.sslip.io/api/health
```
Expected: `200` and `{"status":"ok"}`. Then in the browser check: the home screen shows server status OK, a read action (patient list, appointments), a write action (book an appointment, visit summary), the AI assistant, and the pharmacy screen.
Logs: `sudo docker compose -f compose.prod.yaml logs --tail=100` (never put secrets in screenshots).

## 6. Updating to a new version
```bash
cd ~/careflow
git fetch --tags
git checkout v3.0-sprint3        # the tested release tag (example)
sudo docker compose -f compose.prod.yaml up -d --build
```
Rollback: check out the previous tag and run the same `up -d --build`. A code rollback does **not** undo database migrations – back up Supabase before running a new migration.

## Alternative: Render (free, no credit card)
Used when no Azure credit is available (the course guide lists Render as the simple alternative). Two services from `render.yaml`:
- `careflow-api` – the backend Docker image (`backend/`), health check `/health`, secrets typed in the Render dashboard.
- `careflow-web` – the React app as a static site, built with `VITE_API_URL` = the API's Render address.

Steps: sign in at https://render.com with GitHub → **New → Blueprint** → repository `matanel24/careflow` → fill `SUPABASE_URL`, `SUPABASE_KEY`, `GEMINI_API_KEY`, `AI_MODEL` → **Apply**.
If Render gives different addresses than `careflow-api.onrender.com` / `careflow-web.onrender.com`, update `CORS_ORIGINS` (API) and `VITE_API_URL` (web) and redeploy.
Limits of the free plan: the API sleeps after 15 minutes without traffic, so the first request after that takes about a minute.

## Troubleshooting
| Problem | Check |
|---|---|
| Site does not open | VM running? ports 80/443 open in the Azure network settings? `docker compose ... ps` |
| `502 Bad Gateway` | backend container running? `docker compose ... logs backend` |
| `503 Database is not configured` / data errors | `.env` values, service_role key, migrations 001–012 run |
| No HTTPS certificate | `SITE_ADDRESS` must be a name (not a bare IP) that points to this server, and ports 80+443 must be open |
| Changed `requirements.txt` / `package.json` | rebuild with `--build`, a restart is not enough |

## Deployment record (fill in after deploying)
| Field | Value |
|---|---|
| Version (tag) | v3.1-final (commit c878fd6) |
| Date | 28/12/2026 |
| Cloud service | Render free plan (Blueprint `render.yaml`): `careflow-api` Docker web service (Oregon) + `careflow-web` static site. Azure for Students was not available (credit expired). |
| Public URL | https://careflow-web-bk5q.onrender.com (API: https://careflow-api-04l6.onrender.com) |
| Deployed by | Matanel Saltsman |
| Post-deployment check (health, read, write, AI) | |

## Cost
Stop or delete the VM when it is no longer needed (Azure portal → VM → Stop / Delete), and keep an eye on the remaining student credit.
