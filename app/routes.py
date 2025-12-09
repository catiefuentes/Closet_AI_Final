# app/routes.py
import os
import uuid
import json
import random
from collections import defaultdict

from flask import (
    Blueprint, render_template, request, redirect, url_for,
    flash, jsonify, send_from_directory, abort, session
)
from werkzeug.utils import secure_filename
from sqlalchemy import text

from .db import get_engine
from .utils import geocode_city, get_weather_daily, simple_outfit_rules
from .ai import (
    style_tip,
    trend_recommendation,
    generate_outfit_image,
    closet_rag_answer,
)

bp = Blueprint("main", __name__)

# ---------- media setup ----------
PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
MEDIA_DIR = os.path.join(PROJECT_ROOT, "media")
os.makedirs(MEDIA_DIR, exist_ok=True)


@bp.get("/media/<path:filename>")
def media_file(filename: str):
    """Serve uploaded images (we store only the filename in DB)."""
    return send_from_directory(MEDIA_DIR, filename)


# ============================================================
#                     AUTH (SIMPLE LOGIN)
# ============================================================
@bp.route("/login", methods=["GET", "POST"])
def login():
    """
    Simple login: user enters a name, we store it in the session.
    This makes the app multi-user at the session level.
    The wardrobe is shared for now because the DB has no per-user owner column yet.
    """
    if request.method == "POST":
        username = (request.form.get("username") or "").trim() if hasattr(str, "trim") else (request.form.get("username") or "").strip()
        if not username:
            flash("Please enter a username.", "error")
            return redirect(url_for("main.login"))
        session["username"] = username
        flash(f"Logged in as {username}", "success")
        return redirect(url_for("main.index"))
    return render_template("login.html")


@bp.get("/logout")
def logout():
    session.pop("username", None)
    flash("Logged out.", "success")
    return redirect(url_for("main.login"))


@bp.before_app_request
def require_login():
    """
    Require a logged-in user for most pages.
    Allow: login, ping, media files, and static assets.
    """
    endpoint = request.endpoint
    if endpoint is None:
        return

    allowed = {"main.login", "main.ping", "main.media_file", "static"}

    # allow static files
    if endpoint in allowed or endpoint.startswith("static"):
        return

    if "username" not in session:
        return redirect(url_for("main.login"))


# ---------- health ----------
@bp.get("/ping")
def ping():
    return "ok", 200


# ============================================================
#                          HOME
# ============================================================
@bp.get("/")
def index():
    """
    Home page: upload items + show closet grid + AI tools.
    """
    q = (request.args.get("q") or "").lower()
    cat = request.args.get("cat", "")

    eng = get_engine()
    closet_items = []
    with eng.connect() as conn:
        rows = conn.execute(
            text("SELECT * FROM item ORDER BY created_at DESC")
        ).mappings().all()

        for r in rows:
            d = dict(r)
            if q and not (
                q in (d.get("name") or "").lower()
                or q in (d.get("tags") or "").lower()
            ):
                continue
            if cat and cat != "(all)" and d.get("category") != cat:
                continue

            img = conn.execute(
                text(
                    "SELECT file_path FROM item_image "
                    "WHERE item_id=:id ORDER BY id DESC LIMIT 1"
                ),
                {"id": d["id"]},
            ).fetchone()

            if img and img[0]:
                filename = os.path.basename(img[0])  # works for old full paths or filenames
                d["image_url"] = url_for("main.media_file", filename=filename)
            else:
                d["image_url"] = None

            closet_items.append(d)

    return render_template("index.html", closet=closet_items, q=q, cat=cat)


