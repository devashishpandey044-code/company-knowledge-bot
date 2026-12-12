# Deploying Cairn

How Cairn runs on the internet, how to set it up from zero, and how to run it day to day.
Total cost: **$0** (Azure for Students free services, plus free plans from Neon, Backblaze and
Groq). No credit card is needed for any of them.

- [What runs where](#what-runs-where)
- [One-time setup](#one-time-setup) (about an hour, once)
- [Everyday operations](#everyday-operations): deploys, logs, rollback
- [Costs and limits](#costs-and-limits)
- [Troubleshooting](#troubleshooting)

## What runs where

```mermaid
flowchart LR
    U([Browser]) -->|HTTPS| C
    subgraph VM["Azure VM: Ubuntu, 1 GB RAM + 2 GB swap"]
        C["Caddy<br/>HTTPS + web app"] -->|/api| A["FastAPI<br/>+ document processing"]
        A --> R[("Redis<br/>rate limits")]
    end
    A -->|SQL over TLS| N[("Neon Postgres<br/>pgvector + RLS")]
    A -->|S3 API| B[("Backblaze B2<br/>original files")]
    A -->|HTTPS| G["Groq<br/>LLM"]
    GH["GitHub Actions"] -->|push images| REG[("ghcr.io")]
    GH -->|SSH: deploy| VM
    VM -->|pull images| REG
```

| Part | Where | Why there |
|---|---|---|
| Web app + HTTPS | **Caddy** container on the VM | Gets and renews a free Let's Encrypt certificate by itself; serves the React app; forwards `/api` to FastAPI. Browser and API share one address, so the login cookie works and no CORS is needed. |
| API + document processing | **FastAPI** container on the VM | Processes uploads in the same process (`DOCUMENT_QUEUE=inline`) so the 1 GB server holds the AI model only once. See [ADR-005](adr/005-single-server-deployment.md). |
| Rate limits, AI quotas | **Redis** container on the VM | Tiny; only counters that expire. |
| Database | **Neon** (managed Postgres, Singapore) | pgvector and Row-Level Security work as locally; backups and scale-to-zero included. |
| Uploaded files | **Backblaze B2** (S3-compatible) | The same S3 code as RustFS locally; 10 GB free. |
| LLM | **Groq** via LiteLLM | Same as in development. |
| Images | **GitHub Container Registry** | Built and tested by GitHub Actions; the server only downloads them (building on a 1 GB server would be slow and could run out of memory). |

The pieces in the repo:

| File | What it does |
|---|---|
| `backend/Dockerfile` | API image: Python packages + the embedding model, runs as a non-root user |
| `frontend/Dockerfile`, `frontend/Caddyfile` | Web image: the built React app inside Caddy, with security headers |
| `deploy/docker-compose.yml` | The three containers on the server |
| `deploy/production.env.example` | Every production setting, explained |
| `deploy/setup-server.sh` | One-time server setup: swap, Docker, log limits, security updates |
| `deploy/remote-deploy.sh` | Runs on the server during each deploy: pull, migrate, restart |
| `.github/workflows/deploy.yml` | Builds and tests the images on every PR; on `main`, publishes and deploys them |

## One-time setup

You'll create four free accounts and one server. Keep a private note (not in the repo!) of
every value marked 📝; you'll paste them into the server's settings file in step 5.

Commands marked 📍 **Laptop** run in Git Bash on your computer. Commands marked 📍 **Server**
run inside the SSH session on the Azure VM.

### Step 1: Database (Neon)

1. Go to [neon.com](https://neon.com) and sign up with GitHub. No card needed.
2. **Create project**: name `cairn`, Postgres **17**, region **AWS Asia Pacific 1 (Singapore)**.
3. On the project dashboard click **Connect**. Choose database `neondb`, role
   `neondb_owner`, and turn **Connection pooling OFF** (we need the direct connection).
4. Copy the connection string. 📝 This is `MIGRATIONS_DATABASE_URL`. It looks like
   `postgresql://neondb_owner:...@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.

You don't create the app's database user yourself: the first migration creates `kb_app` with
the password you choose in step 5.

### Step 2: File storage (Backblaze B2)

1. Go to [backblaze.com](https://www.backblaze.com/sign-up/cloud-storage) and sign up for
   **B2 Cloud Storage**. No card needed. Pick region **US West** (your account stays in it).
2. **Buckets → Create a Bucket**:
   - Name: `cairn-docs-` plus something unique, e.g. `cairn-docs-devashish7` 📝 `S3_BUCKET`
   - Files in bucket: **Private**
   - Default encryption: **Enable**
   - Object lock: **Disable**
3. On the new bucket, note the **Endpoint**, e.g. `s3.us-west-004.backblazeb2.com`.
   📝 `S3_ENDPOINT_URL` = `https://` + the endpoint. 📝 `S3_REGION` = the middle part
   (`us-west-004`).
4. **Application Keys → Add a New Application Key**: name `cairn-api`, access only to your
   bucket, **Read and Write**. 📝 `keyID` is `S3_ACCESS_KEY`, `applicationKey` is
   `S3_SECRET_KEY`. The application key is shown only once.

### Step 3: The server (Azure for Students)

1. Activate [Azure for Students](https://azure.microsoft.com/free/students/) with your college
   email. No card needed. You get $100 of credit and free services for 12 months.
2. 📍 **Laptop**: make an SSH key for yourself (skip if you already have `~/.ssh/id_ed25519`):
   ```bash
   ssh-keygen -t ed25519 -C "devashish-laptop"
   cat ~/.ssh/id_ed25519.pub
   ```
   Press Enter for the default file; choose a passphrase you'll remember. Copy the line that
   `cat` prints (the **public** key; the file without `.pub` is private: never share it).
3. In the [Azure portal](https://portal.azure.com): **Virtual machines → Create → Azure virtual
   machine**.
   - **Basics**
     - Resource group: **Create new** → `cairn`
     - Virtual machine name: `cairn-vm`
     - Region: **(Asia Pacific) Southeast Asia**: Singapore, next to the Neon database. If your
       subscription doesn't allow it, use **Central India**.
     - Image: **Ubuntu Server 24.04 LTS - x64 Gen2**
     - Size: **Standard_B2ats_v2** (2 vCPUs, 1 GiB). It should say *Free services eligible*.
     - Authentication: **SSH public key**, username `azureuser`, key source **Use existing
       public key**, paste the line from step 2.
     - Public inbound ports: allow **SSH (22), HTTP (80), HTTPS (443)**.
   - **Disks**: OS disk size **64 GiB (P6)**, type **Premium SSD**. This matches the free
     offer (two 64 GB P6 disks).
   - **Management**: make sure **auto-shutdown is off** (a demo should stay up).
   - **Review + create → Create**.
4. When it's ready, open the VM → **Overview → DNS name: Not configured** → set a DNS name
   label, e.g. `cairn-devashish` → **Save**. Your address is now something like
   `cairn-devashish.southeastasia.cloudapp.azure.com`. 📝 `SITE_ADDRESS` (and `DEPLOY_HOST`
   in step 6).

> Port 22 stays open to everyone because GitHub's deploy machines change IP address. That's
> safe here: Azure's Ubuntu image only accepts SSH keys, never passwords.

### Step 4: Prepare the server

📍 **Laptop** (repo root). Replace the address with yours:
```bash
HOST=cairn-devashish.southeastasia.cloudapp.azure.com
scp deploy/setup-server.sh azureuser@$HOST:~
ssh azureuser@$HOST
```
Type `yes` the first time (it's asking you to trust the server's fingerprint).

📍 **Server**:
```bash
sudo bash setup-server.sh
exit
```
This adds 2 GB of swap, installs Docker from Docker's official repository, limits log sizes,
turns on automatic security updates and creates `/opt/cairn`. Log in again afterwards so your
user can use Docker.

### Step 5: The production settings file

📍 **Laptop**: generate two random values (run it twice):
```bash
openssl rand -hex 32
```
📝 The first is `APP_DB_PASSWORD`, the second `JWT_SECRET`. Hex characters only, so they
never need escaping inside a URL.

📍 **Server** (`ssh azureuser@$HOST` again):
```bash
nano /opt/cairn/.env
```
Paste the contents of [`deploy/production.env.example`](../deploy/production.env.example)
and replace every example value with yours:

- `DATABASE_URL`: your `MIGRATIONS_DATABASE_URL`, but with `neondb_owner:<owner password>`
  replaced by `kb_app:<APP_DB_PASSWORD>`. Same host, same `?sslmode=require`.
- `LLM_API_KEY`: a Groq key. Create a new one named `cairn-production` so you can revoke it
  separately from your development key.

Save with `Ctrl+O`, Enter, `Ctrl+X`. Then lock it so only your user can read it:
```bash
chmod 600 /opt/cairn/.env
```

The API refuses to start if `JWT_SECRET` or `APP_DB_PASSWORD` is weak, if `DATABASE_URL`
doesn't use `APP_DB_PASSWORD`, or if the LLM key is missing. The error in the logs says which.

### Step 6: Let GitHub deploy to the server

GitHub Actions needs its **own** SSH key (never your personal one), plus the server's
fingerprint so it can't be tricked into deploying to a fake server.

📍 **Laptop**:
```bash
HOST=cairn-devashish.southeastasia.cloudapp.azure.com

# 1. A key only for deployments (no passphrase: a robot uses it)
ssh-keygen -t ed25519 -N "" -C "github-actions-deploy" -f ~/.ssh/cairn_deploy

# 2. Allow it on the server (adds the PUBLIC key to the server's authorized keys)
cat ~/.ssh/cairn_deploy.pub | ssh azureuser@$HOST "cat >> ~/.ssh/authorized_keys"

# 3. Give GitHub the private key, the server fingerprint, and where to deploy
gh secret set DEPLOY_SSH_KEY < ~/.ssh/cairn_deploy
ssh-keyscan -t ed25519 $HOST | gh secret set DEPLOY_KNOWN_HOSTS
gh variable set DEPLOY_HOST --body "$HOST"
gh variable set DEPLOY_USER --body "azureuser"
```
Optional, recommended: **Settings → Environments → production → Deployment branches → Selected
branches → main**, so only `main` can ever deploy.

### Step 7: First deploy

📍 **Laptop**:
```bash
gh workflow run deploy.yml --ref main
gh run watch
```
The workflow builds both images, tests them together, publishes them, copies the Compose file
to the server, runs the database migrations, starts the containers and finally checks
`https://<your address>/api/v1/health`. The first run takes about 8 minutes; later runs reuse
cached layers.

Open `https://<your address>`, create a workspace, and upload the fictional company documents
from `evals/sample_company/`. Use only fictional documents: the free LLM plan may use what you
send it.

## Everyday operations

**Deploying** happens by itself: every merge to `main` builds, tests and deploys. To redeploy
without a new commit: **Actions → Deploy → Run workflow** (or `gh workflow run deploy.yml`).
Every deploy is listed under **Environments → production**, with its commit.

📍 **Server** commands (from `/opt/cairn`):

| Task | Command |
|---|---|
| What's running | `docker compose ps` |
| Live API logs | `docker compose logs -f api` |
| HTTPS / Caddy logs | `docker compose logs -f web` |
| Memory and CPU | `free -h` and `docker stats --no-stream` |
| Restart everything | `docker compose restart` |
| Which version is live | `cat deployed-version` (a commit SHA) |

**Rolling back** to the version before the last deploy:
```bash
cd /opt/cairn
IMAGE_TAG=$(cat previous-version) docker compose up -d
```
Database migrations are not undone, so keep migrations backward-compatible (add columns and
tables; remove them in a later release).

**Rotating a secret** (for example a leaked Groq key): revoke it at the provider, put the new
value in `/opt/cairn/.env`, then `docker compose up -d` to restart with it.

## Costs and limits

| Service | Free allowance | Cairn's use |
|---|---|---|
| Azure VM B2ats v2 | 750 hours/month for 12 months (students) | One VM, always on: 730 h |
| Azure P6 disk | Two 64 GB disks for 12 months | One |
| Azure bandwidth | 100 GB out per month | Far below |
| Neon | 1 GB storage, 100 compute-hours/month, scales to zero after 5 idle minutes | The database only wakes for real traffic. The health check never touches it. |
| Backblaze B2 | 10 GB | A few MB |
| Groq | Free plan rate limits | Capped by Cairn's own limit: 200 questions per company per day |

Check **Cost Management → Cost analysis** in Azure a day after setup: it should show $0.00 (or
cents). If the credit ever ran out, Azure stops the resources instead of charging you.

When the student offer ends, two options: move the same Compose stack to any VPS with 1 GB or
more (only `SITE_ADDRESS` changes), or resize the VM and pay from a new credit.

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Browser can't connect at all | VM stopped, or ports 80/443 not allowed. Check the VM is running, and **Networking** has inbound rules for 80 and 443. |
| Certificate error | Caddy couldn't get a certificate yet. `docker compose logs web`: the DNS name must point to this VM, and port 80 must be open (Let's Encrypt checks over it). |
| Deploy fails at "Set up SSH" or "Copy the deploy files" | The key or fingerprint is wrong. Redo step 6. If you recreated the VM, its fingerprint changed: rerun the `ssh-keyscan` line. |
| Deploy fails at migrations | Wrong `MIGRATIONS_DATABASE_URL`, or the pooled Neon host (contains `-pooler`). Use the direct one. |
| API keeps restarting | `docker compose logs api`. "Unsafe production settings: ..." tells you which setting to fix. |
| Upload fails: "File storage is unavailable" | Check the four `S3_*` values; the key must have Read and Write access to that bucket. |
| A document stays "Processing" after a restart | A restart stops the job in progress. Press **Reprocess** on that document. |
| Everything is slow | Memory is full. `free -h`: if swap use keeps growing, resize the VM (**Size → B2als_v2**, 4 GB) and pay from the credit. |
| First request after a quiet period is slow | Neon wakes the database (about a second). Normal. |
