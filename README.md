# Team Task & Project Management API

An intermediate-level REST API built with Python, Flask and MongoDB. Users can register, authenticate, create projects, manage tasks, assign work, filter task lists and view dashboard metrics.

## Features

- User registration and login with JWT access tokens
- Secure password hashing (Werkzeug)
- Project CRUD with owner/member access checks
- Task creation, update and deletion
- Task status: `todo`, `in_progress`, `completed`
- Priority: `low`, `medium`, `high`
- Task assignment and optional ISO-8601 due dates
- Filtering, pagination and dashboard aggregation
- MongoDB indexes
- Docker Compose setup and a health endpoint

## Architecture

`HTTP client -> Flask routes -> validation/business rules -> PyMongo -> MongoDB`

The code is split into route modules, configuration and shared utilities. For a larger production system, introduce dedicated service/repository layers and centralized schema validation.

## Run locally

### Option A: Docker Compose

```bash
docker compose up --build
```

API: `http://localhost:5000`

Stop services:

```bash
docker compose down
```

### Option B: Local Python environment

1. Install Python 3.10+ and MongoDB.
2. Create and activate a virtual environment:

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
.venv\\Scripts\\Activate.ps1
```

3. Install dependencies and configure environment:

```bash
pip install -r requirements.txt
cp .env.example .env
```

4. Start MongoDB, then run:

```bash
python run.py
```

## API reference

All request and response bodies use JSON. Protected endpoints require:

`Authorization: Bearer <access_token>`

| Method | Endpoint | Auth | Purpose |
|---|---|---:|---|
| POST | `/api/auth/register` | No | Register user |
| POST | `/api/auth/login` | No | Login and receive JWT |
| GET | `/api/auth/me` | Yes | Current user |
| POST | `/api/projects` | Yes | Create project |
| GET | `/api/projects` | Yes | List accessible projects |
| GET | `/api/projects/{project_id}` | Yes | Get project |
| PATCH | `/api/projects/{project_id}` | Yes | Update owned project |
| DELETE | `/api/projects/{project_id}` | Yes | Delete project and its tasks |
| POST | `/api/projects/{project_id}/tasks` | Yes | Create task |
| GET | `/api/projects/{project_id}/tasks` | Yes | List/filter/paginate tasks |
| PATCH | `/api/tasks/{task_id}` | Yes | Update task |
| DELETE | `/api/tasks/{task_id}` | Yes | Delete task |
| GET | `/api/dashboard` | Yes | Aggregate dashboard counts |
| GET | `/health` | No | API and database health |

## Example workflow

### 1. Register

`POST /api/auth/register`

```json
{
  "name": "Alex Morgan",
  "email": "alex@example.com",
  "password": "StrongPass123"
}
```

### 2. Login

`POST /api/auth/login`

```json
{
  "email": "alex@example.com",
  "password": "StrongPass123"
}
```

Copy `access_token` from the response and send it as a Bearer token.

### 3. Create a project

`POST /api/projects`

```json
{
  "name": "Customer Portal Modernization",
  "description": "Modernize the customer-facing portal"
}
```

### 4. Create a task

`POST /api/projects/{project_id}/tasks`

```json
{
  "title": "Design authentication API",
  "description": "Define login and token flows",
  "priority": "high",
  "due_date": "2026-12-20T18:00:00+05:30"
}
```

### 5. Update task status

`PATCH /api/tasks/{task_id}`

```json
{
  "status": "in_progress"
}
```

### 6. Filter and paginate tasks

`GET /api/projects/{project_id}/tasks?status=in_progress&priority=high&page=1&limit=10`

## MongoDB collections

### users

```json
{
  "_id": "ObjectId",
  "name": "Alex Morgan",
  "email": "alex@example.com",
  "password_hash": "hashed-value",
  "created_at": "ISODate"
}
```

### projects

```json
{
  "_id": "ObjectId",
  "name": "Customer Portal Modernization",
  "description": "Project description",
  "owner_id": "ObjectId",
  "member_ids": ["ObjectId"],
  "created_at": "ISODate",
  "updated_at": "ISODate"
}
```

### tasks

```json
{
  "_id": "ObjectId",
  "project_id": "ObjectId",
  "title": "Design authentication API",
  "description": "Define login and token flows",
  "status": "todo",
  "priority": "high",
  "assignee_id": "ObjectId",
  "created_by": "ObjectId",
  "due_date": "ISODate",
  "created_at": "ISODate",
  "updated_at": "ISODate"
}
```

## Testing

Start MongoDB and run:

```bash
pytest -q
```

The included smoke test checks the health endpoint and uses a separate test database. Add isolated fixtures and tests for authentication, authorization, validation and CRUD before production use.

## Suggested extensions (to make it advanced)

1. Add project member invitation and role-based permissions.
2. Add comments, attachments and task activity history.
3. Add overdue-task notifications using a background worker.
4. Add audit logs and soft deletion.
5. Add Redis caching and rate limiting.
6. Add OpenAPI/Swagger documentation.
7. Add CI/CD with GitHub Actions and deploy to Azure App Service or AKS.

## Production hardening checklist

- Set strong secrets through a secret manager; never use the development defaults.
- Disable Flask debug mode.
- Enforce HTTPS and configure CORS deliberately.
- Validate all payloads with a schema library.
- Add rate limits, token revocation/refresh and stronger authorization rules.
- Add structured logs, monitoring, backups and database access controls.
- Review project membership and task-assignment rules before exposing the API to multiple organizations.
