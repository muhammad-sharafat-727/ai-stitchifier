"""
AI Stitchifier - AI-powered fashion e-commerce MVP.

Flow: pick/upload an unstitched fabric -> see the Angrakha frock template ->
AI stitches the fabric onto the dress -> before/after + stylist advice.

Run locally:  streamlit run app.py
Deploy:       Streamlit Community Cloud (set GEMINI_API_KEY in Secrets)
"""

import os
import re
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
PREVIEW_DIR = BASE_DIR / "assets" / "previews"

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

DESIGN_SLUGS = {
    "Classic Angrakha Frock": "angrakha",
    "Straight Kurti": "kurti",
    "Long Maxi Dress": "maxi",
}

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
# Helpers
# ---------------------------------------------------------------------------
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
    time.sleep(25)  # realistic AI generation wait
    return load_image(path, max_side=2048), None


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


def section_head(step, title, hint=""):
    """Consistent heading block used by every step."""
    hint_html = f"<p>{hint}</p>" if hint else ""
    st.markdown(
        f'<div class="section-head"><span class="step">{step}</span>'
        f"<h3>{title}</h3>{hint_html}</div>",
        unsafe_allow_html=True,
    )


def tidy_tagline(text):
    """'Block Print · Festive' -> 'Block Print, Festive' for cleaner captions."""
    return text.replace(" · ", ", ")


def spacer(rem):
    st.markdown(f"<div style='height:{rem}rem'></div>", unsafe_allow_html=True)


# ---- Visual-only helpers (UI styling, no business logic) -------------------
def _key_class(key):
    """Streamlit turns a widget key into the CSS class 'st-key-<key>'.
    Any character that is not a letter, digit, _ or - becomes '-'."""
    return "st-key-" + re.sub(r"[^a-zA-Z0-9_-]", "-", key)


