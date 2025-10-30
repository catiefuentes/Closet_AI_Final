# Closet AI

Flask + PostgreSQL app that manages a digital closet and uses an AI assistant to suggest outfits (weather & trend-aware). Deployed on AWS Lightsail with Gunicorn + Nginx.

## Repo Layout
- app/               # Flask app (blueprints, routes, models)
- templates/         # Jinja2 HTML files
- static/            # CSS, images
- db/                # schema.sql, migrations, seed/backup
- .env.example       # sample environment file
- requirements.txt   # Python deps
- run.py             # dev entrypoint
- README.md          # this file

## Local Setup (Mac)
1. Create venv and install:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements.txt

createdb closet_ai || true
psql -d closet_ai -f db/schema.sql
# optional migration:
psql -d closet_ai -f db/migrations/001_add_recommend_log.sql

python run.py

cat > README.md <<'EOF'
# Closet AI
Flask app text...
