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
- Manager chatbot that answers questions such as "What are my team members doing?"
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
| POST | `/api/chatbot/ask` | Yes | Ask a question about team tasks |
| GET | `/chat` | No | Browser chat page for the chatbot |
| GET | `/health` | No | API and database health |

## Example workflow

### 1. Register

`POST /api/auth/register`

```json
{
  "name": "Pradeep",
  "email": "goggipradeep5@gmail.com",
  "password": "Pradeep@000"
}
```

### 2. Login

`POST /api/auth/login`

```json
{
  "email": "goggipradeep5@gmail.com",
  "password": "Pradeep@000"
}
```

Copy `access_token` from the response and send it as a Bearer token.

### 3. Create a project

`POST /api/projects`

```json
{
  "name": "Pradeep Task Manager Project",
  "description": "Task management project created by Pradeep"
}
```

### 4. Create a task

`POST /api/projects/{project_id}/tasks`

```json
{
  "title": "Pradeep Task",
  "description": "Task details by Pradeep",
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

### 7. Ask the chatbot

```http
POST /api/chatbot/ask
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "message": "What are my team members doing?"
}
```

The chatbot is rule-based and uses only the projects the signed-in user belongs to. No external AI service is needed. It returns `message`, `intent`, a readable `answer`, and structured `data`. An optional `project_id` limits the answer to one project.

A browser chat page is also available at `http://localhost:5000/chat`. Log in or create an account there, then ask questions or click a suggestion.

Example questions:

- `What are my team members doing?`
- `What is <member name> working on?`
- `Show overdue tasks`
- `Show high priority tasks`
- `Which tasks are completed?`
- `Give me a progress summary`
- `What are my tasks?`
- `help`

## MongoDB collections

### users

```json
{
  "_id": "ObjectId",
  "name": "Pradeep",
  "email": "goggipradeep5@gmail.com",
  "password_hash": "hashed-value",
  "created_at": "ISODate"
}
```

### projects

```json
{
  "_id": "ObjectId",
  "name": "Pradeep Task Manager Project",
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
  "title": "Pradeep Task",
  "description": "Task details by Pradeep",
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

The test suite covers authentication, projects, tasks, the dashboard, the chatbot, validation and utilities. Each test uses its own temporary database.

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