# ============================================================
#                        HELPERS
# ============================================================
def save_log(kind: str, payload: dict) -> int:
    """
    Insert a log row and return its id.
    JSON-safe conversion for JSONB columns.
    """
    eng = get_engine()
    with eng.begin() as conn:
        row = conn.execute(
            text("""
                INSERT INTO recommend_log
                (kind, city, season, goal, weather, picked_categories, outfit, rationale,
                 assistant_note, trend_keywords, shopping, image_url)
                VALUES
                (:kind, :city, :season, :goal, :weather, :picked_categories, :outfit, :rationale,
                 :assistant_note, :trend_keywords, :shopping, :image_url)
                RETURNING id
            """),
            dict(
                kind=kind,
                city=payload.get("city"),
                season=payload.get("season"),
                goal=payload.get("goal"),
                weather=json.dumps(payload.get("weather")) if payload.get("weather") else None,
                picked_categories=json.dumps(payload.get("picked_categories")) if payload.get("picked_categories") else None,
                outfit=json.dumps(payload.get("outfit")) if payload.get("outfit") else None,
                rationale=payload.get("rationale"),
                assistant_note=payload.get("assistant_note"),
                trend_keywords=json.dumps(payload.get("trend_keywords")) if payload.get("trend_keywords") else None,
                shopping=json.dumps(payload.get("shopping")) if payload.get("shopping") else None,
                image_url=payload.get("image_url"),
            ),
        ).fetchone()
        return row[0]


# ============================================================
#                     ADD ITEM (UPLOAD)
# ============================================================
@bp.post("/add-item")
def add_item():
    """Save a new closet item + its uploaded image."""
    name = request.form.get("name")
    category = request.form.get("category")
    color = request.form.get("color")
    season = request.form.get("season")
    warmth = request.form.get("warmth") or 0
    style = request.form.get("style")
    fit = request.form.get("fit")
    tags = request.form.get("tags")
    photo = request.files.get("photo")

    if not (name and category and photo):
        flash("Name, category, and photo are required.", "error")
        return redirect(url_for("main.index"))

    # Save image file into media/ and store only filename in DB
    filename = secure_filename(f"{uuid.uuid4().hex}.jpg")
    fpath = os.path.join(MEDIA_DIR, filename)
    photo.save(fpath)

    eng = get_engine()
    with eng.begin() as conn:
        row = conn.execute(
            text("""
                INSERT INTO item(name, category, color, season, warmth, style, fit, tags)
                VALUES (:name,:category,:color,:season,:warmth,:style,:fit,:tags)
                RETURNING id
            """),
            dict(
                name=name, category=category, color=color, season=season,
                warmth=warmth, style=style, fit=fit, tags=tags
            ),
        ).fetchone()
        item_id = row[0]

        conn.execute(
            text("INSERT INTO item_image(item_id, file_path) VALUES (:iid,:fp)"),
            dict(iid=item_id, fp=filename),
        )

    flash("Saved item!", "success")
    return redirect(url_for("main.index"))


# ============================================================
#                        CLOSET VIEW
# ============================================================
@bp.get("/closet")
def closet():
    """List closet items with optional filters."""
    q = (request.args.get("q") or "").lower()
    cat = request.args.get("cat", "")

    eng = get_engine()
    items = []
    with eng.connect() as conn:
        rows = conn.execute(
            text("SELECT * FROM item ORDER BY created_at DESC")
        ).mappings().all()

        for r in rows:
            d = dict(r)
            if q and not (
                q in (d.get("name") or "").lower()
                or q in (d.get("tags") or "").lower()
            ):
                continue
            if cat and cat != "(all)" and d.get("category") != cat:
                continue

            img = conn.execute(
                text(
                    "SELECT file_path FROM item_image "
                    "WHERE item_id=:id ORDER BY id DESC LIMIT 1"
                ),
                {"id": d["id"]},
            ).fetchone()

            if img and img[0]:
                filename = os.path.basename(img[0])
                d["image_url"] = url_for("main.media_file", filename=filename)
            else:
                d["image_url"] = None

            items.append(d)

    return render_template("closet.html", items=items, q=q, cat=cat)


