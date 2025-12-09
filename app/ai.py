import os
import json
from .utils import thermal_band  # to help make fallback dynamic

# ---------- Classic stylist tip (used by /recommend) ----------
SYSTEM_PROMPT = (
    "You are a helpful personal stylist. "
    "You receive wardrobe items (names + categories), weather, and a user goal. "
    "Give a SHORT, friendly outfit suggestion in 2–4 sentences: "
    "1) explain the weather logic, 2) reference 1–3 item categories (not brand names), "
    "3) include 1 practical styling tip. Keep it concise."
)

def style_tip(description: str, weather: dict, picked_categories: list[str]) -> str:
    """
    Uses OpenAI if key is set; otherwise returns a deterministic tip.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    user = (
        f"Weather: max {weather['t_max']}°F, min {weather['t_min']}°F, precip {weather['precip']}%.\n"
        f"User goal: {description or 'everyday casual'}.\n"
        f"Chosen categories: {', '.join(picked_categories) or 'top, bottom, shoes'}."
    )
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            resp = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "system", "content": SYSTEM_PROMPT},
                          {"role": "user", "content": user}],
                temperature=0.7,
                max_tokens=140,
            )
            return resp.choices[0].message.content.strip()
        except Exception:
            pass

    # Fallback tip (no API)
    band = thermal_band(weather["t_max"])
    tip = {
        "cold": "use thermal layers and consider fleece-lined tights or socks",
        "cool": "layer a cardigan or light jacket you can remove indoors",
        "mild": "focus on breathable layers and a light outer layer if windy",
        "warm": "choose airy fabrics and keep accessories minimal",
    }[band]
    return (
        f"Given the forecast (max {weather['t_max']}°F, {weather['precip']}% precip), "
        f"go with balanced layers and one statement piece. Tip: {tip}."
    )

# ---------- Trend-based recommender (used by /trend-recommend) ----------
TRENDS_SYSTEM = (
    "You are a fashion stylist with awareness of current seasonal trends. "
    "Given city, season, and a style goal, suggest an outfit from the user's wardrobe categories "
    "(top, bottom, dress, outerwear, shoes, bag, accessory). "
    "Also output 4-6 concise trend keywords and 3-6 shopping query strings. "
    "Keep it practical for weather. Respond as compact JSON with keys: "
    "trend_keywords (list[str]), outfit_note (str), shopping_queries (list[str]), image_prompt (str). "
    "image_prompt should be a single sentence suitable for a fashion lookbook image prompt."
)

def _seasonal_keywords(season: str, band: str):
    season = (season or "").lower()
    base = {
        "spring": ["pastel knit", "light trench", "ballet flats", "straight-leg denim"],
        "summer": ["linen", "tank + midi skirt", "retro sneakers", "raffia bag"],
        "fall":   ["trench coat", "espresso brown", "loafers", "ribbed knit"],
        "winter": ["cozy turtleneck", "lug boots", "wool coat", "thermal tights"],
    }.get(season, [])

    if band in ["warm", "mild"]:
        base += ["quiet luxury", "minimal gold jewelry"]
    else:
        base += ["layering", "structured outerwear"]
    return list(dict.fromkeys(base))[:6]

def _queries_for_goal(goal: str, season: str, band: str):
    g = (goal or "").lower()
    q = []
    if "office" in g or "work" in g:
        q += ["tailored trousers women", "structure blazer petite", "loafers leather women"]
    if "date" in g or "night" in g:
        q += ["silk blouse", "midi skirt satin", "kitten heels"]
    if "cozy" in g or "casual" in g:
        q += ["oversized cardigan", "straight-leg jeans", "ballet flats leather"]

    # season/band add-ons
    seas = (season or "").lower()
    if seas == "summer" or band == "warm":
        q += ["linen button-up", "tank bodysuit", "strappy sandals"]
    if seas == "winter" or band == "cold":
        q += ["wool coat", "thermal tights", "lug sole boots"]
    if seas == "fall" or band == "cool":
        q += ["trench coat", "ribbed knit top", "loafers"]

    # de-dupe, cap length
    q = list(dict.fromkeys(q))
    return q[:6] if q else ["straight-leg jeans", "cream ribbed knit", "minimal crossbody bag"]

def trend_recommendation(goal: str, season: str, city: str, picked_categories: list[str], weather: dict) -> dict:
    """
    Returns: { trend_keywords, outfit_note, shopping_queries, image_prompt }
    Uses OpenAI if available; otherwise returns a dynamic fallback based on inputs.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    user = (
        f"City: {city}\n"
        f"Season: {season or 'auto'}\n"
        f"Weather: max {weather['t_max']}°F, min {weather['t_min']}°F, precip {weather['precip']}%.\n"
        f"User goal: {goal or 'everyday chic'}.\n"
        f"Wardrobe categories available: {', '.join(picked_categories) or 'top,bottom,shoes,outerwear,accessory'}.\n"
        "Return compact JSON only."
    )
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            resp = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "system", "content": TRENDS_SYSTEM},
                          {"role": "user", "content": user}],
                temperature=0.8,
                max_tokens=300,
            )
            txt = resp.choices[0].message.content.strip()
            return json.loads(txt)  # may raise -> handled by except
        except Exception:
            pass

    # Dynamic fallback (no API): vary by season, goal keywords, and temperature band
    band = thermal_band(weather["t_max"])
    trends = _seasonal_keywords(season, band)
    queries = _queries_for_goal(goal, season, band)

    vibe = "polished but comfy" if "office" in (goal or "").lower() else "effortlessly chic"
    outer = "a trench" if band in ["cool", "mild"] else ("a wool coat" if band == "cold" else "a light cardigan")
    note = (
        f"For {city} ({band} day: max {weather['t_max']}°F, {weather['precip']}% precip), "
        f"lean {vibe}: mix {trends[0]} with {trends[1] if len(trends)>1 else 'classic basics'}; "
        f"finish with {outer}."
    )
    img_prompt = f"street-style look, {season or 'seasonal'} {vibe}, {trends[0]}, natural daylight, editorial photo"

    return {
        "trend_keywords": trends,
        "outfit_note": note,
        "shopping_queries": queries,
        "image_prompt": img_prompt
    }

