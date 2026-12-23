# api

## Resource-state read model

The oil & gas field list and filter-options endpoints are served from a
precomputed table, kept current by the API's writes and rebuilt by CI after each
deploy and every 6 hours. See [`READ_MODEL.md`](./READ_MODEL.md) for how it
works and how to rebuild or verify it.

## Authentication

Requests authenticate with an Auth0 access token in the `Authorization` header:

- `Authorization: Bearer <token>`, the usual form.
- `Authorization: DPoP <token>` together with a `DPoP` proof header, for
  DPoP-bound tokens. The API accepts these through the defaults of
  `auth0-fastapi-api`.

  DPoP has not yet been tested behind the deployed ingress. The library
  checks the proof against the request URL that the API sees. Behind a proxy
  that terminates TLS, that URL may start with `http://` while the client
  signed `https://`, which would reject the proof. Bearer tokens are not
  affected.

[`POST /api/v2/oil-gas-fields/{id}/suggest`](./API_REFERENCE.md#post-apiv2oil-gas-fieldsidsuggest)
requires both `resource:read` and `service:llm:suggest`. The API uses only
sources the caller is licensed to read. Generating suggestions does not
modify the resource.

The `stitch-llm` service accepts Bearer tokens only.

A request with a missing or malformed `Authorization` header gets a `401`
with a `WWW-Authenticate: Bearer` header. A malformed header has a different
scheme, such as `Basic`, or no token after the scheme.

A request that mixes up the two token types gets a `400` from the library
instead:

- a `DPoP` token sent without its `DPoP` proof header;
- a valid `Bearer` token sent with a `DPoP` proof header.

## Deployment: Azure Container App

### Prerequisites

- Working local Docker environment (verify with `docker compose up --build`)
- Azure CLI installed and logged in (`az login`)
- `ACRPush` role on the target Azure Container Registry
- Existing PostgreSQL database provisioned and initialized (see `deployments/db/README.md`)
- Auth0 tenant and application configured

### Canonical Deployment Values (Example)

Replace these with environment-appropriate values.

```
SUBSCRIPTION=RMI-PROJECT-STITCH-SUB
RESOURCE_GROUP=STITCH-DEV-RG
REGISTRY=testdemostitchacr.azurecr.io
CONTAINER_APP_NAME=stitch-db-demo-02
IMAGE_NAME=stitch-api
VERSION=0.0.2
POSTGRES_HOST=stitch-deploy-test.postgres.database.azure.com
AUTH_ISSUER=https://rmi-spd.us.auth0.com/
AUTH_AUDIENCE=https://stitch-api.local
```

---

### Build and Push Image

Build the API image:

```bash
docker compose build api
```

Find the built image:

```bash
docker image ls
```

Tag and push:

```bash
REGISTRY="testdemostitchacr.azurecr.io"
VERSION="0.0.2"

docker tag <IMAGE_ID> "$REGISTRY/stitch-api:$VERSION"
az acr login -n "$REGISTRY"
docker push "$REGISTRY/stitch-api:$VERSION"
```

---

### Create Container App (Azure Portal)

#### Basics

- Subscription: `RMI-PROJECT-STITCH-SUB`
- Resource Group: `STITCH-DEV-RG`
- Name: `stitch-db-demo-02`
- Optimize for Azure Functions: Unchecked
- Deployment source: Container image
- Container Apps environment: As appropriate

#### Container

- Image: `<REGISTRY>/stitch-api:<VERSION>`
  - *Note on Auth*: This deploy assumes that the ACR has an admin user, as a workaround to developers not having permissions to grant `ACRPull` permissions to new resources.
- Workload Profile: Consumption
- CPU/Memory: 0.25 CPU / 0.5 GiB

Environment Variables:

```
LOG_LEVEL=info
POSTGRES_DB=stitch
POSTGRES_HOST=<POSTGRES_HOST>
POSTGRES_PORT=5432
POSTGRES_USER=stitch_app
POSTGRES_PASSWORD=*****
AUTH_DISABLED=false
AUTH_ISSUER=<AUTH_ISSUER>
AUTH_AUDIENCE=<AUTH_AUDIENCE>
```

To enable AI suggestions, also configure the [Azure OpenAI settings](../CI_DEPLOYMENTS.md#ai-suggestions)
on the API Container App. Store the API key as a secret.

#### Ingress

- Enabled
- Traffic: From anywhere

---

### Verify Deployment State

Get the "Application URL" from the resource overview.

Health check:

```
https://<CONTAINER_APP_URL>/api/v2/health
```

Expected:

```json
{"status":"ok"}
```

Authenticated endpoint test:

```
/api/v2/oil-gas-fields/2
```

Expected (no token):

```json
{"detail":"Missing Authorization header"}
```

These requests check liveness and authentication. Use `GET /api/v2/health/details`
to check database connectivity. Swagger UI and ReDoc are available at
`/api/v2/docs` and `/api/v2/redoc`. Both use `/api/v2/openapi.json`.

---

### Debugging

#### View Logs

Portal → Container App → Log Analytics → Logs → Switch to KQL Mode:

```KQL
ContainerAppConsoleLogs_CL
| project TimeGenerated, RevisionName_s, Stream_s, Log_s
```

#### Add New Revision

Edit container configuration.
Add or update environment variables.
Create revision and wait for rollout.