# ============================================================
#                  OUTFIT GENERATOR (CLOSET)
# ============================================================
@bp.post("/generate")
def generate():
    """
    Generates 3 outfit ideas using items from the closet.
    Each outfit includes specific items (with image URLs) and Pinterest links.
    """
    try:
        user_prompt = (request.form.get("prompt") or "").strip()
        gender = (request.form.get("gender") or "unisex").strip().lower()

        eng = get_engine()
        with eng.connect() as conn:
            # Pull items + their latest image
            rows = conn.execute(text("""
                SELECT i.id,
                       i.name,
                       i.category,
                       i.color,
                       i.season,
                       i.style,
                       i.fit,
                       ii.file_path
                FROM item i
                LEFT JOIN LATERAL (
                    SELECT file_path
                    FROM item_image
                    WHERE item_id = i.id
                    ORDER BY id DESC
                    LIMIT 1
                ) ii ON TRUE
                ORDER BY i.created_at DESC
            """)).mappings().all()

        items = []
        for r in rows:
            d = dict(r)
            filename = d.get("file_path")
            image_url = (
                url_for("main.media_file", filename=os.path.basename(filename))
                if filename else None
            )
            items.append({
                "id": d["id"],
                "name": d["name"],
                "category": d["category"],
                "color": d["color"],
                "season": d["season"],
                "style": d["style"],
                "fit": d["fit"],
                "image_url": image_url,
            })

        if not items:
            return jsonify({
                "error": "No items in closet yet – add a few pieces first."
            }), 200

        # Group by category for smarter outfits
        by_cat = defaultdict(list)
        for it in items:
            cat = (it["category"] or "").lower()
            by_cat[cat].append(it)

        def pick(cat):
            cat = (cat or "").lower()
            if by_cat[cat]:
                return random.choice(by_cat[cat])
            return None

        def build_outfit(title: str, vibe: str):
            pieces = []

            # If we have a dress, sometimes use it as the core piece
            dress = pick("dress")
            top = pick("top")
            bottom = pick("bottom")

            if dress and (not top or not bottom or random.random() < 0.5):
                pieces.append(dress)
            else:
                if top:
                    pieces.append(top)
                if bottom:
                    pieces.append(bottom)

            outer = pick("outerwear")
            shoes = pick("shoes")
            bag = pick("bag") or pick("accessory")

            for extra in [outer, shoes, bag]:
                if extra and extra not in pieces:
                    pieces.append(extra)

            # If somehow fewer than 2 pieces, pad with random items
            if len(pieces) < 2:
                remaining = [it for it in items if it not in pieces]
                random.shuffle(remaining)
                for it in remaining[: 2 - len(pieces)]:
                    pieces.append(it)

            cat_names = sorted({p["category"] for p in pieces if p.get("category")})
            piece_names = [p["name"] for p in pieces if p.get("name")]

            if piece_names:
                if len(piece_names) == 1:
                    lineup = piece_names[0]
                else:
                    lineup = ", ".join(piece_names[:-1]) + " and " + piece_names[-1]
            else:
                lineup = "a few of your closet staples"

            desc = (
                f"For a {user_prompt or 'chill'} vibe, this look pulls directly from your closet: "
                f"{lineup}. It mixes your {', '.join(cat_names) or 'pieces'} "
                f"into an outfit that feels {vibe} but still wearable."
            )

            links = [
                f"https://www.pinterest.com/search/pins/?q={user_prompt.replace(' ', '%20')}%20{gender}",
                f"https://www.pinterest.com/search/pins/?q={vibe.replace(' ', '%20')}%20outfit%20{gender}",
            ]

            return {
                "title": title,
                "vibe": vibe,
                "description": desc,
                "pieces": pieces,
                "links": links,
            }

        outfits = [
            build_outfit("Effortlessly Chic", "soft and polished"),
            build_outfit("Streetwear Cool", "casual and a little edgy"),
            build_outfit("Minimal Clean Fit", "simple, neutral, and put-together"),
        ]

        return jsonify(outfits), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ============================================================
