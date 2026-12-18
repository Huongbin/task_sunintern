# TaskSunIntern

FastAPI project cho quản lý người dùng và task, sử dụng SQLAlchemy async, SQLite/Alembic, JWT và Redis cache.

## Kiến trúc

- API: FastAPI + Pydantic
- Database: SQLite + SQLAlchemy async
- Migration: Alembic
- Authentication: JWT access/refresh token + bcrypt
- Authorization: admin/user và task ownership
- Cache: Redis với fallback khi Redis không khả dụng
- Deployment: Docker + Docker Compose

## Chạy local

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m alembic upgrade head
uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/v1/health

Cấu hình có thể được ghi đè bằng biến môi trường hoặc `.env`. Trước production bắt buộc thay `JWT_SECRET` bằng chuỗi bí mật dài và ngẫu nhiên.

## API chính

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `GET /api/v1/auth/me`
- `GET /api/v1/tasks`
- `POST /api/v1/tasks`
- `GET /api/v1/tasks/{task_id}`
- `PUT /api/v1/tasks/{task_id}`
- `DELETE /api/v1/tasks/{task_id}`

Task hỗ trợ partial update; có thể cập nhật `title`, `description` hoặc `completed`.

## Test và chất lượng

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m ruff check .
```

## Docker

```powershell
docker compose up --build -d
```

Docker Compose khởi động API và Redis; Alembic migration chạy tự động trước khi API khởi động.

- API: http://127.0.0.1:8080/api/v1/
- Swagger: http://127.0.0.1:8080/docs
- Health: http://127.0.0.1:8080/api/v1/health
