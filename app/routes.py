# app/routes.py
import os
import uuid
import json
from flask import (
    Blueprint, render_template, request, redirect, url_for,
    flash, jsonify, send_from_directory, abort
)
from werkzeug.utils import secure_filename
from sqlalchemy import text

from .db import get_engine
from .utils import geocode_city, get_weather_daily, simple_outfit_rules
from .ai import style_tip, trend_recommendation, generate_outfit_image

bp = Blueprint("main", __name__)

# ---------- media setup & serving ----------
PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
MEDIA_DIR = os.path.join(PROJECT_ROOT, "media")
os.makedirs(MEDIA_DIR, exist_ok=True)

@bp.get("/media/<path:filename>")
def media_file(filename: str):
    """Serve uploaded images."""
    return send_from_directory(MEDIA_DIR, filename)

# ---------- health ----------
@bp.get("/ping")
def ping():
    return "ok", 200

# ---------- home ----------
@bp.get("/")
def index():
    return render_template("index.html")

# ---------- helpers ----------
def save_log(kind: str, payload: dict) -> int:
    """
    Insert a log row and return its id.
    Only JSON-serializable values go into JSONB columns.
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
                weather=json.dumps(payload.get("weather")) if payload.get("weather") is not None else None,
                picked_categories=json.dumps(payload.get("picked_categories")) if payload.get("picked_categories") is not None else None,
                outfit=json.dumps(payload.get("outfit")) if payload.get("outfit") is not None else None,
                rationale=payload.get("rationale"),
                assistant_note=payload.get("assistant_note"),
                trend_keywords=json.dumps(payload.get("trend_keywords")) if payload.get("trend_keywords") is not None else None,
                shopping=json.dumps(payload.get("shopping")) if payload.get("shopping") is not None else None,
                image_url=payload.get("image_url"),
            ),
        ).fetchone()
        return row[0]

# ---------- add item ----------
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
            dict(iid=item_id, fp=fpath),
        )

    flash("Saved item!", "success")
    return redirect(url_for("main.closet"))

# ---------- closet ----------
@bp.get("/closet")
def closet():
    """List closet items."""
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
                fname = os.path.basename(img[0])
                d["image_url"] = url_for("main.media_file", filename=fname)
            else:
                d["image_url"] = None

            items.append(d)

    return render_template("closet.html", items=items, q=q, cat=cat)

# ---------- weather-based recommend ----------
@bp.post("/recommend")
def recommend():
    """
    Conversational outfit assistant.
    Returns safe JSON (no RowMappings) and logs the request/response.
    """
    try:
        city = (request.form.get("city") or "Buffalo, NY").strip()
        goal = (request.form.get("desc") or "").strip()

        # 1) city -> lat/lon
        lat, lon, display = geocode_city(city)

        # 2) weather
        weather = get_weather_daily(lat, lon)

        # 3) fetch items
        eng = get_engine()
        with eng.connect() as conn:
            rows = conn.execute(text("SELECT * FROM item")).mappings().all()

        # 4) pick outfit
        outfit, rationale = simple_outfit_rules(rows, weather["t_max"], weather["precip"])

        # 5) make it JSON-safe
        def summarize(row):
            if not row:
                return None
            d = dict(row)
            keep = ["id", "name", "category", "color", "season", "warmth", "style", "fit", "tags"]
            return {k: d.get(k) for k in keep}

        outfit_clean = {k: summarize(v) for k, v in outfit.items() if v}
        picked_categories = list(outfit_clean.keys())

        # 6) assistant response
        narrative = style_tip(goal or f"style for {display}", weather, picked_categories)

        # 7) log
        log_payload = {
            "city": display, "season": None, "goal": goal,
            "weather": weather,
            "picked_categories": picked_categories,
            "outfit": outfit_clean,
            "rationale": rationale,
            "assistant_note": narrative,
            "trend_keywords": None, "shopping": None, "image_url": None,
        }
        log_id = save_log("weather", log_payload)

        # 8) response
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
        return jsonify({
            "ok": False,
            "error": str(e)[:500]
        }), 200

# ---------- trend-aware recommend ----------
@bp.post("/trend-recommend")
def trend_recommend():
    """
    Trend-aware recommendation with logging.
    """
    try:
        city = (request.form.get("city") or "Buffalo, NY").strip()
        season = (request.form.get("season") or "").strip()
        goal = (request.form.get("goal") or "").strip()

        # Geocode + weather
        lat, lon, display = geocode_city(city)
        weather = get_weather_daily(lat, lon)

        # What categories do we have?
        eng = get_engine()
        with eng.connect() as conn:
            rows = conn.execute(text("SELECT DISTINCT category FROM item")).all()
        have_cats = [r[0] for r in rows if r and r[0]]

        rec = trend_recommendation(goal, season, display, have_cats, weather)

        # Build retailer links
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

        # Optional image
        img_url = generate_outfit_image(rec.get("image_prompt", "")) if rec.get("image_prompt") else None

        # log
        log_payload = {
            "city": display, "season": season, "goal": goal,
            "weather": weather,
            "picked_categories": have_cats,
            "outfit": None, "rationale": None,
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
        return jsonify({"ok": False, "error": str(e)[:500]}), 200

# ---------- history (list + detail) ----------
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
    # Convert JSONB to pretty-printed JSON strings for the template
    def pretty(val):
        if val is None: return None
        try: return json.dumps(val, indent=2, ensure_ascii=False)
        except TypeError:
            try: return json.dumps(json.loads(val), indent=2, ensure_ascii=False)
            except Exception: return str(val)
    ctx = dict(r)
    for key in ["weather","picked_categories","outfit","trend_keywords","shopping"]:
        ctx[key] = pretty(ctx.get(key))
    return render_template("history_detail.html", r=ctx)

# ---------- wishlist ----------
@bp.get("/wishlist")
def wishlist():
    """Display wishlist items."""
    eng = get_engine()
    with eng.connect() as conn:
        wishes = conn.execute(
            text("SELECT * FROM wish_item ORDER BY created_at DESC")
        ).mappings().all()
    return render_template("wishlist.html", wishes=wishes)

@bp.post("/wishlist/add")
def wishlist_add():
    """Add a wishlist item."""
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
