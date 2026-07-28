# TikTok Operations Studio Reference

TikTok 运营制作是一个企业内部内容发布接入参考样机。当前为 **Mock TikTok Environment**，未连接真实 TikTok API，不保存真实 TikTok 凭证，不实现真实 OAuth、真实发布、真实订单或 GMV。

## Tech Stack

- Python 3.11
- FastAPI
- Jinja2
- HTMX 本地静态文件
- SQLite
- SQLAlchemy 2.x
- Pydantic 2.x through FastAPI
- pytest

## Install

```bash
/opt/homebrew/bin/python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Initialize

```bash
python -m app.seed
```

Seed is idempotent and creates demo operators, Mock TikTok accounts, shops, products, content assets, publish tasks, performance snapshots, sync runs, and audit logs.

## Run

```bash
uvicorn app.main:app --reload
```

Open:

- App: http://127.0.0.1:8000
- OpenAPI: http://127.0.0.1:8000/docs

## Test

```bash
pytest -q
```

## Routes

Main HTML routes include `/dashboard`, `/generate-image`, `/generate-video`, `/assets`, `/mock-tiktok/authorize`, `/accounts`, `/products`, `/publish`, `/publish-tasks`, `/sync-runs`, `/audit-logs`, and `/data-and-authorization`.

JSON API routes are under `/api/*`. Development-only Mock routes are under `/dev/mock/*` and are registered only when `APP_ENV=development` and `ENABLE_DEV_CONTROLS=true`.

## Important Boundary

The current generated image/video routes create `MOCK_SEED` content assets because the starting directory was empty and had no existing generation module to reuse. This preserves the workflow entry points without pretending that a real generator or real TikTok integration exists.