# ---------- Optional image generation ----------
def generate_outfit_image(prompt: str) -> str | None:
    """
    If images API available, return a temporary image URL; else None.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not prompt:
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        img = client.images.generate(
            model="gpt-image-1",
            prompt=prompt,
            size="1024x1024",
            n=1,
        )
        return img.data[0].url
    except Exception:
        return None


# ---------- Closet RAG stylist (embeddings-based) ----------

RAG_SYSTEM = (
    "You are a warm, fashion-savvy personal stylist. "
    "You are helping the user build outfits ONLY from the closet items provided. "
    "You will be given (a) a user question and (b) a list of closet items. "
    "Each item has a name, category, color, season, style, fit, and tags. "
    "Respond in 2–4 short paragraphs. "
    "1) Briefly acknowledge the question and vibe. "
    "2) Propose 1–2 complete outfits using specific item names from the list. "
    "3) Explain WHY those choices work (weather, color palette, vibe). "
    "Keep it encouraging, practical, and a bit human — not robotic. "
    "Do not invent items that are not in the list."
)

def _item_to_doc(item: dict) -> str:
    """Turn an item row into a descriptive text snippet for embeddings."""
    parts = [
        item.get("name") or "Unnamed piece",
        f"category: {item.get('category') or 'unknown'}",
    ]
    if item.get("color"):
        parts.append(f"color: {item['color']}")
    if item.get("season"):
        parts.append(f"season: {item['season']}")
    if item.get("style"):
        parts.append(f"style: {item['style']}")
    if item.get("fit"):
        parts.append(f"fit: {item['fit']}")
    if item.get("tags"):
        parts.append(f"tags: {item['tags']}")
    return " | ".join(parts)

def _cosine(a, b) -> float:
    """Simple cosine similarity for 2 vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    num = sum(x * y for x, y in zip(a, b))
    da = sum(x * x for x in a) ** 0.5
    db = sum(y * y for y in b) ** 0.5
    if da == 0 or db == 0:
        return 0.0
    return num / (da * db)

def closet_rag_answer(question: str, gender: str, items: list[dict]) -> tuple[str, list[dict]]:
    """
    RAG-style stylist:
    - Builds text docs from closet items
    - Embeds question + docs with OpenAI embeddings
    - Retrieves top-k items
    - Calls chat model with those items as context

    Returns: (answer_text, used_items_list)
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        # Fallback: no key → just a deterministic non-AI response
        summary_names = ", ".join(it.get("name") for it in items[:6] if it.get("name"))
        msg = (
            f"(No API key set; using simple fallback.) Based on your closet, some go-to pieces are: "
            f"{summary_names or 'your core basics'}. Try mixing a top, bottom, outerwear, and shoes "
            f"that match the vibe: {question or 'everyday casual'}."
        )
        return msg, items[:6]

    from openai import OpenAI
    client = OpenAI(api_key=api_key)

    # 1) Build docs from items
    docs = [_item_to_doc(it) for it in items]

    # 2) Embed docs + question
    emb_docs_resp = client.embeddings.create(
        model="text-embedding-3-small",
        input=docs,
    )
    emb_docs = [d.embedding for d in emb_docs_resp.data]

    emb_q_resp = client.embeddings.create(
        model="text-embedding-3-small",
        input=[question or "outfit ideas"],
    )
    emb_q = emb_q_resp.data[0].embedding

    # 3) Score and take top-k items
    scored = []
    for it, vec in zip(items, emb_docs):
        scored.append((_cosine(emb_q, vec), it))
    scored.sort(key=lambda t: t[0], reverse=True)
    top_k = [it for _, it in scored[:8]]  # take up to 8 most relevant items

    # 4) Build context string
    context_lines = []
    for idx, it in enumerate(top_k, start=1):
        context_lines.append(f"{idx}. " + _item_to_doc(it))
    context = "\n".join(context_lines)

    # 5) Chat completion with RAG context
    user_text = (
        f"User question: {question or 'Help me build outfits.'}\n"
        f"Preferred gender/presentation: {gender or 'unisex'}.\n\n"
        f"Closet items to use (do NOT invent new pieces):\n{context}"
    )

    chat = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": RAG_SYSTEM},
            {"role": "user", "content": user_text},
        ],
        temperature=0.8,
        max_tokens=400,
    )
    answer = chat.choices[0].message.content.strip()

    return answer, top_k
