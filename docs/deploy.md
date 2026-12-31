# Deploying the call dashboard

The app runs on one server with Docker Compose: five containers, one public entry point,
HTTPS and a login in front of everything.

```text
browser ──HTTPS + login──▶ web (Caddy: UI files, /api proxy, certificates)
                               │
                               ▼
                           gateway ──▶ ingestion (SQLite: uploaded data)
                               │   ──▶ analytics (no state)
                               └─────▶ ai (SQLite: cost log, saved answers; Claude key)
```

| Container | Built from | Port | Keeps data in |
|-----------|-----------|------|---------------|
| `web` | `deploy/web.Dockerfile`: React build served by Caddy | 80, 443 (public) | `caddy-data` (certificates) |
| `gateway` | `deploy/service.Dockerfile`, `SERVICE=gateway` | 8000 (inside only) | none |
| `ingestion` | same, `SERVICE=ingestion` | 8000 (inside only) | `ingestion-data` volume |
| `analytics` | same, `SERVICE=analytics` | 8000 (inside only) | none |
| `ai` | same, `SERVICE=ai` | 8000 (inside only) | `ai-data` volume |

Only `web` is published. The Python services talk over the Compose network and cannot be
reached from outside. The browser calls `/api/...` on the same origin, so no CORS setup is
needed.

## What you need

- A Linux VM with Docker Engine and the Compose plugin (2 vCPU and 2 GB RAM is plenty). Any
  cloud works: AWS EC2, Azure VM, Google Compute Engine, DigitalOcean, Hetzner.
- Ports 80 and 443 open to the internet (80 is needed for the certificate check).
- A domain or subdomain with a DNS `A` record pointing at the VM's public IP.
- Optional: a Claude API key. Without it every page works and the AI features say they are off.

## Steps

1. Get the code on the server:

   ```bash
   git clone https://github.com/tejasing-st/conversational-messaging-dashboard.git
   cd conversational-messaging-dashboard
   ```

2. Create the settings file and fill it in. `.env` is gitignored and kept out of every image
   by `.dockerignore`.

   ```bash
   cp .env.example .env
   chmod 600 .env
   nano .env
   ```

   | Setting | Value |
   |---------|-------|
   | `SITE_ADDRESS` | Your domain, for example `dashboard.example.com` |
   | `BASIC_AUTH_USER` / `BASIC_AUTH_PASSWORD` | The login people will use. Required |
   | `ANTHROPIC_API_KEY` | Optional. Only the `ai` container receives it |
   | `AI_SPEND_OFFSET_USD` | AI spend made outside the app, added to the reported total |

3. Build and start:

   ```bash
   docker compose up -d --build
   docker compose ps          # every service "healthy", web "running"
   ```

   Caddy gets a Let's Encrypt certificate on the first request; that can take a few seconds.

4. Open `https://<your domain>`, sign in, and upload the CSVs on the Upload page.

## Everyday tasks

| Task | Command |
|------|---------|
| Logs | `docker compose logs -f gateway` (or any service) |
| Update to the latest code | `git pull && docker compose up -d --build` |
| Change the login or key | edit `.env`, then `docker compose up -d` |
| Stop | `docker compose down` (data volumes are kept) |
| Back up the data | `docker compose cp ingestion:/data/ingestion.db ./backup/` and the same for `ai:/data/ai.db` |
| Delete all data | `docker compose down -v` (removes the volumes; cannot be undone) |

## Try it locally first

Leave `SITE_ADDRESS=:80`, set a login, run `docker compose up -d --build`, and open
<http://localhost>. Plain HTTP sends the password readably, so use `:80` only on your own
machine.

## Limits of this setup

- **One server.** Ingestion and AI keep their data in SQLite, so each runs as a single
  container. Scaling out would mean moving them to a shared database first.
- **One shared login.** Basic auth has no per-user accounts or audit trail. Anyone with the
  login can upload data and use AI features. The app sets no spending limit, so set one on the
  Claude key itself (Claude Console) before deploying with a key. Rotate the password by
  editing `.env` when people leave.
- **No backups by default.** Copy the two `.db` files on a schedule (cron with the commands
  above, or volume snapshots from your cloud).
