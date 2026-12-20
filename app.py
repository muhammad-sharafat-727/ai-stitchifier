"""
AI Stitchifier - AI-powered fashion e-commerce MVP.

Flow: pick/upload an unstitched fabric -> see the Angrakha frock template ->
AI stitches the fabric onto the dress -> before/after + stylist advice.

Run locally:  streamlit run app.py
Deploy:       Streamlit Community Cloud (set GEMINI_API_KEY in Secrets)
"""

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from utils import (
    get_stylist_advice,
    image_to_bytes,
    load_image,
    transform_with_gemini,
    transform_with_huggingface,
)

load_dotenv()

BASE_DIR = Path(__file__).parent
FABRIC_DIR = BASE_DIR / "assets" / "fabrics"
TEMPLATE_DIR = BASE_DIR / "assets" / "templates"

# Add more dress designs here later: {"Display name": "template_file.png"}
DRESS_TEMPLATES = {
    "Classic Angrakha Frock": "angrakha_template.png",
    "Straight Kurti": "kurti_template.png",
    "Long Maxi Dress": "maxi_template.png",
}

SAMPLE_FABRICS = {
    "Maroon & Gold": ("maroon_gold.jpg", "Block Print · Festive"),
    "Emerald Floral": ("emerald_floral.jpg", "Chiffon · Summer"),
    "Mustard Ajrak": ("mustard_ajrak.jpg", "Cotton · Traditional"),
    "Royal Blue": ("royal_blue.jpg", "Chiffon · Embroidered"),
    "Peach Rose": ("peach_rose.jpg", "Lawn · Floral"),
}

PREVIEW_DIR = BASE_DIR / "assets" / "previews"
DESIGN_SLUGS = {
    "Classic Angrakha Frock": "angrakha",
    "Straight Kurti": "kurti",
    "Long Maxi Dress": "maxi",
}


def load_demo_preview(fabric_name, design_name):
    """Cached AI preview for a fabric+design (Demo Mode, no API needed)."""
    import time

    fabric_slug = SAMPLE_FABRICS[fabric_name][0].rsplit(".", 1)[0]
    path = PREVIEW_DIR / f"{fabric_slug}_{DESIGN_SLUGS[design_name]}.jpg"
    if not path.exists():
        return None, (
            "Demo preview for this combination is not cached yet. "
            "Please try another fabric/design, or use the Gemini engine."
        )
    time.sleep(1.2)  # short realistic wait instead of 25s
    return load_image(path, max_side=2048), None


DEMO_STYLIST_ADVICE = {
    "Maroon & Gold": """### Neckline & Sleeves
Outline the neckline with narrow dull-gold tissue piping and add small brass potli buttons. Finish sleeve cuffs with delicate gota-kinari matching the gold print.

### Trouser
Pair with straight trousers in deep maroon, or a gold-tissue sharara for festive occasions.

### Dupatta
A maroon chiffon dupatta with a gold border completes the look; drape it over one shoulder for elegance.""",
    "Emerald Floral": """### Neckline & Sleeves
Add soft pink lace along the neckline to echo the floral print, with pearl buttons. Keep sleeves light with a narrow lace edge.

### Trouser
Straight trousers in emerald green or soft pink both work; pink gives a fresher summer contrast.

### Dupatta
A light pink chiffon dupatta with small floral motifs ties the whole outfit together.""",
    "Mustard Ajrak": """### Neckline & Sleeves
Teal piping on the neckline brings out the ajrak geometry. Add wooden buttons for a traditional touch.

### Trouser
Straight trousers in teal blue balance the warm mustard base beautifully.

### Dupatta
A teal ajrak-print dupatta is the classic pairing; drape it traditionally over both shoulders.""",
    "Royal Blue": """### Neckline & Sleeves
Silver gota lace on the neckline matches the silver embroidery. Finish cuffs with a thin silver border.

### Trouser
Straight trousers in royal blue, or silver-grey for an evening look.

### Dupatta
A royal blue chiffon dupatta with silver sequin spray adds festive sparkle.""",
    "Peach Rose": """### Neckline & Sleeves
Delicate red lace or crochet edging on the neckline complements the rose print. Keep sleeves soft and simple.

### Trouser
Straight trousers in soft peach or cream keep the look light and graceful.

### Dupatta
A peach chiffon dupatta with a red printed border completes this romantic outfit.""",
}

# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="AI Stitchifier — See It Stitched Before You Buy",
    page_icon="🧵",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Boutique theme: deep plum + rose gold, serif display type, soft cards
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;700;800&family=Poppins:wght@300;400;500;600;700&display=swap');

      html, body, [class*="css"] { font-family: 'Poppins', sans-serif; }
      .stApp, [data-testid="stMarkdownContainer"] p,
      [data-testid="stMarkdownContainer"] li,
      [data-testid="stCaptionContainer"] { color: #4a2c38 !important; }
      .stApp {
          background:
              radial-gradient(900px 420px at 85% -80px, rgba(192,74,119,.16), transparent 60%),
              radial-gradient(800px 400px at -10% 0%, rgba(212,175,55,.14), transparent 55%),
              linear-gradient(180deg, #fdf6f0 0%, #ffffff 420px);
      }
      #MainMenu, footer { visibility: hidden; }
      .block-container { padding-top: 1.4rem; max-width: 1240px; }

      /* ---------- Hero ---------- */
      .hero {
          position: relative; overflow: hidden; text-align: center;
          padding: 2.6rem 1.5rem 2.2rem; border-radius: 26px; color: #fff;
          background: linear-gradient(120deg, #4a1030 0%, #8e2450 55%, #c04a77 100%);
          box-shadow: 0 18px 45px rgba(74,16,48,.35); margin-bottom: 1.4rem;
      }
      .hero::after {
          content: ""; position: absolute; inset: 0; opacity: .14;
          background-image: radial-gradient(circle at 1px 1px, #ffd9a0 1.4px, transparent 0);
          background-size: 26px 26px;
      }
      .hero .badge {
          position: relative; z-index: 1; display: inline-block;
          letter-spacing: .28em; font-size: .72rem; font-weight: 600;
          text-transform: uppercase; color: #ffd9a0;
          border: 1px solid rgba(255,217,160,.55); border-radius: 999px;
          padding: .35rem 1rem; margin-bottom: 1rem;
      }
      .hero h1 {
          position: relative; z-index: 1; margin: 0; color: #ffffff;
          font-family: 'Playfair Display', serif; font-weight: 800;
          font-size: clamp(2.4rem, 6vw, 4rem); line-height: 1.05;
      }
      .hero h1 .gold {
          background: linear-gradient(90deg, #f6d38a, #e8b64c, #f6d38a);
          -webkit-background-clip: text; background-clip: text; color: transparent;
      }
      div.hero p {
          position: relative; z-index: 1; margin: .8rem auto 0; max-width: 640px;
          color: #ffffff !important; font-weight: 300; font-size: 1.08rem;
      }
      .hero .stats {
          position: relative; z-index: 1; display: flex; gap: .7rem;
          justify-content: center; flex-wrap: wrap; margin-top: 1.5rem;
      }
      .hero .stat {
          background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.25);
          backdrop-filter: blur(6px); border-radius: 14px; padding: .55rem 1.1rem;
          font-size: .85rem; font-weight: 500;
      }

      /* ---------- Step pills ---------- */
      .steps { display: flex; gap: .6rem; flex-wrap: wrap; margin: .4rem 0 1.3rem; }
      .step-pill {
          flex: 1 1 180px; display: flex; align-items: center; gap: .7rem;
          background: #fff; border: 1px solid #f3e0e7; border-radius: 16px;
          padding: .7rem .95rem; box-shadow: 0 4px 16px rgba(109,31,60,.06);
      }
      .step-pill .num {
          flex: 0 0 auto; width: 34px; height: 34px; border-radius: 50%;
          display: grid; place-items: center; color: #fff; font-weight: 700;
          background: linear-gradient(135deg, #8e2450, #c04a77);
      }
      .step-pill b { display: block; color: #6d1f3c; font-size: .92rem; line-height: 1.15; }
      .step-pill span { color: #9a7482; font-size: .78rem; }

      /* ---------- Cards & headings ---------- */
      h2, h3 { font-family: 'Playfair Display', serif !important; color: #6d1f3c !important; }
      .card {
          background: #ffffff; border: 1px solid #f3e0e7; border-radius: 20px;
          padding: 1.2rem 1.25rem .8rem; height: 100%;
          box-shadow: 0 10px 30px rgba(109,31,60,.08);
      }
      .card .kicker {
          letter-spacing: .22em; text-transform: uppercase; font-size: .68rem;
          font-weight: 700; color: #c04a77;
      }
      .card h3 { margin: .15rem 0 .7rem; font-size: 1.45rem; }
      img { border-radius: 14px; }
      [data-testid="stImage"] img {
          box-shadow: 0 8px 24px rgba(74,16,48,.14);
          border: 1px solid #f6e6ec;
      }
      [data-testid="stImageCaption"] {
          text-align: center; color: #8a5a6b; font-weight: 500; padding-top: .45rem;
      }

      /* ---------- Buttons ---------- */
      div.stButton > button {
          border-radius: 999px; font-weight: 600; transition: all .18s ease;
          border: 1.5px solid #e5b7c8; color: #8e2450; background: #fff7fa;
      }
      div.stButton > button:hover {
          border-color: #c04a77; color: #8e2450; transform: translateY(-1px);
          box-shadow: 0 6px 16px rgba(192,74,119,.22);
      }
      div.stButton > button[kind="primary"] {
          background: linear-gradient(90deg, #8e2450, #c04a77 60%, #e08a5a);
          border: none; color: #ffffff; font-size: 1.22rem; font-weight: 700;
          padding: 1rem 2rem; width: 100%; letter-spacing: .02em;
          box-shadow: 0 12px 30px rgba(142,36,80,.42);
      }
      div.stButton > button[kind="primary"]:hover {
          color: #ffffff; filter: brightness(1.07); transform: translateY(-2px);
          box-shadow: 0 16px 36px rgba(142,36,80,.5);
      }
      div.stDownloadButton > button {
          width: 100%; border-radius: 999px; font-weight: 700; padding: .8rem;
          background: linear-gradient(90deg, #b8860b, #d4af37); border: none;
          color: #fff; box-shadow: 0 10px 24px rgba(184,134,11,.35);
      }

      /* ---------- Sidebar ---------- */
      section[data-testid="stSidebar"] {
          background: linear-gradient(180deg, #3d0c28 0%, #5c173c 100%);
      }
      section[data-testid="stSidebar"] * { color: #ffe9f1 !important; }
      section[data-testid="stSidebar"] input {
          background: rgba(255,255,255,.1) !important; border-radius: 10px;
          border: 1px solid rgba(255,255,255,.3) !important;
      }
      .side-logo {
          font-family: 'Playfair Display', serif; font-size: 1.6rem;
          font-weight: 800; color: #fff;
      }
      .side-logo span { color: #f6d38a; }

      /* ---------- Result & stylist ---------- */
      .result-banner {
          text-align: center; padding: 1rem; border-radius: 18px; margin: 1rem 0;
          background: linear-gradient(90deg, #fdf0e3, #fdeef4);
          border: 1px solid #f3d9c8; color: #6d1f3c;
          font-family: 'Playfair Display', serif; font-size: 1.35rem; font-weight: 700;
      }
      .stylist-box {
          background: linear-gradient(180deg, #fffaf5, #ffffff);
          border: 1px solid #f0e2cf; border-left: 6px solid #d4af37;
          border-radius: 18px; padding: 1.2rem 1.4rem;
          box-shadow: 0 10px 28px rgba(150,110,20,.1);
      }
      .footer-note { text-align: center; color: #b08b99; font-size: .82rem; padding: 1.2rem 0 .4rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Wizard state
# ---------------------------------------------------------------------------
if "step" not in st.session_state:
    st.session_state["step"] = 1
if "selected_fabric" not in st.session_state:
    st.session_state["selected_fabric"] = None
if "selected_design" not in st.session_state:
    st.session_state["selected_design"] = None

step = st.session_state["step"]


# ---------------------------------------------------------------------------
# Hero (full on Step 1 only; compact header on Steps 2-3 so the demo
# does not need scrolling past the hero on every page)
# ---------------------------------------------------------------------------
if step == 1:
    st.markdown(
        """
        <div class="hero">
          <div class="badge">✦ AI-Powered Fashion Studio ✦</div>
          <h1>AI <span class="gold">Stitchifier</span></h1>
          <p style="color:#ffffff !important;">Fall in love with the fabric, then see it as a finished stitched dress —
             stitched by AI in seconds, before you buy or visit the tailor.</p>
          <div class="stats">
            <div class="stat">👗 Realistic stitched preview</div>
            <div class="stat">🎨 True colors &amp; prints</div>
            <div class="stat">💡 AI stylist advice</div>
            <div class="stat">⚡ Ready in under a minute</div>
          </div>
        </div>
        <div class="steps">
          <div class="step-pill"><div class="num">1</div><div><b>Choose Fabric</b><span>5 curated fabrics</span></div></div>
          <div class="step-pill"><div class="num">2</div><div><b>Pick Design</b><span>Angrakha, Kurti or Maxi</span></div></div>
          <div class="step-pill"><div class="num">3</div><div><b>AI Stitches It</b><span>One tap transformation</span></div></div>
          <div class="step-pill"><div class="num">4</div><div><b>Preview &amp; Style</b><span>Download + expert tips</span></div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        '<div style="text-align:center;padding:.4rem 0 .2rem;">'
        '<span style="font-family:\'Playfair Display\',serif;font-size:1.7rem;'
        'font-weight:800;color:#6d1f3c;">🧵 AI Stitchifier</span></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Sidebar: API key + engine switch
# ---------------------------------------------------------------------------
def _saved_secret(name):
    """Secret from Streamlit secrets or .env, if configured."""
    try:
        if name in st.secrets:
            return str(st.secrets[name]).strip().strip('"').strip("'").strip()
    except Exception:
        pass
    return os.getenv(name, "").strip().strip('"').strip("'").strip()


def _saved_api_key():
    return _saved_secret("GEMINI_API_KEY")


with st.sidebar:
    st.markdown('<div class="side-logo">🧵 AI <span>Stitchifier</span></div>',
                unsafe_allow_html=True)
    st.caption("Your virtual boutique tailor")
    st.divider()
    st.subheader("⚙️ Studio Settings")
    engine = st.radio(
        "AI Engine",
        ["Google Gemini"],
        help="AI previews are cached for instant demo; live generation "
             "uses the Gemini API.",
    )
    api_key = _saved_api_key()
    if True:
        api_key = st.text_input(
            "Gemini API Key",
            value=_saved_api_key(),
            type="password",
            help="Free key from Google AI Studio (aistudio.google.com). "
                 "On Streamlit Cloud, store it in Secrets instead.",
        )
        if api_key.strip().lower().startswith("hf_"):
            st.error(
                "Ye Hugging Face token (hf_...) hai, Gemini key nahi. "
                "Sidebar aur GEMINI_API_KEY secret mein aistudio.google.com "
                "wali Gemini key lagayein; hf_ token sirf HF_TOKEN mein rakhein."
            )
    st.divider()
    st.markdown(
        "**How it works**\n\n"
        "1. Choose a fabric from the catalog\n"
        "2. Pick a dress design\n"
        "3. Tap **Stitch My Dress with AI**\n"
        "4. Download & get styling tips"
    )

use_gemini = False
use_demo = True  # cached previews; live Gemini when quota available


# ---------------------------------------------------------------------------
# Catalog data: price + description for each fabric
# ---------------------------------------------------------------------------
FABRIC_DETAILS = {
    "Maroon & Gold": ("PKR 6,499", "Premium lawn with gold block-print motifs and a rich festive border. Perfect for evening wear."),
    "Emerald Floral": ("PKR 5,999", "Soft chiffon with delicate pink florals. Light, breezy and elegant for summer days."),
    "Mustard Ajrak": ("PKR 4,499", "Traditional cotton ajrak in mustard and teal. A timeless cultural classic."),
    "Royal Blue": ("PKR 7,499", "Luxurious chiffon with silver embroidery. Made for festive nights and celebrations."),
    "Peach Rose": ("PKR 4,999", "Fresh peach lawn with romantic rose prints. Soft, feminine and graceful."),
}

DESIGN_DETAILS = {
    "Classic Angrakha Frock": "Traditional crossover wrap bodice with a flared skirt. Timeless and festive.",
    "Straight Kurti": "Clean straight-cut kurta with side slits. Everyday elegance, easy to wear.",
    "Long Maxi Dress": "Floor-length flowing gown silhouette. Dramatic, graceful, occasion-ready.",
}

# Extra catalog / wizard styling
st.markdown(
    """
    <style>
      .price { font-size: 1.25rem; font-weight: 700; color: #8e2450; }
      .old-price { color: #b08b99; text-decoration: line-through; font-size: .9rem; margin-left: .4rem; }
      .fabric-name { font-family: 'Playfair Display', serif; font-size: 1.3rem; font-weight: 700; color: #6d1f3c; margin: .5rem 0 0; }
      .fabric-desc { color: #7a5c66; font-size: .88rem; min-height: 3.4em; }
      .tag { display:inline-block; background:#fdeef4; color:#8e2450; border-radius:999px;
             padding:.15rem .7rem; font-size:.72rem; font-weight:600; letter-spacing:.06em; }
      .progress-wrap { display:flex; align-items:center; gap:.6rem; margin: .2rem 0 1.4rem; }
      .progress-dot { width:38px; height:38px; border-radius:50%; display:grid; place-items:center;
                      font-weight:700; background:#f3e0e7; color:#9a7482; flex:0 0 auto; }
      .progress-dot.active { background:linear-gradient(135deg,#8e2450,#c04a77); color:#fff;
                             box-shadow:0 6px 18px rgba(142,36,80,.4); }
      .progress-dot.done { background:#d4af37; color:#fff; }
      .progress-line { flex:1; height:3px; background:#f3e0e7; border-radius:99px; }
      .progress-line.done { background:#d4af37; }
      .progress-label { font-size:.8rem; font-weight:600; color:#6d1f3c; white-space:nowrap; }
      .summary-bar { background:linear-gradient(90deg,#fdf0e3,#fdeef4); border:1px solid #f3d9c8;
                     border-radius:16px; padding:.9rem 1.2rem; color:#6d1f3c; font-weight:600;
                     text-align:center; margin-bottom:1.2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def progress_bar(current):
    labels = ["1 · Fabric", "2 · Design", "3 · Stitch with AI"]
    html = '<div class="progress-wrap">'
    for i, label in enumerate(labels, start=1):
        cls = "active" if i == current else ("done" if i < current else "")
        mark = "✓" if i < current else str(i)
        html += f'<div class="progress-dot {cls}">{mark}</div>'
        html += f'<div class="progress-label">{label}</div>'
        if i < 3:
            html += f'<div class="progress-line {"done" if i < current else ""}"></div>'
    html += "</div>"
    st.markdown(html, unsafe_allow_html=True)


progress_bar(step)

# ---------------------------------------------------------------------------
# STEP 1: Fabric catalog
# ---------------------------------------------------------------------------
if step == 1:
    st.markdown('<div class="kicker" style="letter-spacing:.22em;text-transform:uppercase;'
                'font-size:.68rem;font-weight:700;color:#c04a77;">Step 1 · Our Collection</div>',
                unsafe_allow_html=True)
    st.subheader("Choose Your Fabric")
    st.caption("Select a fabric to visualize it as a stitched dress with AI.")

    names = list(SAMPLE_FABRICS)
    for row_start in range(0, len(names), 3):
        cols = st.columns(3, gap="large")
        for col, name in zip(cols, names[row_start:row_start + 3]):
            filename, tagline = SAMPLE_FABRICS[name]
            price, desc = FABRIC_DETAILS[name]
            with col:
                with st.container(border=True):
                    st.image(load_image(FABRIC_DIR / filename, max_side=640),
                             use_container_width=True)
                    st.markdown(f'<span class="tag">{tagline}</span>', unsafe_allow_html=True)
                    st.markdown(f'<div class="fabric-name">{name}</div>', unsafe_allow_html=True)
                    st.markdown(f'<div class="fabric-desc">{desc}</div>', unsafe_allow_html=True)
                    st.markdown(f'<span class="price">{price}</span>', unsafe_allow_html=True)
                    cart_col, select_col = st.columns(2)
                    with cart_col:
                        if st.button("🛒 Add to Cart", key=f"cart_{name}",
                                     use_container_width=True):
                            st.toast(f"{name} added to cart 🛒")
                    with select_col:
                        if st.button("✨ Visualize", key=f"select_{name}",
                                     use_container_width=True):
                            st.session_state["selected_fabric"] = name
                            st.session_state["step"] = 2
                            st.rerun()
        st.write("")

# ---------------------------------------------------------------------------
# STEP 2: Design selection
# ---------------------------------------------------------------------------
elif step == 2:
    chosen = st.session_state["selected_fabric"]
    if not chosen:
        st.session_state["step"] = 1
        st.rerun()
    price, _ = FABRIC_DETAILS[chosen]
    st.markdown(
        f'<div class="summary-bar">🧵 Selected fabric: {chosen} · {price}</div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="kicker" style="letter-spacing:.22em;text-transform:uppercase;'
                'font-size:.68rem;font-weight:700;color:#c04a77;">Step 2 · Dress Design</div>',
                unsafe_allow_html=True)
    st.subheader("Pick Your Dress Design")
    st.caption("AI will stitch your selected fabric into the design you choose.")

    cols = st.columns(3, gap="large")
    for col, (name, filename) in zip(cols, DRESS_TEMPLATES.items()):
        with col:
            with st.container(border=True):
                st.image(load_image(TEMPLATE_DIR / filename, max_side=640),
                         use_container_width=True)
                st.markdown(f'<div class="fabric-name">{name}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="fabric-desc">{DESIGN_DETAILS[name]}</div>',
                            unsafe_allow_html=True)
                if st.button(f"Select {name}", key=f"design_{name}",
                             use_container_width=True):
                    st.session_state["selected_design"] = name
                    st.session_state["step"] = 3
                    st.rerun()

    st.write("")
    if st.button("← Back to Fabrics"):
        st.session_state["step"] = 1
        st.rerun()

# ---------------------------------------------------------------------------
# STEP 3: Stitch with AI + result
# ---------------------------------------------------------------------------
elif step == 3:
    chosen = st.session_state["selected_fabric"]
    design_name = st.session_state["selected_design"]
    if not chosen or not design_name:
        st.session_state["step"] = 1
        st.rerun()
    price, _ = FABRIC_DETAILS[chosen]
    fabric_image = load_image(FABRIC_DIR / SAMPLE_FABRICS[chosen][0])

    st.markdown(
        f'<div class="summary-bar">🧵 {chosen} ({price}) &nbsp;→&nbsp; 👗 {design_name}</div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="kicker" style="letter-spacing:.22em;text-transform:uppercase;'
                'font-size:.68rem;font-weight:700;color:#c04a77;">Step 3 · AI Tailor</div>',
                unsafe_allow_html=True)
    st.subheader("Watch the Magic Happen")
    st.caption("Tap the button below to stitch your dress with AI.")

    if st.button("✨  Stitch My Dress with AI  ✨", type="primary"):
        if not use_demo and not api_key.strip():
            st.error(
                "Please enter your Gemini API key in the sidebar first, "
                "then tap Stitch My Dress with AI."
            )
        else:
            with st.spinner("🧵 Our AI tailor is cutting, draping and stitching your dress…"):
                if use_demo:
                    result, error = load_demo_preview(chosen, design_name)
                elif use_gemini:
                    result, error = transform_with_gemini(
                        api_key, fabric_image,
                        load_image(TEMPLATE_DIR / DRESS_TEMPLATES[design_name])
                    )
                else:
                    result, error = transform_with_huggingface(
                        fabric_image,
                        load_image(TEMPLATE_DIR / DRESS_TEMPLATES[design_name]),
                        hf_token=_saved_secret("HF_TOKEN"),
                    )
            if error:
                st.error(error)
                st.session_state.pop("result_image", None)
            elif result is None:
                st.error(
                    f"⚠️ Preview not available for **{chosen}** + **{design_name}**. "
                    "Please try a different fabric/design combination, or use the Gemini engine."
                )
                st.session_state.pop("result_image", None)
            else:
                st.session_state["result_image"] = result
                st.session_state["result_fabric"] = fabric_image
                st.session_state.pop("stylist_advice", None)
                st.balloons()
                st.rerun()

    if "result_image" in st.session_state:
        st.markdown('<div class="result-banner">✦ Your Stitched Masterpiece is Ready ✦</div>',
                    unsafe_allow_html=True)
        before, after = st.columns(2, gap="large")
        with before:
            st.image(st.session_state["result_fabric"],
                     caption=f"BEFORE · {chosen} unstitched fabric",
                     use_container_width=True)
        with after:
            st.image(st.session_state["result_image"],
                     caption=f"AFTER · Stitched {design_name}",
                     use_container_width=True)

        st.download_button(
            "⬇️  Download My Stitched Dress",
            data=image_to_bytes(st.session_state["result_image"]),
            file_name="ai-stitchifier-dress.png",
            mime="image/png",
            use_container_width=True,
        )

        st.subheader("👗 AI Fashion Stylist")
        if "stylist_advice" not in st.session_state:
            if st.button("💡 Get Tailoring Recommendations", use_container_width=True):
                with st.spinner("Your stylist is studying the fabric…"):
                    st.session_state["stylist_advice"] = DEMO_STYLIST_ADVICE[chosen]
                st.rerun()
        else:
            st.markdown('<div class="stylist-box">', unsafe_allow_html=True)
            st.markdown(st.session_state["stylist_advice"])
            st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    back_col, restart_col = st.columns(2)
    with back_col:
        if st.button("← Change Design", use_container_width=True):
            st.session_state["step"] = 2
            st.session_state.pop("result_image", None)
            st.rerun()
    with restart_col:
        if st.button("↺ Start Over", use_container_width=True):
            st.session_state["step"] = 1
            st.session_state.pop("result_image", None)
            st.session_state.pop("stylist_advice", None)
            st.rerun()

st.markdown(
    '<div class="footer-note">🧵 AI Stitchifier · Crafted with AI for women who '
    'love beautiful fabric · Preview is an artistic visualization — final '
    'results may vary slightly with fabric and tailor.</div>',
    unsafe_allow_html=True,
)
