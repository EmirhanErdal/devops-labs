# devops-labs

[![CI](https://github.com/EmirhanErdal/devops-labs/actions/workflows/ci.yml/badge.svg)](https://github.com/EmirhanErdal/devops-labs/actions/workflows/ci.yml)

One small Flask API and a static page, packaged and deployed four different
ways: plain Python, Docker Compose, Kubernetes and a classic Nginx + Gunicorn
setup managed by systemd. A GitHub Actions pipeline lints and tests the code,
builds both images, runs the Compose stack and deploys the manifests to a
throwaway kind cluster on every push.

The repository started as a set of separate university DevOps / open source
software assignments (a Flask API in a container, Kubernetes manifests for the
API and for Nginx, an Nginx + WSGI setup and a static page). They have been
consolidated here into one project with a single API, shared configuration and
CI.

## Architecture

```mermaid
flowchart LR
    user([Browser / curl]) -->|:8080 or NodePort 30080| web

    subgraph web [web: Nginx]
        static[static page<br/>index.html, script.js]
        proxy["/api/* reverse proxy"]
    end

    proxy -->|http://api:8000| api

    subgraph api [api: Flask + Gunicorn]
        routes[REST endpoints]
        csv[(users.csv)]
        routes --> csv
    end

    routes -->|/facts/*| ext[(public fact APIs)]
```

* **web**: Nginx serves the static page and forwards `/api/*` to the API
  (stripping the `/api` prefix). The page calls `/api/health` and `/api/users`.
* **api**: Flask app served by Gunicorn on port 8000. Users are stored in a CSV
  file; two endpoints proxy public "fact" APIs with a timeout and return `502`
  if the upstream is down.

The same `nginx.conf` works in Compose and Kubernetes because the upstream
host is `api` in both (Compose service name / Kubernetes Service name).

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | status, version and hostname (used by probes) |
| `GET` | `/users` | list users |
| `POST` | `/users` | add a user: `{"name": "dave", "age": 41, "city": "Hillview"}` |
| `GET` | `/users/<name>` | one user, `404` if missing |
| `DELETE` | `/users/<name>` | delete a user |
| `GET` | `/cities` | distinct cities |
| `GET` | `/facts/cats?count=N` | `N` (1 to 10) cat facts from meowfacts |
| `GET` | `/facts/random` | one random fact from uselessfacts |

Invalid input returns `400`, duplicates `409`. The sample data in
`data/users.csv` is made up.

## Running it

### 1. Locally with Python

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

flask --app wsgi run --port 8000          # development server
gunicorn --bind 0.0.0.0:8000 wsgi:app     # or Gunicorn (Linux/macOS)

curl localhost:8000/health
curl -X POST localhost:8000/users -H 'Content-Type: application/json' \
     -d '{"name":"dave","age":41,"city":"Hillview"}'
```

Tests and lint:

```bash
ruff check . && ruff format --check .
pytest
```

### 2. Docker Compose

```bash
docker compose up --build -d
open http://localhost:8080          # static page through Nginx
curl localhost:8080/api/users       # API through Nginx
curl localhost:8000/health          # API directly
docker compose down -v
```

The API image runs as a non-root user and has a `HEALTHCHECK`; the `web`
service waits until the API is healthy. User data lives in the `api-data`
named volume, so it survives container restarts.

### 3. Kubernetes (kind or minikube)

```bash
docker build -t devops-labs-api:local .
docker build -t devops-labs-web:local static-site

# kind
kind create cluster --name devops-labs
kind load docker-image devops-labs-api:local devops-labs-web:local --name devops-labs
# minikube: minikube image load devops-labs-api:local && minikube image load devops-labs-web:local

kubectl apply -k k8s
kubectl -n devops-labs rollout status deployment/api
kubectl -n devops-labs port-forward service/web 8080:80
curl localhost:8080/api/health      # run it a few times: "host" changes between the two API pods
```

What is in `k8s/`:

* `api` Deployment (2 replicas) with CPU/memory requests and limits,
  readiness and liveness probes on `/health`, non-root security context;
  ClusterIP Service `api:8000`.
* `web` Deployment (2 replicas) with probes on `/nginx-health`; NodePort
  Service on `30080`.
* `kustomization.yaml` puts everything in the `devops-labs` namespace.

Clean up with `kubectl delete -k k8s` or `kind delete cluster --name devops-labs`.

### 4. Nginx + Gunicorn + systemd on a VM

The files in `deploy/nginx-wsgi/` describe a classic single-server setup on
Ubuntu/Debian: Gunicorn listens on a Unix socket, systemd keeps it running and
Nginx serves the static page and proxies `/api/` to the socket. The WSGI entry
point is `wsgi.py` in the repository root.

```bash
sudo apt install nginx python3-venv
sudo git clone https://github.com/EmirhanErdal/devops-labs /opt/devops-labs
cd /opt/devops-labs
sudo python3 -m venv .venv && sudo .venv/bin/pip install -r requirements.txt
sudo chown -R www-data:www-data /opt/devops-labs/data

sudo cp deploy/nginx-wsgi/devops-labs.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now devops-labs

sudo cp deploy/nginx-wsgi/devops-labs.nginx.conf /etc/nginx/sites-available/devops-labs
sudo ln -s /etc/nginx/sites-available/devops-labs /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx

curl localhost/api/health
```

## CI

`.github/workflows/ci.yml` has three jobs:

1. **Lint and test**: `ruff check`, `ruff format --check`, `pytest` (the
   external fact APIs are mocked).
2. **Docker build and Compose smoke test**: builds both images, starts the
   stack with `docker compose up --wait` and calls the page and the API
   through Nginx, including a write.
3. **Deploy to kind**: creates a kind cluster, loads the images, applies
   `k8s/`, waits for both rollouts and calls the API through the `web`
   Service.

## Project layout

```text
app/                    Flask application
  __init__.py           create_app() and the routes
  storage.py            CSV-backed user store
  facts.py              clients for the public fact APIs
wsgi.py                 WSGI entry point (Gunicorn, Flask CLI)
data/users.csv          sample data
tests/                  pytest tests
Dockerfile              API image
compose.yaml            api + web stack
static-site/            Nginx image: config and static page
k8s/                    Kubernetes manifests (kustomize)
deploy/nginx-wsgi/      Nginx site and systemd unit for a VM
.github/workflows/      CI pipeline
```

## Notes and trade-offs

* **CSV instead of a database.** It keeps the example self-contained, and
  writes are atomic (temp file + rename) and guarded by a lock inside one
  process. Gunicorn therefore runs one worker with four threads. In
  Kubernetes every replica has its own copy of the file, so writes are not
  shared between pods; a real service would use a database or at least a
  shared volume with a single writer.
* **Images are loaded into the cluster, not pulled.** The manifests use
  `:local` tags with `imagePullPolicy: IfNotPresent` so they work with kind and
  minikube without a registry. For a real cluster, push the images to a
  registry and change the `image:` fields (or use a kustomize `images:`
  override).
* **No TLS.** Nginx listens on plain HTTP; in production TLS would be
  terminated at Nginx or at an ingress controller.
* **External calls have timeouts.** The fact endpoints fail fast with `502`
  instead of hanging a worker thread when the upstream API is slow or down.
