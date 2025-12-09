import os
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, jsonify
from werkzeug.utils import secure_filename
from auth import auth
import json
import random

# If you are using an AI model (OpenAI, Gemini, etc.), import here:
# from openai import OpenAI
# client = OpenAI()

app = Flask(__name__)
app.secret_key = "supersecretkey123"
app.register_blueprint(auth)

UPLOAD_FOLDER = "static/uploads"
USER_DATA_FOLDER = "user_data"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(USER_DATA_FOLDER, exist_ok=True)


# --------------------------------------------------------
# Helper Functions
# --------------------------------------------------------

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_user_folder():
    """Each user gets their own subfolder."""
    username = session.get("username", "guest")
    folder = os.path.join(UPLOAD_FOLDER, username)
    os.makedirs(folder, exist_ok=True)
    return folder


def get_user_closet(username):
    """Loads closet items for a given user from JSON."""
    path = os.path.join(USER_DATA_FOLDER, f"{username}_closet.json")
    if not os.path.exists(path):
        return []

    with open(path, "r") as f:
        return json.load(f)


def save_user_closet(username, data):
    """Save closet JSON."""
    path = os.path.join(USER_DATA_FOLDER, f"{username}_closet.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=4)


# --------------------------------------------------------
# Routes
# --------------------------------------------------------

@app.before_request
def require_login():
    allowed_pages = ("auth.login", "static")
    if "username" not in session and request.endpoint not in allowed_pages:
        return redirect(url_for("auth.login"))


@app.route("/", methods=["GET"])
def index():
    username = session["username"]
    closet = get_user_closet(username)
    return render_template("index.html", closet=closet)


@app.route("/upload", methods=["POST"])
def upload():
    username = session["username"]
    closet = get_user_closet(username)
    user_folder = get_user_folder()

    file = request.files.get("file")
    item_name = request.form.get("name")

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(user_folder, filename)
        file.save(filepath)

        closet.append({
            "name": item_name,
            "image": f"{username}/{filename}"
        })

        save_user_closet(username, closet)

    return redirect(url_for("index"))


# --------------------------------------------------------
# Outfit Suggestion Endpoint
# --------------------------------------------------------

@app.route("/generate", methods=["POST"])
def generate():
    username = session["username"]
    closet = get_user_closet(username)

    user_prompt = request.form["prompt"]
    gender = request.form["gender"]

    closet_names = [item["name"] for item in closet]

    # ------------------------------
    # 👗 AI Prompt (LLM can be added later)
    # ------------------------------
    # If using AI: uncomment and replace `pass` with API call.

    # prompt_text = f"""
    # You are a stylish personal shopper. Generate 3 outfit ideas using ONLY the items listed below. 
    # Closet: {closet_names}
    # User request: {user_prompt}
    # Gender: {gender}
    # Requirements:
    # - Sound human, friendly, fun, aesthetic
    # - For each outfit: describe vibe, list specific closet items
    # - Include 2 Pinterest search links
    # """

    # response = client.responses.create(
    #     model="gpt-4o-mini",
    #     input=prompt_text
    # )
    # ai_output = response.output_text

    # For MVP: simulate a "Pinterest-style human response"
    ai_output = [
        {
            "title": "Effortlessly Chic",
            "items": random.sample(closet_names, min(3, len(closet_names))),
            "vibe": "Soft, romantic, Pinterest-girl aesthetic",
            "links": [
                f"https://www.pinterest.com/search/pins/?q={user_prompt}%20outfit",
                f"https://www.pinterest.com/search/pins/?q={gender}%20style"
            ]
        },
        {
            "title": "Streetwear Cool",
            "items": random.sample(closet_names, min(3, len(closet_names))),
            "vibe": "Casual, confident, downtown energy",
            "links": [
                f"https://www.pinterest.com/search/pins/?q=streetwear%20{gender}",
                f"https://www.pinterest.com/search/pins/?q={user_prompt}%20aesthetic"
            ]
        },
        {
            "title": "Minimalist Clean Fit",
            "items": random.sample(closet_names, min(3, len(closet_names))),
            "vibe": "Crisp, modern, going-out-but-not-trying-hard",
            "links": [
                f"https://www.pinterest.com/search/pins/?q={gender}%20minimalist%20outfit",
                "https://www.pinterest.com/search/pins/?q=clean%20aesthetic%20outfit"
            ]
        }
    ]

    return jsonify(ai_output)


# --------------------------------------------------------
# Run App
# --------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
