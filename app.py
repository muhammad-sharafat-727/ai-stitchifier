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
# ATELIER THEME — single-file CSS architecture
#   Canvas    #F8F6F2  warm alabaster / silk ivory
#   Surface   #FFFFFF  crisp porcelain
#   Border    #E5DFD5  hairline
#   Aubergine #23172B  primary ink + brand
#   Deep      #1E1425  sidebar + hero base
#   Plum      #3D2947  secondary brand
#   Gold      #B08D57  antique champagne accent
#   Gold-lt   #D4BC95  champagne highlight
#   Sand      #EFECE6  soft neutral
#   Stone     #7C7482  secondary text
#   Type: Cormorant Garamond (display) + Plus Jakarta Sans (interface)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500;1,600&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');

      :root {
          --canvas: #F8F6F2;   --surface: #FFFFFF;
          --border: #E5DFD5;   --sand: #EFECE6;
          --aubergine: #23172B; --deep: #1E1425; --plum: #3D2947;
          --gold: #B08D57;     --gold-lt: #D4BC95;
          --stone: #7C7482;    --ink: #23172B;
          --shadow-soft: 0 12px 32px -12px rgba(34, 24, 38, 0.08);
          --shadow-deep: 0 24px 60px -24px rgba(34, 24, 38, 0.18);
      }

      /* ---------- Base ---------- */
      html, body, [class*="css"] {
          font-family: 'Plus Jakarta Sans', sans-serif;
          -webkit-font-smoothing: antialiased;
          -moz-osx-font-smoothing: grayscale;
      }
      .stApp {
          background-color: var(--canvas);
          background-image:
              radial-gradient(circle at 12% 0%, rgba(176, 141, 87, 0.06) 0%, transparent 42%),
              radial-gradient(circle at 88% 100%, rgba(35, 23, 43, 0.04) 0%, transparent 44%);
      }
      header[data-testid="stHeader"] { background: transparent; }
      .stApp, .stApp [data-testid="stMarkdownContainer"] p,
      .stApp [data-testid="stMarkdownContainer"] li {
          color: var(--ink);
      }
      [data-testid="stCaptionContainer"],
      [data-testid="stCaptionContainer"] p {
          color: var(--stone) !important;
          font-size: 0.78rem;
          text-align: center;
          font-weight: 400;
          letter-spacing: 0.01em;
      }
      #MainMenu, footer { visibility: hidden; }
      .block-container {
          padding-top: 1.8rem;
          max-width: 1260px;
          padding-bottom: 2rem;
      }

      /* ---------- Headings ---------- */
      h2, h3 {
          font-family: 'Cormorant Garamond', serif !important;
          color: var(--ink) !important;
          font-weight: 600 !important;
          letter-spacing: -0.005em;
      }
      .section-head {
          margin: 0 0 1.2rem;
          text-align: left;
      }
      .section-head .step {
          display: inline-block;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.65rem;
          font-weight: 700;
          letter-spacing: 0.18em;
          text-transform: uppercase;
          color: var(--gold);
          padding: 0.35rem 0.8rem;
          background: rgba(176, 141, 87, 0.08);
          border: 1px solid rgba(176, 141, 87, 0.25);
          border-radius: 100px;
          margin-bottom: 0.65rem;
      }
      .section-head h3 {
          margin: 0;
          padding: 0;
          font-size: 1.95rem;
          line-height: 1.15;
          color: var(--aubergine);
      }
      .section-head p {
          margin: 0.4rem 0 0;
          color: var(--stone);
          font-size: 0.88rem;
          font-weight: 400;
          line-height: 1.5;
      }

      /* ---------- HERO — Editorial Runway Header ---------- */
      .hero-editorial {
          position: relative;
          background: linear-gradient(135deg, #1E1425 0%, #23172B 42%, #2A1B32 100%);
          color: #F8F6F2;
          border-radius: 18px;
          padding: 3.5rem 3.2rem 3rem;
          margin-bottom: 1.6rem;
          overflow: hidden;
          box-shadow:
              0 32px 64px -32px rgba(30, 20, 37, 0.7),
              inset 0 1px 0 rgba(212, 188, 149, 0.12);
      }
      .hero-editorial::before {
          content: "";
          position: absolute;
          top: 0;
          left: 0;
          right: 0;
          height: 2px;
          background: linear-gradient(
              90deg,
              transparent 0%,
              rgba(176, 141, 87, 0.4) 15%,
              #D4BC95 50%,
              rgba(176, 141, 87, 0.4) 85%,
              transparent 100%
          );
      }
      .hero-editorial::after {
          content: "";
          position: absolute;
          inset: 0;
          background-image:
              radial-gradient(circle at 82% 18%, rgba(176, 141, 87, 0.10) 0%, transparent 42%),
              radial-gradient(circle at 8% 92%, rgba(176, 141, 87, 0.06) 0%, transparent 40%);
          pointer-events: none;
      }
      .hero-badge {
          display: inline-flex;
          align-items: center;
          gap: 0.6rem;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.65rem;
          font-weight: 700;
          letter-spacing: 0.22em;
          text-transform: uppercase;
          color: var(--gold-lt);
          background: rgba(176, 141, 87, 0.10);
          border: 1px solid rgba(176, 141, 87, 0.30);
          padding: 0.5rem 1.1rem;
          border-radius: 100px;
          margin-bottom: 1.6rem;
          backdrop-filter: blur(10px);
          -webkit-backdrop-filter: blur(10px);
      }
      .hero-badge-dot {
          width: 6px;
          height: 6px;
          border-radius: 50%;
          background: var(--gold-lt);
          box-shadow: 0 0 8px rgba(212, 188, 149, 0.8);
          flex-shrink: 0;
      }
      .hero-title {
          font-family: 'Cormorant Garamond', serif;
          font-size: clamp(2.8rem, 5.2vw, 4.6rem);
          font-weight: 500;
          line-height: 1.04;
          letter-spacing: -0.01em;
          margin: 0 0 1.2rem;
          color: #FFFFFF;
      }
      .hero-title em {
          font-style: italic;
          color: var(--gold-lt);
          font-weight: 400;
      }
      .hero-lead {
          margin: 0 0 2rem;
          max-width: 580px;
          color: #C9BDD2;
          font-weight: 300;
          font-size: 1.02rem;
          line-height: 1.7;
      }
      .hero-pillars {
          display: grid;
          grid-template-columns: repeat(3, 1fr);
          gap: 0;
          border-top: 1px solid rgba(212, 188, 149, 0.18);
          padding-top: 1.6rem;
          position: relative;
          z-index: 1;
      }
      .pillar {
          padding: 0.4rem 1.6rem;
          border-right: 1px solid rgba(212, 188, 149, 0.14);
      }
      .pillar:first-child { padding-left: 0; }
      .pillar:last-child { border-right: none; }
      .pillar-icon {
          color: var(--gold-lt);
          font-size: 0.7rem;
          margin-bottom: 0.5rem;
          opacity: 0.8;
      }
      .pillar-title {
          font-family: 'Cormorant Garamond', serif;
          font-size: 1.15rem;
          font-weight: 600;
          color: #FFFFFF;
          margin-bottom: 0.2rem;
          line-height: 1.25;
      }
      .pillar-desc {
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.8rem;
          color: #A99BB3;
          line-height: 1.5;
          font-weight: 300;
      }
      @media (max-width: 820px) {
          .hero-editorial { padding: 2.4rem 1.6rem; }
          .hero-pillars { grid-template-columns: 1fr; gap: 1rem; }
          .pillar { border-right: none; padding: 0; }
      }

      /* ---------- STEPPER TIMELINE ---------- */
      .timeline {
          display: grid;
          grid-template-columns: repeat(4, 1fr);
          background: var(--surface);
          border: 1px solid var(--border);
          border-radius: 14px;
          margin: 0 0 1.8rem;
          overflow: hidden;
          box-shadow: var(--shadow-soft);
      }
      .tl-step {
          display: flex;
          align-items: center;
          gap: 0.9rem;
          padding: 1.15rem 1.3rem;
          position: relative;
      }
      .tl-step:not(:last-child)::after {
          content: "";
          position: absolute;
          right: 0;
          top: 22%;
          bottom: 22%;
          width: 1px;
          background: linear-gradient(180deg, transparent, var(--border), transparent);
      }
      .tl-badge {
          flex: 0 0 36px;
          width: 36px;
          height: 36px;
          border-radius: 50%;
          background: var(--surface);
          border: 1.5px solid var(--gold);
          color: var(--gold);
          display: grid;
          place-items: center;
          font-family: 'Cormorant Garamond', serif;
          font-size: 1.05rem;
          font-weight: 700;
          position: relative;
      }
      .tl-badge::after {
          content: "";
          position: absolute;
          inset: -4px;
          border-radius: 50%;
          border: 1px solid rgba(176, 141, 87, 0.22);
      }
      .tl-text { min-width: 0; }
      .tl-title {
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.84rem;
          font-weight: 600;
          color: var(--aubergine);
          line-height: 1.25;
      }
      .tl-desc {
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.72rem;
          font-weight: 400;
          color: var(--stone);
          margin-top: 0.1rem;
      }
      @media (max-width: 820px) {
          .timeline { grid-template-columns: 1fr 1fr; }
          .tl-step:nth-child(2)::after { display: none; }
          .tl-step:nth-child(1),
          .tl-step:nth-child(2) { border-bottom: 1px solid var(--border); }
      }

      /* ---------- PANELS: st.container(border=True, key="panel_*") ---------- */
      div[class*="st-key-panel_"] {
          background: var(--surface) !important;
          border: 1px solid var(--border) !important;
          border-radius: 16px !important;
          padding: 1.6rem !important;
          box-sizing: border-box;
          box-shadow: var(--shadow-soft) !important;
          position: relative;
      }
      /* Subtle gold top hairline on the fabric & design panels */
      div[class*="st-key-panel_fabric"]::before,
      div[class*="st-key-panel_design"]::before {
          content: "";
          position: absolute;
          top: 0;
          left: 1.6rem;
          right: 1.6rem;
          height: 1px;
          background: linear-gradient(90deg, transparent, rgba(176, 141, 87, 0.45), transparent);
      }

      /* Stylist dossier panel */
      div[class*="st-key-stylist_box"] {
          background: linear-gradient(180deg, #FFFFFF 0%, #FAF7F2 100%) !important;
          border: 1px solid var(--border) !important;
          border-left: 4px solid var(--gold) !important;
          border-radius: 8px !important;
          padding: 2rem 2.2rem !important;
          box-shadow: var(--shadow-soft) !important;
          position: relative;
      }
      div[class*="st-key-stylist_box"]::before {
          content: "✦  ATELIER STYLIST DOSSIER";
          display: block;
          font-family: 'Cormorant Garamond', serif;
          font-size: 1.2rem;
          font-weight: 600;
          color: var(--aubergine);
          letter-spacing: 0.02em;
          margin-bottom: 1.2rem;
          padding-bottom: 0.8rem;
          border-bottom: 1px solid var(--border);
      }
      div[class*="st-key-stylist_box"] h3 {
          font-family: 'Plus Jakarta Sans', sans-serif !important;
          font-size: 0.7rem !important;
          font-weight: 700 !important;
          letter-spacing: 0.15em;
          text-transform: uppercase;
          color: var(--gold) !important;
          margin: 1.8rem 0 0.6rem !important;
          display: flex;
          align-items: center;
          gap: 0.55rem;
      }
      div[class*="st-key-stylist_box"] h3:first-of-type {
          margin-top: 0 !important;
      }
      div[class*="st-key-stylist_box"] h3::before {
          content: "◆";
          font-size: 0.42rem;
          color: var(--gold);
          flex-shrink: 0;
      }
      div[class*="st-key-stylist_box"] p {
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.9rem;
          line-height: 1.7;
          color: #2B2033;
          margin: 0 0 0.4rem;
      }

      /* Top-row equal-height columns */
      [data-testid="stColumn"] > [data-testid="stVerticalBlock"] { height: 100%; }
      [data-testid="stElementContainer"]:has(> div[class*="st-key-panel_"]),
      [data-testid="stLayoutWrapper"]:has(> div[class*="st-key-panel_"]) { height: 100%; }
      div[class*="st-key-panel_fabric"],
      div[class*="st-key-panel_design"] { height: 100%; }

      /* ---------- IMAGES ---------- */
      [data-testid="stImage"] img {
          border-radius: 8px;
          border: 1px solid var(--border);
      }
      [data-testid="stImageCaption"] {
          text-align: center;
          color: var(--stone);
          font-weight: 400;
          font-size: 0.78rem;
          padding-top: 0.45rem;
      }
      /* Gallery thumbnails inside panels: identical portrait frames */
      div[class*="st-key-panel_"] [data-testid="stHorizontalBlock"] [data-testid="stImage"] img {
          width: 100% !important;
          height: auto !important;
          aspect-ratio: 3 / 4;
          object-fit: cover;
          border-radius: 8px;
      }
      /* Before / after: identical frames, full image visible */
      div[class*="st-key-panel_result"] [data-testid="stImage"] img {
          width: 100% !important;
          height: auto !important;
          aspect-ratio: 4 / 5;
          object-fit: contain;
          background: #FAF8F5;
          border-radius: 8px;
      }

      /* ---------- SELECTION MARKERS (fabric / design active state) ---------- */
      .sel-marker {
          display: block;
          height: 0;
          overflow: hidden;
          position: absolute;
          width: 0;
          opacity: 0;
          pointer-events: none;
      }
      [data-testid="stColumn"]:has(.sel-fabric) button,
      [data-testid="stColumn"]:has(.sel-design) button {
          background: linear-gradient(135deg, #23172B 0%, #3D2947 100%) !important;
          color: #F8F6F2 !important;
          border: 1.5px solid var(--gold) !important;
          box-shadow:
              0 10px 22px -10px rgba(35, 23, 43, 0.55),
              inset 0 1px 0 rgba(212, 188, 149, 0.18) !important;
          transform: translateY(-2px);
          font-weight: 600;
      }
      [data-testid="stColumn"]:has(.sel-fabric) button p,
      [data-testid="stColumn"]:has(.sel-design) button p {
          color: #F8F6F2 !important;
          font-weight: 600;
      }
      [data-testid="stColumn"]:has(.sel-fabric) button:hover,
      [data-testid="stColumn"]:has(.sel-design) button:hover {
          border-color: var(--gold-lt) !important;
          box-shadow:
              0 14px 28px -10px rgba(35, 23, 43, 0.6),
              inset 0 1px 0 rgba(212, 188, 149, 0.25) !important;
      }

      /* ---------- ATELIER INSPECTION FRAMES (main preview stage) ---------- */
      div[class*="st-key-fabric_main_preview"],
      div[class*="st-key-design_main_preview"] {
          gap: 0 !important;
          border: 1px solid var(--border);
          border-radius: 14px;
          overflow: hidden;
          background: var(--surface);
          box-shadow: var(--shadow-soft);
          margin-top: 1.1rem;
      }
      div[class*="st-key-fabric_main_preview"] [data-testid="stImage"] img,
      div[class*="st-key-design_main_preview"] [data-testid="stImage"] img {
          border-radius: 0 !important;
          border: none !important;
          display: block;
          width: 100% !important;
          aspect-ratio: 4 / 5;
          object-fit: cover;
      }
      .inspection-bar {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 1rem;
          padding: 1rem 1.4rem;
          background: linear-gradient(180deg, #FFFFFF 0%, #FAF8F5 100%);
          border-top: 1px solid var(--border);
      }
      .inspection-eyebrow {
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.58rem;
          font-weight: 700;
          letter-spacing: 0.18em;
          text-transform: uppercase;
          color: var(--gold);
          margin-bottom: 0.15rem;
      }
      .inspection-name {
          font-family: 'Cormorant Garamond', serif;
          font-size: 1.35rem;
          font-weight: 600;
          color: var(--aubergine);
          line-height: 1.2;
      }
      .inspection-tag {
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.7rem;
          font-weight: 500;
          color: var(--stone);
          background: var(--sand);
          padding: 0.35rem 0.75rem;
          border-radius: 100px;
          border: 1px solid var(--border);
          white-space: nowrap;
      }

      /* Tailor's promise callout */
      .tailor-promise {
          margin-top: 0.9rem;
          padding: 0.9rem 1.1rem;
          background: linear-gradient(90deg, rgba(176, 141, 87, 0.07), rgba(176, 141, 87, 0.02));
          border-left: 3px solid var(--gold);
          border-radius: 0 6px 6px 0;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.84rem;
          line-height: 1.6;
          color: #4A3E52;
      }
      .tailor-promise b {
          color: var(--aubergine);
          font-weight: 600;
      }

      /* ---------- BUTTONS ---------- */
      div.stButton > button {
          min-height: 3.1rem;
          padding: 0.45rem 0.6rem;
          line-height: 1.25;
          border-radius: 10px;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-weight: 500;
          font-size: 0.84rem;
          border: 1px solid var(--border);
          color: var(--ink);
          background: var(--surface);
          transition:
              border-color 0.25s cubic-bezier(0.4, 0, 0.2, 1),
              color 0.25s ease,
              background 0.25s ease,
              transform 0.25s cubic-bezier(0.4, 0, 0.2, 1),
              box-shadow 0.25s ease;
      }
      div.stButton > button p {
          text-align: center;
          margin: 0;
      }
      div.stButton > button:hover {
          border-color: var(--gold);
          color: var(--plum);
          background: #FBF8F2;
      }
      div.stButton > button:focus-visible {
          outline: 2px solid var(--gold);
          outline-offset: 2px;
      }
      /* Primary CTA — luxury tactile */
      div[data-testid="stButton"]:has(button[kind="primary"]) {
          display: flex;
          justify-content: center;
      }
      div.stButton > button[kind="primary"] {
          width: 100% !important;
          max-width: 520px !important;
          min-height: 4rem;
          padding: 1.1rem 2.4rem;
          background: linear-gradient(135deg, #23172B 0%, #3D2947 50%, #23172B 100%);
          background-size: 200% 200%;
          border: 1px solid var(--gold);
          color: #F8F6F2;
          font-family: 'Cormorant Garamond', serif;
          font-size: 1.35rem;
          font-weight: 600;
          letter-spacing: 0.03em;
          box-shadow:
              0 18px 40px -18px rgba(35, 23, 43, 0.65),
              inset 0 1px 0 rgba(212, 188, 149, 0.2);
          transition:
              background-position 0.5s cubic-bezier(0.4, 0, 0.2, 1),
              border-color 0.3s ease,
              box-shadow 0.35s ease,
              transform 0.25s cubic-bezier(0.4, 0, 0.2, 1);
      }
      div.stButton > button[kind="primary"]:hover {
          background-position: 100% 100%;
          border-color: var(--gold-lt);
          color: #FFFFFF;
          box-shadow:
              0 22px 52px -18px rgba(35, 23, 43, 0.72),
              0 0 0 1px rgba(176, 141, 87, 0.35),
              inset 0 1px 0 rgba(212, 188, 149, 0.3);
          transform: translateY(-1px);
      }
      div.stButton > button[kind="primary"]:active {
          transform: translateY(0);
      }
      /* Download button — gold accent */
      div.stDownloadButton > button {
          width: 100%;
          min-height: 3.4rem;
          border-radius: 10px;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-weight: 600;
          font-size: 0.9rem;
          letter-spacing: 0.02em;
          background: linear-gradient(135deg, #B08D57 0%, #94733F 100%);
          border: 1px solid var(--gold);
          color: #FFFFFF;
          box-shadow: 0 10px 26px -14px rgba(176, 141, 87, 0.65);
          transition:
              background 0.3s ease,
              border-color 0.3s ease,
              transform 0.25s cubic-bezier(0.4, 0, 0.2, 1),
              box-shadow 0.3s ease;
      }
      div.stDownloadButton > button:hover {
          background: linear-gradient(135deg, #C4A06A 0%, #A8844F 100%);
          border-color: var(--gold-lt);
          color: #FFFFFF;
          transform: translateY(-1px);
          box-shadow: 0 14px 32px -14px rgba(176, 141, 87, 0.75);
      }

      /* ---------- RESULT GALLERY ---------- */
      div[class*="st-key-panel_result_before"],
      div[class*="st-key-panel_result_after"] {
          position: relative;
          overflow: hidden;
      }
      div[class*="st-key-panel_result_before"]::before {
          content: "RAW TEXTILE";
          position: absolute;
          top: 1.7rem;
          left: 1.7rem;
          z-index: 10;
          background: rgba(35, 23, 43, 0.88);
          color: var(--gold-lt);
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.58rem;
          font-weight: 700;
          letter-spacing: 0.16em;
          padding: 0.4rem 0.8rem;
          border-radius: 100px;
          border: 1px solid rgba(176, 141, 87, 0.4);
          backdrop-filter: blur(8px);
          -webkit-backdrop-filter: blur(8px);
      }
      div[class*="st-key-panel_result_after"]::before {
          content: "BESPOKE STITCHED";
          position: absolute;
          top: 1.7rem;
          left: 1.7rem;
          z-index: 10;
          background: rgba(176, 141, 87, 0.92);
          color: #FFFFFF;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.58rem;
          font-weight: 700;
          letter-spacing: 0.16em;
          padding: 0.4rem 0.8rem;
          border-radius: 100px;
          border: 1px solid rgba(212, 188, 149, 0.6);
          backdrop-filter: blur(8px);
          -webkit-backdrop-filter: blur(8px);
      }

      /* Result banner */
      .result-banner {
          display: flex;
          align-items: center;
          gap: 1.4rem;
          margin: 2.2rem 0 1.4rem;
          font-family: 'Cormorant Garamond', serif;
          font-size: 2rem;
          font-weight: 600;
          color: var(--aubergine);
          letter-spacing: -0.01em;
      }
      .result-banner::before,
      .result-banner::after {
          content: "";
          flex: 1;
          height: 1px;
          background: linear-gradient(90deg, transparent, var(--gold-lt), transparent);
      }

      /* Ornamental divider */
      .ornament-divider {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 1rem;
          margin: 2.4rem 0 1.6rem;
          color: var(--gold);
          font-size: 0.7rem;
      }
      .ornament-divider::before,
      .ornament-divider::after {
          content: "";
          flex: 1;
          max-width: 220px;
          height: 1px;
          background: linear-gradient(90deg, transparent, var(--border));
      }
      .ornament-divider::after {
          background: linear-gradient(90deg, var(--border), transparent);
      }

      /* ---------- SIDEBAR — Dark Atelier Drawer ---------- */
      section[data-testid="stSidebar"] {
          background: var(--deep);
          border-right: 1px solid rgba(176, 141, 87, 0.18);
          position: relative;
      }
      section[data-testid="stSidebar"]::before {
          content: "";
          position: absolute;
          top: 0;
          left: 0;
          right: 0;
          height: 2px;
          background: linear-gradient(90deg, transparent, var(--gold), transparent);
          z-index: 10;
      }
      section[data-testid="stSidebar"] * {
          color: #E9E1EE !important;
      }
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
          color: #A99BB3 !important;
          text-align: left;
          font-size: 0.76rem;
      }
      section[data-testid="stSidebar"] hr {
          border-color: rgba(255, 255, 255, 0.1) !important;
          margin: 1.2rem 0 !important;
      }
      section[data-testid="stSidebar"] h3 {
          font-family: 'Plus Jakarta Sans', sans-serif !important;
          font-size: 0.78rem !important;
          font-weight: 700 !important;
          letter-spacing: 0.12em;
          text-transform: uppercase;
          color: var(--gold-lt) !important;
          margin-bottom: 0.6rem !important;
      }
      section[data-testid="stSidebar"] input {
          background: rgba(255, 255, 255, 0.05) !important;
          border-radius: 8px !important;
          border: 1px solid rgba(176, 141, 87, 0.28) !important;
          color: #F8F6F2 !important;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.84rem;
          padding: 0.6rem 0.8rem !important;
          transition: border-color 0.25s ease, box-shadow 0.25s ease;
      }
      section[data-testid="stSidebar"] input:focus {
          border-color: var(--gold) !important;
          box-shadow: 0 0 0 2px rgba(176, 141, 87, 0.25) !important;
          outline: none !important;
      }
      /* Radio group */
      section[data-testid="stSidebar"] [role="radiogroup"] {
          gap: 0.5rem;
      }
      section[data-testid="stSidebar"] [role="radiogroup"] label {
          background: rgba(255, 255, 255, 0.03);
          border: 1px solid rgba(176, 141, 87, 0.18);
          border-radius: 8px;
          padding: 0.55rem 0.8rem;
          transition: border-color 0.2s ease, background 0.2s ease;
      }
      section[data-testid="stSidebar"] [role="radiogroup"] label:hover {
          border-color: rgba(176, 141, 87, 0.45);
          background: rgba(176, 141, 87, 0.08);
      }
      section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
          border-color: var(--gold);
          background: rgba(176, 141, 87, 0.12);
      }
      section[data-testid="stSidebar"] .side-logo {
          font-family: 'Cormorant Garamond', serif;
          font-size: 1.9rem;
          font-weight: 700;
          line-height: 1.05;
          color: #FFFFFF !important;
          letter-spacing: -0.01em;
      }
      section[data-testid="stSidebar"] .side-logo em {
          color: var(--gold-lt);
          font-style: italic;
          font-weight: 400;
      }

      /* Atelier guide card */
      .atelier-guide {
          background: rgba(176, 141, 87, 0.06);
          border: 1px solid rgba(176, 141, 87, 0.2);
          border-radius: 12px;
          padding: 1.2rem 1.1rem;
          margin-top: 0.4rem;
      }
      .guide-title {
          font-family: 'Cormorant Garamond', serif;
          font-size: 1.15rem;
          font-weight: 600;
          color: var(--gold-lt) !important;
          margin-bottom: 0.9rem;
          letter-spacing: 0.02em;
      }
      .guide-item {
          display: flex;
          align-items: center;
          gap: 0.7rem;
          padding: 0.5rem 0;
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.8rem;
          color: #E9E1EE;
          border-bottom: 1px solid rgba(255, 255, 255, 0.06);
      }
      .guide-item:last-child { border-bottom: none; }
      .guide-num {
          width: 22px;
          height: 22px;
          border-radius: 50%;
          border: 1px solid rgba(176, 141, 87, 0.5);
          display: grid;
          place-items: center;
          font-size: 0.68rem;
          font-weight: 700;
          color: var(--gold-lt) !important;
          flex-shrink: 0;
      }

      /* ---------- FOOTER ---------- */
      .footer-note {
          text-align: center;
          color: var(--stone);
          font-family: 'Plus Jakarta Sans', sans-serif;
          font-size: 0.76rem;
          font-weight: 300;
          padding: 2rem 0 0.8rem;
          margin-top: 2rem;
          border-top: 1px solid var(--border);
          line-height: 1.6;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# HERO — Editorial Runway Header + Stepper Timeline
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero-editorial">
      <div class="hero-badge">
        <span class="hero-badge-dot"></span>
        BESPOKE VIRTUAL ATELIER
      </div>
      <h1 class="hero-title">
        See your fabric <em>stitched</em><br>before you buy.
      </h1>
      <p class="hero-lead">
        Choose an unstitched fabric and a dress design. Our AI tailor drapes it
        into a finished outfit, keeping your colours, prints and borders true,
        in under a minute.
      </p>
      <div class="hero-pillars">
        <div class="pillar">
          <div class="pillar-icon">✦</div>
          <div class="pillar-title">Realistic Stitched Preview</div>
          <div class="pillar-desc">Fabric draped over bodice, sleeves and skirt</div>
        </div>
        <div class="pillar">
          <div class="pillar-icon">✦</div>
          <div class="pillar-title">True Colours &amp; Prints</div>
          <div class="pillar-desc">Motifs and borders stay faithful</div>
        </div>
        <div class="pillar">
          <div class="pillar-icon">✦</div>
          <div class="pillar-title">Stylist Advice</div>
          <div class="pillar-desc">Neckline, trouser and dupatta suggestions</div>
        </div>
      </div>
    </div>

    <div class="timeline">
      <div class="tl-step">
        <div class="tl-badge">1</div>
        <div class="tl-text">
          <div class="tl-title">Choose Fabric</div>
          <div class="tl-desc">5 curated fabrics</div>
        </div>
      </div>
      <div class="tl-step">
        <div class="tl-badge">2</div>
        <div class="tl-text">
          <div class="tl-title">Pick a Design</div>
          <div class="tl-desc">Angrakha, Kurti or Maxi</div>
        </div>
      </div>
      <div class="tl-step">
        <div class="tl-badge">3</div>
        <div class="tl-text">
          <div class="tl-title">AI Stitches It</div>
          <div class="tl-desc">One tap</div>
        </div>
      </div>
      <div class="tl-step">
        <div class="tl-badge">4</div>
        <div class="tl-text">
          <div class="tl-title">Preview &amp; Style</div>
          <div class="tl-desc">Download and tips</div>
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar: API key + engine switch (logic unchanged, visuals enhanced)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="side-logo">AI Stitchifier<em>.</em></div>', unsafe_allow_html=True)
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
        <div class="atelier-guide">
          <div class="guide-title">Atelier Guide</div>
          <div class="guide-item">
            <span class="guide-num">1</span>
            <span>Choose or upload a fabric</span>
          </div>
          <div class="guide-item">
            <span class="guide-num">2</span>
            <span>Pick a dress design</span>
          </div>
          <div class="guide-item">
            <span class="guide-num">3</span>
            <span>Tap <b>Stitch my dress</b></span>
          </div>
          <div class="guide-item">
            <span class="guide-num">4</span>
            <span>Download &amp; get styling tips</span>
          </div>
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
                if is_selected:
                    st.markdown(
                        '<span class="sel-marker sel-fabric"></span>',
                        unsafe_allow_html=True,
                    )
                if st.button(label, key=f"fabric_{name}", use_container_width=True):
                    st.session_state["selected_fabric"] = name
                    st.rerun()
                st.caption(tidy_tagline(tagline))

        chosen = st.session_state["selected_fabric"]
        fabric_image = load_image(FABRIC_DIR / SAMPLE_FABRICS[chosen][0])

        # Atelier Inspection Frame — selected fabric preview
        with st.container(key="fabric_main_preview"):
            st.image(fabric_image, use_container_width=True)
            st.markdown(
                f"""
                <div class="inspection-bar">
                  <div>
                    <div class="inspection-eyebrow">Selected Fabric</div>
                    <div class="inspection-name">{chosen}</div>
                  </div>
                  <span class="inspection-tag">{tidy_tagline(SAMPLE_FABRICS[chosen][1])}</span>
                </div>
                """,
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
                if is_selected:
                    st.markdown(
                        '<span class="sel-marker sel-design"></span>',
                        unsafe_allow_html=True,
                    )
                if st.button(label, key=f"design_{name}", use_container_width=True):
                    st.session_state["selected_design"] = name
                    st.rerun()

        design_name = st.session_state["selected_design"]
        template_image = load_image(TEMPLATE_DIR / DRESS_TEMPLATES[design_name])

        # Atelier Inspection Frame — selected silhouette preview
        with st.container(key="design_main_preview"):
            st.image(template_image, use_container_width=True)
            st.markdown(
                f"""
                <div class="inspection-bar">
                  <div>
                    <div class="inspection-eyebrow">Selected Silhouette</div>
                    <div class="inspection-name">{design_name}</div>
                  </div>
                  <span class="inspection-tag">Bespoke Cut</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown(
            '<div class="tailor-promise"><b>Tailor\'s promise:</b> your fabric\'s '
            'colours, motifs and border are preserved and draped naturally over '
            'the bodice, sleeves and skirt of your chosen design.</div>',
            unsafe_allow_html=True,
        )

# ---------------------------------------------------------------------------
# Step 3: AI transformation
# ---------------------------------------------------------------------------
st.markdown('<div class="ornament-divider"><span>✦</span></div>', unsafe_allow_html=True)
section_head("Step 3", "Stitch your dress")

if st.button("Stitch my dress with AI", type="primary"):
    if not api_key.strip():
        st.error(
            "Please enter your Gemini API key in the sidebar first, "
            "then tap Stitch my dress with AI."
        )
    else:
        with st.spinner("Our atelier is cutting, draping and stitching your dress…"):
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
# Step 4: before / after + download + AI stylist
# ---------------------------------------------------------------------------
if "result_image" in st.session_state:
    st.markdown('<div class="result-banner">Your stitched dress is ready</div>',
                unsafe_allow_html=True)

    before, after = st.columns(2, gap="large")
    with before:
        with st.container(border=True, key="panel_result_before"):
            st.image(
                st.session_state["result_fabric"],
                use_container_width=True,
            )
    with after:
        with st.container(border=True, key="panel_result_after"):
            st.image(
                st.session_state["result_image"],
                use_container_width=True,
            )

    spacer(0.8)
    st.download_button(
        "Download my stitched dress",
        data=image_to_bytes(st.session_state["result_image"]),
        file_name="ai-stitchifier-dress.png",
        mime="image/png",
        use_container_width=True,
    )

    spacer(1.6)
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
            st.markdown(st.session_state["stylist_advice"])

st.markdown(
    '<div class="footer-note">AI Stitchifier — made for people who love beautiful '
    'fabric. The preview is an artistic visualisation; final results may vary '
    'slightly with fabric and tailor.</div>',
    unsafe_allow_html=True,
)