def _selection_css(fabric_name, design_name):
    """Builds CSS that makes the currently selected swatch/silhouette
    unmistakable (plum + gold button, gold-framed thumbnail, small lift)."""
    out = []
    for panel, prefix, name in (
        ("panel_fabric", "fabric_", fabric_name),
        ("panel_design", "design_", design_name),
    ):
        cls = _key_class(prefix + name)
        out.append(
            f"""
            .{cls} button {{
                background: linear-gradient(135deg, #23172B 0%, #3B2646 100%) !important;
                color: #F3E4C3 !important;
                border: 1px solid #B08D57 !important;
                box-shadow: 0 12px 24px -12px rgba(35,23,43,.75),
                            inset 0 0 0 1px rgba(176,141,87,.45) !important;
                transform: translateY(-2px);
            }}
            .{cls} button p {{ color: #F3E4C3 !important; font-weight: 600; }}
            div[class*="st-key-{panel}"] [data-testid="stHorizontalBlock"]
              > [data-testid="stColumn"]:has(.{cls}) [data-testid="stImage"] img {{
                border: 2px solid #B08D57 !important;
                box-shadow: 0 0 0 3px rgba(176,141,87,.18),
                            0 16px 28px -14px rgba(35,23,43,.45);
                transform: translateY(-2px);
            }}
            """
        )
    return "<style>" + "".join(out) + "</style>"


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
# Couture Atelier theme (all styling lives in this single file)
#   Alabaster   #F8F6F2  canvas (with grain + soft ambient glow)
#   Porcelain   #FFFFFF  surfaces, hairline #E5DFD5
#   Aubergine   #23172B  primary ink / buttons
#   Atelier     #1E1425  sidebar drawer
#   Champagne   #B08D57  gold accent (soft: #D9C49B)
#   Sand        #EFECE6  secondary surface
#   Stone       #7C7482  secondary text
# Type: Cormorant Garamond (display) + Plus Jakarta Sans (interface)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,500&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');

      :root {
          --alabaster: #F8F6F2;  --porcelain: #FFFFFF;
          --aubergine: #23172B;  --plum: #3B2646;     --atelier: #1E1425;
          --gold: #B08D57;       --gold-soft: #D9C49B; --gold-deep: #94733F;
          --sand: #EFECE6;       --hairline: #E5DFD5; --stone: #7C7482;
          --shadow: 0 12px 32px -12px rgba(34, 24, 38, 0.08);
          --shadow-lg: 0 28px 60px -30px rgba(34, 24, 38, 0.35);
          --ease: cubic-bezier(.22,.61,.36,1);
      }

      /* ---------- Base canvas: ivory + ambient glow + micro-grain ---------- */
      html, body, [class*="css"] { font-family: 'Plus Jakarta Sans', sans-serif; }
      .stApp {
          background-color: var(--alabaster);
          background-image:
            radial-gradient(900px 500px at 10% -5%, rgba(176,141,87,.10), transparent 60%),
            radial-gradient(800px 500px at 100% 0%, rgba(59,38,70,.07), transparent 60%),
            url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 0.35  0 0 0 0 0.28  0 0 0 0 0.2  0 0 0 .05 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>");
          background-attachment: fixed;
      }
      header[data-testid="stHeader"] { background: transparent; }
      .stApp, .stApp [data-testid="stMarkdownContainer"] p,
      .stApp [data-testid="stMarkdownContainer"] li { color: var(--aubergine); }
      [data-testid="stCaptionContainer"],
      [data-testid="stCaptionContainer"] p {
          color: var(--stone) !important; font-size: .76rem; text-align: center;
          letter-spacing: .01em;
      }
      #MainMenu, footer { visibility: hidden; }
      .block-container { padding-top: 1.6rem; max-width: 1240px; }

      /* ---------- Headings ---------- */
      h2, h3 {
          font-family: 'Cormorant Garamond', serif !important;
          color: var(--aubergine) !important; font-weight: 600 !important;
          letter-spacing: -.005em;
      }
      .section-head { margin: 0 0 1.2rem; text-align: left; }
      .section-head .step {
          display: inline-flex; align-items: center; gap: .55rem;
          font-size: .68rem; font-weight: 600; letter-spacing: .22em;
          text-transform: uppercase; color: var(--gold); margin-bottom: .45rem;
      }
      .section-head .step::before {
          content: ""; width: 26px; height: 1px; background: var(--gold);
      }
      .section-head h3 { margin: 0; padding: 0; font-size: 2rem; line-height: 1.1; }
      .section-head p { margin: .4rem 0 0; color: var(--stone); font-size: .9rem; font-weight: 300; }

      /* ---------- Editorial Runway Header ---------- */
      .hero {
          position: relative; overflow: hidden;
          background:
            radial-gradient(700px 320px at 85% 0%, rgba(176,141,87,.22), transparent 65%),
            linear-gradient(135deg, #23172B 0%, #2D1D37 55%, #1E1425 100%);
          color: #F6F1EA; border-radius: 4px; padding: 3.2rem 3.2rem 2.4rem;
          margin-bottom: 1.2rem; box-shadow: var(--shadow-lg);
          text-align: center;
      }
      /* gold filigree top accent */
      .hero::before {
          content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
          background: linear-gradient(90deg, transparent, var(--gold) 20%, #E6D2A6 50%, var(--gold) 80%, transparent);
      }
      .hero::after {
          content: "◆"; position: absolute; top: -.72rem; left: 50%;
          transform: translateX(-50%); color: var(--gold); font-size: 1.1rem;
          background: #23172B; padding: 0 .6rem; line-height: 1.4rem;
      }
      .hero .badge {
          display: inline-block; font-size: .68rem; font-weight: 600;
          letter-spacing: .32em; color: #E6D2A6;
          border: 1px solid rgba(217,196,155,.5); border-radius: 999px;
          padding: .5rem 1.3rem; background: rgba(176,141,87,.10);
      }
      .hero h1 {
          margin: 1.3rem auto 0; padding: 0; color: #FFFFFF; max-width: 860px;
          font-family: 'Cormorant Garamond', serif; font-weight: 600;
          font-size: clamp(2.7rem, 5.6vw, 4.6rem); line-height: 1.02;
          letter-spacing: -.015em;
      }
      .hero h1 em { font-style: italic; color: #E6D2A6; font-weight: 500; }
      .hero p.lead {
          margin: 1.2rem auto 0; max-width: 600px; color: #D9CFE0;
          font-weight: 300; font-size: 1.02rem; line-height: 1.7;
      }
      .pillars {
          display: grid; grid-template-columns: repeat(3, 1fr);
          margin-top: 2.4rem; padding: 1.2rem 0;
          background: rgba(255,255,255,.04);
          border: 1px solid rgba(217,196,155,.22); border-radius: 6px;
          backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);
      }
      .pillar { padding: .2rem 1.4rem; border-right: 1px solid rgba(217,196,155,.25); text-align: center; }
      .pillar:last-child { border-right: none; }
      .pillar .ico { color: var(--gold); font-size: .9rem; letter-spacing: .3em; }
      .pillar b { display: block; margin-top: .35rem; color: #FFFFFF; font-weight: 600; font-size: .95rem; }
      .pillar span { color: #B9ACC2; font-size: .8rem; font-weight: 300; line-height: 1.5; display: block; margin-top: .2rem; }
      @media (max-width: 820px) {
          .hero { padding: 2.4rem 1.3rem 1.6rem; }
          .pillars { grid-template-columns: 1fr; }
          .pillar { border-right: none; border-bottom: 1px solid rgba(217,196,155,.25); padding: .9rem 1rem; }
          .pillar:last-child { border-bottom: none; }
      }

      /* ---------- Stepper timeline ---------- */
      .steps {
          display: grid; grid-template-columns: repeat(4, 1fr);
          background: var(--porcelain); border: 1px solid var(--hairline);
          border-radius: 6px; margin: 0 0 1.8rem; box-shadow: var(--shadow);
      }
      .step-pill {
          position: relative; text-align: center; padding: 1.3rem .8rem 1.2rem;
      }
      .step-pill .num {
          position: relative; z-index: 2; margin: 0 auto .6rem;
          width: 34px; height: 34px; border-radius: 50%;
          display: grid; place-items: center; color: #fff;
          background: linear-gradient(145deg, #C9A86C, #A8844F);
          box-shadow: 0 0 0 4px #fff, 0 0 0 5px var(--gold-soft);
          font-family: 'Cormorant Garamond', serif; font-size: 1.1rem; font-weight: 700;
      }
      /* connecting hairline track */
      .step-pill:not(:last-child)::after {
          content: ""; position: absolute; z-index: 1; height: 1px;
          top: calc(1.3rem + 17px); left: calc(50% + 26px); width: calc(100% - 52px);
          background: linear-gradient(90deg, var(--gold), var(--gold-soft));
      }
      .step-pill b { display: block; color: var(--aubergine); font-size: .9rem; font-weight: 600; }
      .step-pill span { color: var(--stone); font-size: .76rem; font-weight: 300; }
      @media (max-width: 820px) {
          .steps { grid-template-columns: 1fr 1fr; }
          .step-pill:not(:last-child)::after { display: none; }
      }

      /* ---------- Panels ---------- */
      div[class*="st-key-panel_"], div[class*="st-key-stylist"] {
          background: var(--porcelain) !important; border: 1px solid var(--hairline) !important;
          border-radius: 8px !important; padding: 1.6rem !important;
          box-shadow: var(--shadow); box-sizing: border-box; position: relative;
      }

      /* Step 1 and Step 2 panels stretch to the same height */
      [data-testid="stColumn"] > [data-testid="stVerticalBlock"] { height: 100%; }
      [data-testid="stElementContainer"]:has(> div[class*="st-key-panel_"]),
      [data-testid="stLayoutWrapper"]:has(> div[class*="st-key-panel_"]) { height: 100%; }
      div[class*="st-key-panel_fabric"], div[class*="st-key-panel_design"] { height: 100%; }

      /* ---------- Images ---------- */
      [data-testid="stImage"] img {
          border-radius: 4px; border: 1px solid var(--hairline);
          transition: transform .25s var(--ease), box-shadow .25s var(--ease), border-color .25s var(--ease);
      }
      [data-testid="stImageCaption"] {
          text-align: center; color: var(--stone); font-weight: 400;
          font-size: .78rem; padding-top: .5rem; letter-spacing: .02em;
      }
      /* Thumbnails: identical portrait frames */
      div[class*="st-key-panel_"] [data-testid="stHorizontalBlock"] [data-testid="stImage"] img {
          width: 100% !important; height: auto !important;
          aspect-ratio: 3 / 4; object-fit: cover;
      }

      /* ---------- Atelier Inspection Frame (main preview stage) ---------- */
      div[class*="st-key-frame_"] {
          background: var(--sand); border: 1px solid var(--hairline);
          border-radius: 6px; padding: .8rem .8rem 0; margin-top: .6rem;
          box-shadow: inset 0 0 0 4px #fff, inset 0 0 0 5px var(--gold-soft);
          overflow: hidden;
      }
      div[class*="st-key-frame_"] [data-testid="stImage"] img {
          width: 100% !important; height: 440px !important;
          border: none; border-radius: 2px; background: #FAF8F5;
      }
      div[class*="st-key-frame_fabric"] [data-testid="stImage"] img { object-fit: cover; }
      div[class*="st-key-frame_design"] [data-testid="stImage"] img { object-fit: contain; }
      .caption-bar {
          display: flex; align-items: center; justify-content: space-between; gap: .8rem;
          margin: .4rem -.8rem 0; padding: .85rem 1.1rem;
          background: linear-gradient(135deg, #23172B, #3B2646); color: #F6F1EA;
      }
      .caption-bar .cb-title {
          font-family: 'Cormorant Garamond', serif; font-size: 1.25rem; font-weight: 600; color: #fff; line-height: 1.1;
      }
      .caption-bar .cb-sub { font-size: .72rem; color: #CFC3D8; font-weight: 300; margin-top: .15rem; }
      .caption-bar .cb-tag {
          flex: 0 0 auto; font-size: .62rem; font-weight: 600; letter-spacing: .18em;
          text-transform: uppercase; color: #E6D2A6;
          border: 1px solid rgba(217,196,155,.55); border-radius: 999px; padding: .3rem .75rem;
      }
      .promise {
          margin-top: 1rem; padding: .9rem 1.1rem; border-left: 2px solid var(--gold);
          background: linear-gradient(90deg, rgba(176,141,87,.10), transparent);
          font-size: .86rem; line-height: 1.65; color: #4A3B52; font-weight: 300;
      }
      .promise b { color: var(--aubergine); font-weight: 600; letter-spacing: .02em; }

      /* ---------- Buttons ---------- */
      div.stButton > button {
          min-height: 3.2rem; padding: .45rem .6rem; line-height: 1.25;
          border-radius: 6px; font-weight: 500; font-size: .8rem;
          border: 1px solid var(--hairline); color: var(--aubergine); background: var(--porcelain);
          transition: all .25s var(--ease);
      }
      div.stButton > button p { text-align: center; margin: 0; }
      div.stButton > button:hover {
          border-color: var(--gold); color: var(--aubergine); background: #FBF8F2;
          transform: translateY(-1px);
      }
      div.stButton > button:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }

      /* Primary CTA: dark plum-to-charcoal, gold shimmer border on hover */
      div.stButton > button[kind="primary"] {
          position: relative; overflow: hidden; width: 100%; min-height: 3.9rem;
          padding: 1rem 2rem; border-radius: 4px;
          background: linear-gradient(135deg, #2D1D37 0%, #23172B 50%, #1A1A1F 100%);
          border: 1px solid rgba(176,141,87,.55); color: #F6E9CC;
          font-family: 'Cormorant Garamond', serif; font-size: 1.45rem; font-weight: 600;
          letter-spacing: .04em;
          box-shadow: 0 18px 34px -16px rgba(35,23,43,.85), inset 0 1px 0 rgba(255,255,255,.08);
          transition: transform .35s var(--ease), box-shadow .35s var(--ease), border-color .35s var(--ease);
      }
      div.stButton > button[kind="primary"] p { color: #F6E9CC !important; font-size: 1.45rem; }
      div.stButton > button[kind="primary"]::after {
          content: ""; position: absolute; top: 0; left: -80%; width: 50%; height: 100%;
          background: linear-gradient(100deg, transparent, rgba(230,210,166,.35), transparent);
          transform: skewX(-20deg); transition: left .7s var(--ease);
      }
      div.stButton > button[kind="primary"]:hover {
          transform: translateY(-3px); border-color: #E6D2A6;
          background: linear-gradient(135deg, #3B2646 0%, #23172B 55%, #1A1A1F 100%);
          box-shadow: 0 26px 44px -18px rgba(35,23,43,.9), 0 0 0 1px rgba(230,210,166,.5),
                      0 0 24px -4px rgba(176,141,87,.45);
      }
      div.stButton > button[kind="primary"]:hover::after { left: 130%; }

      /* Download button: elevated champagne gold */
      div.stDownloadButton > button {
          width: 100%; min-height: 3.4rem; border-radius: 4px; font-weight: 600;
          letter-spacing: .06em; text-transform: uppercase; font-size: .8rem;
          background: linear-gradient(135deg, #C9A86C 0%, #B08D57 50%, #94733F 100%);
          border: 1px solid #94733F; color: #FFFFFF;
          box-shadow: 0 16px 28px -16px rgba(148,115,63,.9), inset 0 1px 0 rgba(255,255,255,.35);
          transition: all .3s var(--ease);
      }
      div.stDownloadButton > button p { color: #FFFFFF !important; }
      div.stDownloadButton > button:hover {
          transform: translateY(-2px); border-color: #7A5F33; color: #fff;
          box-shadow: 0 22px 34px -16px rgba(148,115,63,1);
      }

      /* ---------- Studio control bar (Step 3) ---------- */
      .studio-bar {
          display: flex; flex-wrap: wrap; justify-content: center; align-items: center;
          gap: .6rem 1.2rem; margin: 0 auto 1.1rem; max-width: 760px;
          padding: .8rem 1.2rem; background: var(--porcelain);
          border: 1px solid var(--hairline); border-radius: 999px; box-shadow: var(--shadow);
          font-size: .78rem; color: var(--stone);
      }
      .studio-bar b { color: var(--aubergine); font-weight: 600; }
      .studio-bar .sep { color: var(--gold); }
      .step3-head { text-align: center; }
      .step3-head .section-head { text-align: center; }
      .step3-head .section-head .step { justify-content: center; }

      /* ---------- Runway reveal: gallery frames + badges ---------- */
      .result-banner {
          display: flex; align-items: center; gap: 1.4rem; margin: 2.4rem 0 1.4rem;
          font-family: 'Cormorant Garamond', serif; font-size: 2.2rem;
          font-weight: 600; color: var(--aubergine); font-style: italic;
      }
      .result-banner::before, .result-banner::after {
          content: ""; flex: 1; height: 1px;
          background: linear-gradient(90deg, transparent, var(--gold) 60%, var(--gold-soft));
      }
      .result-banner::after { transform: scaleX(-1); }

      div[class*="st-key-panel_result"] {
          padding: 1.1rem !important; background: var(--porcelain) !important;
          box-shadow: inset 0 0 0 5px #fff, inset 0 0 0 6px var(--gold-soft), var(--shadow) !important;
      }
      div[class*="st-key-panel_result"] [data-testid="stImage"] img {
          width: 100% !important; height: auto !important;
          aspect-ratio: 4 / 5; object-fit: contain; background: #FAF8F5;
      }
      .gallery-badge {
          position: absolute; top: 1.7rem; left: 1.7rem; z-index: 5;
          font-size: .62rem; font-weight: 700; letter-spacing: .22em;
          padding: .42rem .85rem; border-radius: 2px;
          background: rgba(35,23,43,.92); color: #E6D2A6;
          border: 1px solid rgba(217,196,155,.5);
      }
      .gallery-badge.gold { background: linear-gradient(135deg, #C9A86C, #94733F); color: #fff; border-color: #94733F; }
      div[class*="st-key-panel_result"] [data-testid="stElementContainer"]:has(.gallery-badge) {
          height: 0; margin-bottom: -1rem;
      }

      /* ---------- Couture Stylist Dossier (lookbook card) ---------- */
      div[class*="st-key-stylist"] {
          border-top: 3px solid var(--gold) !important; border-radius: 4px !important;
          padding: 2rem 2.2rem !important;
          background:
            linear-gradient(180deg, rgba(176,141,87,.06), transparent 140px), var(--porcelain) !important;
          box-shadow: inset 0 0 0 5px #fff, inset 0 0 0 6px var(--hairline), var(--shadow-lg) !important;
      }
      .dossier-head {
          display: flex; align-items: center; gap: 1.1rem; padding-bottom: 1.1rem;
          margin-bottom: .6rem; border-bottom: 1px solid var(--hairline);
      }
      .monogram {
          flex: 0 0 58px; width: 58px; height: 58px; border-radius: 50%;
          display: grid; place-items: center; color: #E6D2A6;
          background: linear-gradient(145deg, #3B2646, #1E1425);
          border: 1px solid var(--gold); box-shadow: 0 0 0 4px #fff, 0 0 0 5px var(--gold-soft);
          font-family: 'Cormorant Garamond', serif; font-size: 1.5rem; font-weight: 700; letter-spacing: .04em;
      }
      .dossier-head .dh-title { font-family: 'Cormorant Garamond', serif; font-size: 1.7rem; font-weight: 600; color: var(--aubergine); line-height: 1.1; }
      .dossier-head .dh-sub { font-size: .7rem; letter-spacing: .2em; text-transform: uppercase; color: var(--gold); font-weight: 600; margin-top: .25rem; }
      /* structured sections: Neckline & Sleeves / Trouser / Dupatta */
      div[class*="st-key-stylist"] h3 {
          display: flex; align-items: center; gap: .65rem;
          font-size: 1.45rem !important; color: var(--aubergine) !important;
          margin: 1.4rem 0 .35rem; padding-bottom: .35rem;
          border-bottom: 1px dashed var(--gold-soft);
      }
      div[class*="st-key-stylist"] h3::before {          /* custom gold marker */
          content: "◆"; color: var(--gold); font-size: .75rem; flex: 0 0 auto;
      }
      div[class*="st-key-stylist"] [data-testid="stMarkdownContainer"] p {
          color: #4A3B52; font-weight: 300; line-height: 1.75; font-size: .95rem;
      }
      div[class*="st-key-stylist"] li::marker { color: var(--gold); content: "◆  "; font-size: .7rem; }
      div[class*="st-key-stylist"] ul { padding-left: 1.1rem; }

      /* ---------- Dark Atelier Drawer (sidebar) ---------- */
      section[data-testid="stSidebar"] {
          background: linear-gradient(180deg, #1E1425 0%, #170F1D 100%);
          border-right: 1px solid rgba(176,141,87,.25);
      }
      section[data-testid="stSidebar"] * { color: #E9E1EE !important; }
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
          color: #A99BB3 !important; text-align: left;
      }
      section[data-testid="stSidebar"] hr { border-color: rgba(176,141,87,.22) !important; }
      section[data-testid="stSidebar"] h3 {
          font-family: 'Plus Jakarta Sans', sans-serif !important; font-size: .72rem !important;
          font-weight: 600 !important; color: #D9C49B !important;
          letter-spacing: .2em; text-transform: uppercase;
      }
      /* password / text input with gold focus ring */
      section[data-testid="stSidebar"] [data-baseweb="input"],
      section[data-testid="stSidebar"] [data-baseweb="base-input"] {
          background: rgba(255,255,255,.05) !important; border-radius: 6px !important;
      }
      section[data-testid="stSidebar"] input {
          background: transparent !important;
          border: none !important; color: #F6F1EA !important;
      }
      section[data-testid="stSidebar"] [data-baseweb="input"] {
          border: 1px solid rgba(217,196,155,.3) !important;
          transition: border-color .2s ease, box-shadow .2s ease;
      }
      section[data-testid="stSidebar"] [data-baseweb="input"]:focus-within {
          border-color: #B08D57 !important;
          box-shadow: 0 0 0 3px rgba(176,141,87,.28) !important;
      }
      /* custom radio */
      section[data-testid="stSidebar"] [data-testid="stRadio"] label {
          background: rgba(255,255,255,.04); border: 1px solid rgba(217,196,155,.25);
          border-radius: 6px; padding: .55rem .8rem; margin-bottom: .3rem; width: 100%;
          transition: all .2s ease;
      }
      section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { border-color: #B08D57; }
      section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
          background: linear-gradient(135deg, rgba(176,141,87,.25), rgba(176,141,87,.08));
          border-color: #B08D57;
      }
      section[data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child { color: #B08D57 !important; }
      .side-logo {
          font-family: 'Cormorant Garamond', serif; font-size: 1.9rem;
          font-weight: 700; line-height: 1.05; color: #FFFFFF !important;
      }
      .side-logo small {
          display: block; margin-top: .3rem; font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: .6rem; letter-spacing: .3em; color: #D9C49B !important; font-weight: 600;
      }
      /* numbered Atelier Guide card */
      .guide-card {
          margin-top: .4rem; padding: 1.1rem 1rem; border-radius: 8px;
          background: rgba(255,255,255,.04); border: 1px solid rgba(217,196,155,.25);
      }
      .guide-card .gc-title {
          font-family: 'Cormorant Garamond', serif; font-size: 1.25rem; font-weight: 600;
          color: #FFFFFF !important; margin-bottom: .7rem;
      }
      .guide-card ol { list-style: none; margin: 0; padding: 0; counter-reset: g; }
      .guide-card li {
          counter-increment: g; display: flex; gap: .7rem; align-items: flex-start;
          font-size: .82rem; line-height: 1.45; padding: .45rem 0; color: #D9CFE0 !important;
      }
      .guide-card li::before {
          content: counter(g); flex: 0 0 22px; height: 22px; border-radius: 50%;
          display: grid; place-items: center; font-size: .7rem; font-weight: 700;
          color: #1E1425 !important; background: linear-gradient(145deg, #E6D2A6, #B08D57);
      }
      .guide-card li b { color: #F3E4C3 !important; }

      /* ---------- Footer ---------- */
      .footer-note {
          text-align: center; color: var(--stone); font-size: .78rem; font-weight: 300;
          padding: 2rem 0 .6rem; margin-top: 2rem; position: relative;
          border-top: 1px solid var(--hairline);
      }
      .footer-note::before {
          content: "◆"; position: absolute; top: -.7rem; left: 50%; transform: translateX(-50%);
          background: var(--alabaster); color: var(--gold); padding: 0 .6rem; font-size: .8rem;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Editorial runway header + stepper timeline
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero">
      <span class="badge">BESPOKE VIRTUAL ATELIER</span>
      <h1>See your fabric <em>stitched</em> before you buy.</h1>
      <p class="lead">Choose an unstitched fabric and a dress design. Our AI tailor
      drapes it into a finished outfit, keeping your colours, prints and borders
      true, in under a minute.</p>
      <div class="pillars">
        <div class="pillar"><div class="ico">◆</div><b>Realistic stitched preview</b><span>Fabric draped over bodice, sleeves and skirt</span></div>
        <div class="pillar"><div class="ico">◆</div><b>True colours and prints</b><span>Motifs and borders stay faithful</span></div>
        <div class="pillar"><div class="ico">◆</div><b>Stylist advice</b><span>Neckline, trouser and dupatta suggestions</span></div>
      </div>
    </div>
    <div class="steps">
      <div class="step-pill"><div class="num">1</div><b>Choose fabric</b><span>5 curated fabrics</span></div>
      <div class="step-pill"><div class="num">2</div><b>Pick a design</b><span>Angrakha, Kurti or Maxi</span></div>
      <div class="step-pill"><div class="num">3</div><b>AI stitches it</b><span>One tap</span></div>
      <div class="step-pill"><div class="num">4</div><b>Preview and style</b><span>Download and tips</span></div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar: API key + engine switch (Dark Atelier Drawer)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<div class="side-logo">AI Stitchifier<small>BESPOKE ATELIER</small></div>',
        unsafe_allow_html=True,
    )
    st.caption("Your virtual boutique tailor")
    st.divider()
    st.subheader("Studio settings")
    engine = st.radio(
        "AI Engine",
        ["Google Gemini"],
        help="AI previews are cached for instant demo; live generation "
             "uses the Gemini API.",
    )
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
        """
        <div class="guide-card">
          <div class="gc-title">Atelier Guide</div>
          <ol>
            <li><span>Choose or upload a <b>fabric</b></span></li>
            <li><span>Pick a <b>dress design</b></span></li>
            <li><span>Tap <b>Stitch my dress</b></span></li>
            <li><span>Download and get <b>styling tips</b></span></li>
          </ol>
        </div>
        """,
        unsafe_allow_html=True,
    )

use_gemini = False
use_demo = True  # cached previews; live Gemini when quota available

# ---------------------------------------------------------------------------
# Step 1 & 2: fabric gallery + dress template
# ---------------------------------------------------------------------------
if "selected_fabric" not in st.session_state:
    st.session_state["selected_fabric"] = next(iter(SAMPLE_FABRICS))
if "selected_design" not in st.session_state:
    st.session_state["selected_design"] = next(iter(DRESS_TEMPLATES))

# Visual only: highlight the active swatch + silhouette
st.markdown(
    _selection_css(
        st.session_state["selected_fabric"], st.session_state["selected_design"]
    ),
    unsafe_allow_html=True,
)

left, right = st.columns([1.25, 1], gap="large")

with left:
    with st.container(border=True, key="panel_fabric"):
        section_head("Step 1", "Choose your fabric", "Tap a swatch to select it.")

        gallery = st.columns(len(SAMPLE_FABRICS))
        for col, (name, (filename, tagline)) in zip(gallery, SAMPLE_FABRICS.items()):
            with col:
                thumb = load_image(FABRIC_DIR / filename, max_side=420)
                st.image(thumb, use_container_width=True)
                is_selected = st.session_state["selected_fabric"] == name
                label = f"✓ {name}" if is_selected else name
                if st.button(label, key=f"fabric_{name}", use_container_width=True):
                    st.session_state["selected_fabric"] = name
                    st.rerun()
                st.caption(tidy_tagline(tagline))

        chosen = st.session_state["selected_fabric"]
        fabric_image = load_image(FABRIC_DIR / SAMPLE_FABRICS[chosen][0])
        fabric_label = f"{chosen} — {tidy_tagline(SAMPLE_FABRICS[chosen][1])}"
        weave, season = (tidy_tagline(SAMPLE_FABRICS[chosen][1]).split(", ") + [""])[:2]
        with st.container(key="frame_fabric"):
            st.image(fabric_image, use_container_width=True)
            st.markdown(
                f'<div class="caption-bar"><div>'
                f'<div class="cb-title">{chosen}</div>'
                f'<div class="cb-sub">Weave: {weave} &nbsp;·&nbsp; Season: {season}</div>'
                f'</div><span class="cb-tag">Selected fabric</span></div>',
                unsafe_allow_html=True,
            )

with right:
    with st.container(border=True, key="panel_design"):
        section_head("Step 2", "Dress design",
                     "Your fabric will be stitched into this silhouette.")

        design_cols = st.columns(len(DRESS_TEMPLATES))
        for col, (name, filename) in zip(design_cols, DRESS_TEMPLATES.items()):
            with col:
                thumb = load_image(TEMPLATE_DIR / filename, max_side=420)
                st.image(thumb, use_container_width=True)
                is_selected = st.session_state["selected_design"] == name
                label = f"✓ {name}" if is_selected else name
                if st.button(label, key=f"design_{name}", use_container_width=True):
                    st.session_state["selected_design"] = name
                    st.rerun()

        design_name = st.session_state["selected_design"]
        template_image = load_image(TEMPLATE_DIR / DRESS_TEMPLATES[design_name])
        with st.container(key="frame_design"):
            st.image(template_image, use_container_width=True)
            st.markdown(
                f'<div class="caption-bar"><div>'
                f'<div class="cb-title">{design_name}</div>'
                f'<div class="cb-sub">AI will stitch your fabric into this design</div>'
                f'</div><span class="cb-tag">Silhouette</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown(
            '<div class="promise"><b>Tailor\'s promise:</b> your fabric\'s colours, '
            "motifs and border are preserved and draped naturally over the bodice, "
            "sleeves and skirt of your chosen design.</div>",
            unsafe_allow_html=True,
        )

# ---------------------------------------------------------------------------
# Step 3: AI transformation (studio control bar + centered CTA)
# ---------------------------------------------------------------------------
spacer(1.6)
st.markdown('<div class="step3-head">', unsafe_allow_html=True)
section_head("Step 3", "Stitch your dress")
st.markdown("</div>", unsafe_allow_html=True)

st.markdown(
    f'<div class="studio-bar"><span>Fabric <b>{chosen}</b></span>'
    f'<span class="sep">◆</span><span>Silhouette <b>{design_name}</b></span>'
    f'<span class="sep">◆</span><span>Ready to stitch</span></div>',
    unsafe_allow_html=True,
)

_cta_l, cta_col, _cta_r = st.columns([1, 1.6, 1])
with cta_col:
    stitch_clicked = st.button("Stitch my dress with AI", type="primary")

if stitch_clicked:
    if not api_key.strip():
        st.error(
            "Please enter your Gemini API key in the sidebar first, "
            "then tap Stitch my dress with AI."
        )
    else:
        with st.spinner("Our AI tailor is cutting, draping and stitching your dress…"):
            if use_demo:
                result, error = load_demo_preview(chosen, design_name)
            elif use_gemini:
                result, error = transform_with_gemini(
                    api_key, fabric_image, template_image
                )
            else:
                result, error = transform_with_huggingface(
                    fabric_image, template_image,
                    hf_token=_saved_secret("HF_TOKEN"),
                )
        if error:
            st.error(error)
            st.session_state.pop("result_image", None)
        else:
            st.session_state["result_image"] = result
            st.session_state["result_fabric"] = fabric_image
            st.session_state.pop("stylist_advice", None)
            st.balloons()

# ---------------------------------------------------------------------------
# Step 4: runway reveal (before / after) + download + stylist dossier
# ---------------------------------------------------------------------------
if "result_image" in st.session_state:
    st.markdown('<div class="result-banner">Your stitched dress is ready</div>',
                unsafe_allow_html=True)

    before, after = st.columns(2, gap="large")
    with before:
        with st.container(border=True, key="panel_result_before"):
            st.markdown('<div class="gallery-badge">RAW TEXTILE</div>',
                        unsafe_allow_html=True)
            st.image(
                st.session_state["result_fabric"],
                caption="Before: unstitched fabric",
                use_container_width=True,
            )
    with after:
        with st.container(border=True, key="panel_result_after"):
            st.markdown('<div class="gallery-badge gold">BESPOKE STITCHED</div>',
                        unsafe_allow_html=True)
            st.image(
                st.session_state["result_image"],
                caption="After: your stitched dress",
                use_container_width=True,
            )

    spacer(.6)
    st.download_button(
        "Download my stitched dress",
        data=image_to_bytes(st.session_state["result_image"]),
        file_name="ai-stitchifier-dress.png",
        mime="image/png",
        use_container_width=True,
    )

    spacer(1.4)
    section_head("Step 4", "AI fashion stylist",
                 "Tailoring details chosen to suit this fabric.")
    if "stylist_advice" not in st.session_state:
        if st.button("Get tailoring recommendations", use_container_width=True):
            with st.spinner("Your stylist is studying the fabric…"):
                if use_demo:
                    advice = DEMO_STYLIST_ADVICE[chosen]
                    error = None
                else:
                    advice, error = get_stylist_advice(
                        api_key, st.session_state["result_fabric"]
                    )
            if error:
                st.error(error)
            else:
                st.session_state["stylist_advice"] = advice
                st.rerun()
    else:
        with st.container(border=True, key="stylist_box"):
            st.markdown(
                f'<div class="dossier-head"><div class="monogram">AS</div><div>'
                f'<div class="dh-title">The Tailor\'s Lookbook</div>'
                f'<div class="dh-sub">Personal styling for {chosen}</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
            st.markdown(st.session_state["stylist_advice"])

st.markdown(
    '<div class="footer-note">AI Stitchifier — made for people who love beautiful '
    'fabric. The preview is an artistic visualisation; final results may vary '
    'slightly with fabric and tailor.</div>',
    unsafe_allow_html=True,
)
