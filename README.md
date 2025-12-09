# **Closet AI – AI Stylist with RAG, PostgreSQL, and Flask**
*A full-stack AI-powered wardrobe assistant built for the DSA 587 Final Project.*

---

## 🌟 Overview
Closet AI is a personalized AI stylist that helps users:

- Upload and organize clothing items with images  
- Generate outfits **based on their real closet inventory**  
- Get **trend-aware suggestions** using live weather + AI  
- Use **RAG (Retrieval-Augmented Generation)** to ground answers in their actual wardrobe  
- Store user interactions, items, and recommendations in PostgreSQL  
- Run on Flask with a simple HTML/CSS frontend  
- Deploy on **AWS Lightsail**

This demonstrates a full AI workflow:  
**User → Flask → AI Model → RAG Retrieval → Database → Output → Browsable History**

---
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



## 🚀 Features

### **✔ Upload Closet Items**
Users can add clothing with:
- Name  
- Category (top, bottom, outerwear, shoes, etc.)  
- Optional attributes (color, season, tags)  
- Uploaded images stored in the `media/` folder  
- Data saved to PostgreSQL (`item` & `item_image` tables)

---

### **✔ AI Outfit Assistant**
Based on:
- City  
- Weather  
- Occasion or vibe  

The app generates:
- Outfit recommendations  
- Weather-based logic  
- Trend styling notes  
- Keyword trends  
- Shopping links  
- Optional AI-generated images

---

### **✔ RAG Stylist (NEW)**
Ask:
> “What should I wear for a coffee date?”

The system:
1. Embeds your closet items  
2. Embeds your question  
3. Retrieves the top similar pieces  
4. Generates an outfit using *your actual clothing*

---

### **✔ Multiuser Sessions**
Simple login creates isolated sessions (users do not share closets).

---

### **✔ History Tracking**
All AI interactions are logged to PostgreSQL for reproducibility.

---

### **✔ Deployed on AWS Lightsail**
App deployed using:
- Ubuntu instance  
- Git + Python virtual environment  
- PostgreSQL  
- Gunicorn  
- Exposed port  

---

## 🧠 Architecture

User → Browser → HTML/CSS → Flask Routes
→ PostgreSQL (items + logs)
→ AI Module (ChatCompletion + Embeddings)
→ RAG Retrieval
→ Final Response → User

### **Key Directories**
app/
ai.py # AI model calls + RAG
routes.py # Flask routes
db.py # Database connection
templates/ # HTML pages
static/ # CSS + JS
db/
schema.sql # Database schema
media/
*.jpg clothing images

---

## 🗄 Database Schema

### **`item` Table**
| Column | Type | Notes |
|--------|------|-------|
| id | serial PK | Unique |
| name | text | Item name |
| category | text | top/bottom/etc |
| color | text | optional |
| season | text | optional |
| tags | text | searchable keywords |
| created_at | timestamp | auto |

### **`item_image` Table**
Stores file paths of uploaded clothing photos.

### **`recommend_log` Table**
Stores AI outputs, weather, RAG items, timestamps, etc.

---

## 🤖 AI & RAG

### **Models Used**
- `openai.ChatCompletion` for stylist narrative  
- `openai.Embedding` for RAG  
- `openai.Image` for optional outfit illustration  

### **RAG Workflow**
1. Convert each item (name + tags + category) to an embedding  
2. Store embeddings in memory or DB  
3. Convert user prompt to an embedding  
4. Compute cosine similarity  
5. Retrieve closest items  
6. Pass items into an AI prompt for grounded styling advice  

This ensures **answers are based on the user’s real closet**, not hallucinated items.

---

## 🌐 Deployment (Lightsail)

Deployment steps executed:

1. Created Lightsail Ubuntu instance  
2. Installed Python, Git, PostgreSQL  
3. Cloned repository into server  
4. Created and activated Python virtual environment  
5. Installed dependencies via `requirements.txt`  
6. Imported schema via `schema.sql`  
7. Set environment variables in `.env`  
8. Ran app with Gunicorn on port (`5001` or `5012`)  
9. Opened port via Lightsail firewall  

Live application URL pattern:

http://YOUR-LIGHTSAIL-IP:5001

---

## 🧪 Run Locally

```bash
git clone https://github.com/catiefuentes/Closet_AI_Final.git
cd Closet_AI_Final

python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt

cp .env.example .env  # add API keys + DB URL

flask run