#            WEATHER-BASED CONVERSATIONAL ASSISTANT
# ============================================================
@bp.post("/recommend")
def recommend():
    """
    Conversational outfit assistant with weather + narrative.
    """
    try:
        city = (request.form.get("city") or "Buffalo, NY").strip()
        goal = (request.form.get("desc") or "").strip()

        lat, lon, display = geocode_city(city)
        weather = get_weather_daily(lat, lon)

        eng = get_engine()
        with eng.connect() as conn:
            rows = conn.execute(text("SELECT * FROM item")).mappings().all()

        outfit, rationale = simple_outfit_rules(rows, weather["t_max"], weather["precip"])

        def summarize(row):
            if not row:
                return None
            d = dict(row)
            keep = ["id", "name", "category", "color", "season", "warmth", "style", "fit", "tags"]
            return {k: d.get(k) for k in keep}

        outfit_clean = {k: summarize(v) for k, v in outfit.items() if v}
        picked_categories = list(outfit_clean.keys())

        narrative = style_tip(goal or f"style for {display}", weather, picked_categories)

        log_payload = {
            "city": display,
            "season": None,
            "goal": goal,
            "weather": weather,
            "picked_categories": picked_categories,
            "outfit": outfit_clean,
            "rationale": rationale,
            "assistant_note": narrative,
            "trend_keywords": None,
            "shopping": None,
            "image_url": None,
        }
        log_id = save_log("weather", log_payload)

        return jsonify({
            "ok": True,
            "log_id": log_id,
            "city": display,
            "weather": weather,
            "outfit": outfit_clean,
            "picked_categories": picked_categories,
            "rationale": rationale,
            "assistant_note": narrative,
        }), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)}), 200


# ============================================================
#              TREND-BASED /trend-recommend
# ============================================================
@bp.post("/trend-recommend")
def trend_recommend():
    """
    Trend-aware recommendation with logging & optional image.
    """
    try:
        city = (request.form.get("city") or "Buffalo, NY").strip()
        season = (request.form.get("season") or "").strip()
        goal = (request.form.get("goal") or "").strip()

        lat, lon, display = geocode_city(city)
        weather = get_weather_daily(lat, lon)

        eng = get_engine()
        with eng.connect() as conn:
            rows = conn.execute(text("SELECT DISTINCT category FROM item")).all()

        have_cats = [r[0] for r in rows if r and r[0]]

        rec = trend_recommendation(goal, season, display, have_cats, weather)

        def shop_link(query: str, site: str) -> str:
            from urllib.parse import quote_plus
            q = quote_plus(f"{query} site:{site}")
            return f"https://www.google.com/search?tbm=shop&q={q}"

        retailers = {
            "Amazon": "amazon.com",
            "Macy's": "macys.com",
            "Kohl's": "kohls.com",
            "H&M": "hm.com"
        }

        shopping = []
        for q in rec.get("shopping_queries", []):
            shopping.append({
                "query": q,
                "links": {name: shop_link(q, domain) for name, domain in retailers.items()}
            })

        img_url = generate_outfit_image(rec.get("image_prompt", "")) if rec.get("image_prompt") else None

        log_payload = {
            "city": display,
            "season": season,
            "goal": goal,
            "weather": weather,
            "picked_categories": have_cats,
            "outfit": None,
            "rationale": None,
            "assistant_note": rec.get("outfit_note", ""),
            "trend_keywords": rec.get("trend_keywords", []),
            "shopping": shopping,
            "image_url": img_url,
        }
        log_id = save_log("trend", log_payload)

        return jsonify({
            "ok": True,
            "log_id": log_id,
            "city": display,
            "weather": weather,
            "trend_keywords": rec.get("trend_keywords", []),
            "outfit_note": rec.get("outfit_note", ""),
            "shopping": shopping,
            "image_url": img_url
        }), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)}), 200


