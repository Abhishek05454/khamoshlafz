# Khamosh Lafz

A quiet place for words. This monorepo contains a Next.js frontend and a Django REST Framework backend.

## Structure

- `frontend/`: Next.js App Router, TypeScript, and Tailwind CSS
- `backend/`: Django, Django REST Framework, and PostgreSQL configuration

## Requirements

- Node.js 24.21.0 (see `.nvmrc`)
- Python 3.12 or newer
- PostgreSQL 15 or newer

## Frontend

```sh
cd frontend
npm run dev
```

Visit `http://localhost:3000` for the starter page. Run `npm run lint` and `npm run build` for checks.

## Backend

Create and activate a virtual environment from the repository root, then install the backend dependencies:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

Set the environment for the Django process before starting it. Generate a new secret locally; do not commit it:

```sh
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
export DJANGO_DEBUG=True
export DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
export DB_NAME=khamoshlafz
export DB_USER=your_local_postgres_user
export DB_PASSWORD=your_local_postgres_password
export DB_HOST=localhost
export DB_PORT=5432
```

Then run the backend checks and server from `backend/`:

```sh
python manage.py check
python manage.py runserver
```

The custom user model is `accounts.User`. Create the first database migration only after reviewing the model and settings: `python manage.py makemigrations accounts`. No migrations have been created or applied as part of this initialization stage.