# ============================================================
#              CLOSET RAG STYLIST /closet-rag
# ============================================================
@bp.post("/closet-rag")
def closet_rag():
    """
    RAG-based stylist that answers a free-form question about your closet
    by retrieving the most relevant items via embeddings.
    """
    try:
        question = (request.form.get("question") or "").strip()
        gender = (request.form.get("gender") or "unisex").strip().lower()

        if not question:
            return jsonify({"ok": False, "error": "Please enter a question."}), 200

        eng = get_engine()
        with eng.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT id, name, category, color, season, style, fit, tags
                    FROM item
                    ORDER BY created_at DESC
                """)
            ).mappings().all()

        items = [dict(r) for r in rows]
        if not items:
            return jsonify({
                "ok": False,
                "error": "Your closet is empty. Add a few items first."
            }), 200

        answer, used_items = closet_rag_answer(question, gender, items)

        # Optional: log this as a 'rag' interaction
        try:
            log_payload = {
                "city": None,
                "season": None,
                "goal": question,
                "weather": None,
                "picked_categories": [it.get("category") for it in used_items if it.get("category")],
                "outfit": None,
                "rationale": None,
                "assistant_note": answer,
                "trend_keywords": None,
                "shopping": None,
                "image_url": None,
            }
            log_id = save_log("rag", log_payload)
        except Exception:
            log_id = None

        ui_items = [
            {
                "id": it.get("id"),
                "name": it.get("name"),
                "category": it.get("category"),
                "color": it.get("color"),
            }
            for it in used_items
        ]

        return jsonify({
            "ok": True,
            "log_id": log_id,
            "answer": answer,
            "items": ui_items,
        }), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)[:500]}), 200


# ============================================================
#                          HISTORY
# ============================================================
@bp.get("/history")
def history():
    """Paginated list of prior recommendations."""
    page = max(int(request.args.get("page", 1)), 1)
    per_page = 10
    offset = (page - 1) * per_page

    eng = get_engine()
    with eng.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT id, kind, city, season, goal, created_at
                FROM recommend_log
                ORDER BY created_at DESC
                LIMIT :limit OFFSET :offset
            """),
            {"limit": per_page, "offset": offset}
        ).mappings().all()

        total = conn.execute(text("SELECT count(*) FROM recommend_log")).scalar()

    has_next = offset + per_page < total
    has_prev = page > 1
    return render_template("history.html", rows=rows, page=page, has_next=has_next, has_prev=has_prev)


@bp.get("/history/<int:log_id>")
def history_detail(log_id: int):
    eng = get_engine()
    with eng.connect() as conn:
        r = conn.execute(
            text("SELECT * FROM recommend_log WHERE id=:id"),
            {"id": log_id}
        ).mappings().first()
    if not r:
        abort(404)

    def pretty(val):
        if val is None:
            return None
        try:
            return json.dumps(val, indent=2, ensure_ascii=False)
        except TypeError:
            try:
                return json.dumps(json.loads(val), indent=2, ensure_ascii=False)
            except Exception:
                return str(val)

    ctx = dict(r)
    for key in ["weather", "picked_categories", "outfit", "trend_keywords", "shopping"]:
        ctx[key] = pretty(ctx.get(key))

    return render_template("history_detail.html", r=ctx)


# ============================================================
#                          WISHLIST
# ============================================================
@bp.get("/wishlist")
def wishlist():
    eng = get_engine()
    with eng.connect() as conn:
        wishes = conn.execute(
            text("SELECT * FROM wish_item ORDER BY created_at DESC")
        ).mappings().all()
    return render_template("wishlist.html", wishes=wishes)


@bp.post("/wishlist/add")
def wishlist_add():
    title = request.form.get("title")
    vendor = request.form.get("vendor")
    best_url = request.form.get("best_url")
    image_url = request.form.get("image_url")
    attrs = request.form.get("attrs")

    if not (title and best_url):
        flash("Title and Best URL are required.", "error")
        return redirect(url_for("main.wishlist"))

    eng = get_engine()
    with eng.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO wish_item(title, attrs, best_url, vendor, image_url) "
                "VALUES (:t,:a,:u,:v,:i)"
            ),
            dict(t=title, a=attrs, u=best_url, v=vendor, i=image_url),
        )

    flash("Saved to Wish List!", "success")
    return redirect(url_for("main.wishlist"))
