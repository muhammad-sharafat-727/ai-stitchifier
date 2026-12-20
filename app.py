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


def section_head(step, title, hint="", center=False):
    """Consistent heading block used by every step."""
    hint_html = f"<p>{hint}</p>" if hint else ""
    cls = "section-head center" if center else "section-head"
    st.markdown(
        f'<div class="{cls}"><span class="step">{step}</span>'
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
# EDITORIAL ATELIER THEME — single-file CSS
#
#   Palette
#     Ivory canvas   #FAF7F2   warm paper base
#     Porcelain      #FFFFFF   panels + surfaces
#     Hairline       #E7DFD3   borders, dividers
#     Soft cream     #F3EDE4   subtle fills, tags
#     Ink            #1C1917   primary text
#     Ink soft       #57534E   secondary text
#     Muted          #78716C   tertiary text
#     Oxblood        #6B1E2E   primary accent
#     Oxblood hover  #8B2438
#     Champagne      #B8935A   gold accent
#     Gold soft      #D4B98A
#     Sidebar        #1A1614   deep warm charcoal
#
#   Type
#     Display  Playfair Display  (editorial serif)
#     UI       Inter             (clean sans)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500;1,600&family=Inter:wght@300;400;500;600;700&family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200&display=swap');

      :root {
          --bg: #FAF7F2;
          --bg-soft: #F3EDE4;
          --surface: #FFFFFF;
          --border: #E7DFD3;
          --ink: #1C1917;
          --ink-soft: #57534E;
          --muted: #78716C;
          --accent: #6B1E2E;
          --accent-hover: #8B2438;
          --gold: #B8935A;
          --gold-soft: #D4B98A;
          --sidebar-bg: #1A1614;
          --shadow-sm: 0 1px 2px rgba(28, 25, 23, 0.04), 0 4px 16px rgba(28, 25, 23, 0.05);
          --shadow-md: 0 2px 4px rgba(28, 25, 23, 0.05), 0 12px 32px rgba(28, 25, 23, 0.08);
      }

      /* ---------- Base ---------- */
      html, body, [class*="css"] {
          font-family: 'Inter', sans-serif;
          -webkit-font-smoothing: antialiased;
          -moz-osx-font-smoothing: grayscale;
      }
      .stApp { background: var(--bg); }
      .stApp, .stApp p, .stApp li { color: var(--ink); }
      footer { visibility: hidden; }
      .block-container {
          padding-top: 2rem;
          padding-bottom: 3rem;
          max-width: 1120px;
      }
      [data-testid="stCaptionContainer"],
      [data-testid="stCaptionContainer"] p {
          color: var(--muted) !important;
          font-size: 0.75rem;
          text-align: center;
          font-weight: 400;
          letter-spacing: 0.01em;
      }

      /* ---------- Header + Toolbar (fully visible, dark ink icons) ---------- */
      header[data-testid="stHeader"] {
          background: var(--bg) !important;
          border-bottom: 1px solid transparent;
          color: var(--ink) !important;
      }

      [data-testid="stToolbar"],
      [data-testid="stToolbarActions"],
      [data-testid="stDecoration"] {
          background: transparent !important;
          color: var(--ink) !important;
          opacity: 1 !important;
          visibility: visible !important;
      }
      [data-testid="stToolbar"] {
          right: 0.75rem !important;
          top: 0.5rem !important;
          display: flex !important;
      }

      /* All header / toolbar buttons */
      header[data-testid="stHeader"] button,
      header[data-testid="stHeader"] [role="button"],
      [data-testid="stToolbar"] button,
      [data-testid="stToolbar"] [role="button"],
      [data-testid="stToolbarActions"] button,
      [data-testid="baseButton-header"],
      [data-testid="baseButton-headerNoPadding"],
      [data-testid="stAppDeployButton"],
      [data-testid="manage-app-button"],
      [data-testid="stMainMenu"] {
          visibility: visible !important;
          opacity: 1 !important;
          color: var(--ink) !important;
          -webkit-text-fill-color: var(--ink) !important;
          background: transparent !important;
          border: 1px solid transparent !important;
          border-radius: 6px !important;
          transition: background 0.18s ease, border-color 0.18s ease;
      }

      header[data-testid="stHeader"] button:hover,
      [data-testid="stToolbar"] button:hover,
      [data-testid="stToolbarActions"] button:hover,
      [data-testid="baseButton-header"]:hover,
      [data-testid="baseButton-headerNoPadding"]:hover,
      [data-testid="stAppDeployButton"]:hover,
      [data-testid="manage-app-button"]:hover,
      [data-testid="stMainMenu"]:hover {
          background: var(--bg-soft) !important;
          border-color: var(--border) !important;
          color: var(--ink) !important;
      }

      /* SVG icons inside header — override inline opacity / light fills */
      header[data-testid="stHeader"] svg,
      header[data-testid="stHeader"] svg *,
      [data-testid="stToolbar"] svg,
      [data-testid="stToolbar"] svg *,
      [data-testid="stToolbarActions"] svg,
      [data-testid="stToolbarActions"] svg *,
      [data-testid="stAppDeployButton"] svg,
      [data-testid="stAppDeployButton"] svg *,
      [data-testid="stMainMenu"] svg,
      [data-testid="stMainMenu"] svg * {
          color: var(--ink) !important;
          fill: var(--ink) !important;
          stroke: var(--ink) !important;
          fill-opacity: 1 !important;
          stroke-opacity: 1 !important;
          opacity: 1 !important;
          visibility: visible !important;
      }

      /* Material Symbols icons — MUST keep icon font, never Inter */
      [data-testid="stIconMaterial"],
      span[data-testid="stIconMaterial"],
      .material-symbols-rounded,
      [data-testid="stToolbar"] .material-symbols-rounded,
      [data-testid="stHeader"] .material-symbols-rounded,
      [data-testid="stMainMenu"] .material-symbols-rounded {
          font-family: 'Material Symbols Rounded', 'Material Icons', sans-serif !important;
          color: var(--ink) !important;
          -webkit-text-fill-color: var(--ink) !important;
          fill: var(--ink) !important;
          opacity: 1 !important;
          visibility: visible !important;
          font-variation-settings: 'FILL' 0, 'wght' 500, 'GRAD' 0, 'opsz' 24 !important;
          -webkit-font-feature-settings: 'liga' !important;
          font-feature-settings: 'liga' !important;
      }

      /* Toolbar text labels only (not spans that hold icons) */
      [data-testid="stToolbar"] p,
      [data-testid="stAppDeployButton"] p,
      [data-testid="baseButton-header"] p,
      [data-testid="baseButton-headerNoPadding"] p,
      [data-testid="stMainMenu"] p {
          color: var(--ink) !important;
          -webkit-text-fill-color: var(--ink) !important;
          visibility: visible !important;
          opacity: 1 !important;
          font-family: 'Inter', sans-serif !important;
          font-size: 0.82rem !important;
          font-weight: 500 !important;
      }

      /* Running status / progress widget */
      [data-testid="stStatusWidget"],
      [data-testid="stStatusWidget"] *,
      [data-testid="stStatusWidget"] svg,
      [data-testid="stStatusWidget"] svg * {
          visibility: visible !important;
          opacity: 1 !important;
          color: var(--ink) !important;
          fill: var(--ink) !important;
          stroke: var(--ink) !important;
      }

      /* Main menu (three dots) visible and dark */
      #MainMenu,
      [data-testid="stMainMenu"] {
          visibility: visible !important;
          opacity: 1 !important;
          color: var(--ink) !important;
      }

      /* ---------- HERO ---------- */
      .hero {
          text-align: center;
          padding: 2rem 0 3rem;
          border-bottom: 1px solid var(--border);
          margin-bottom: 2.5rem;
      }
      .hero-rule {
          width: 40px;
          height: 1px;
          background: var(--gold);
          margin: 0 auto 1.6rem;
      }
      .hero-eyebrow {
          font-size: 0.68rem;
          font-weight: 600;
          letter-spacing: 0.28em;
          text-transform: uppercase;
          color: var(--gold);
          margin-bottom: 1.2rem;
      }
      .hero h1 {
          font-family: 'Playfair Display', serif;
          font-size: clamp(2.6rem, 5vw, 4.2rem);
          font-weight: 500;
          line-height: 1.08;
          color: var(--ink);
          margin: 0 auto 1.4rem;
          max-width: 820px;
          letter-spacing: -0.02em;
      }
      .hero h1 em {
          font-style: italic;
          color: var(--accent);
          font-weight: 400;
      }
      .hero-lead {
          font-size: 1.05rem;
          color: var(--ink-soft);
          max-width: 580px;
          margin: 0 auto;
          line-height: 1.7;
          font-weight: 400;
      }

      /* ---------- SECTION HEADS ---------- */
      .section-head { margin-bottom: 1.4rem; }
      .section-head.center { text-align: center; }
      .section-head .step {
          font-size: 0.62rem;
          font-weight: 700;
          letter-spacing: 0.22em;
          text-transform: uppercase;
          color: var(--gold);
          display: block;
          margin-bottom: 0.45rem;
      }
      .section-head h3 {
          font-family: 'Playfair Display', serif;
          font-size: 1.7rem;
          font-weight: 500;
          color: var(--ink);
          margin: 0 0 0.35rem;
          letter-spacing: -0.01em;
          line-height: 1.2;
      }
      .section-head p {
          font-size: 0.88rem;
          color: var(--muted);
          margin: 0;
          line-height: 1.55;
      }

      /* ---------- PANELS ---------- */
      div[class*="st-key-panel_"] {
          background: var(--surface) !important;
          border: 1px solid var(--border) !important;
          border-radius: 12px !important;
          padding: 1.6rem !important;
          box-shadow: var(--shadow-sm) !important;
          box-sizing: border-box;
      }

      /* Stylist dossier */
      div[class*="st-key-stylist_box"] {
          background: var(--surface) !important;
          border: 1px solid var(--border) !important;
          border-left: 3px solid var(--gold) !important;
          border-radius: 6px !important;
          padding: 1.8rem 2rem !important;
          box-shadow: var(--shadow-sm) !important;
      }
      div[class*="st-key-stylist_box"] h3 {
          font-family: 'Inter', sans-serif !important;
          font-size: 0.68rem !important;
          font-weight: 700 !important;
          letter-spacing: 0.16em;
          text-transform: uppercase;
          color: var(--gold) !important;
          margin: 1.6rem 0 0.5rem !important;
      }
      div[class*="st-key-stylist_box"] h3:first-child { margin-top: 0 !important; }
      div[class*="st-key-stylist_box"] p {
          font-size: 0.9rem;
          line-height: 1.7;
          color: var(--ink-soft);
          margin: 0 0 0.3rem;
      }

      /* ---------- IMAGES ---------- */
      [data-testid="stImage"] img {
          border-radius: 6px;
      }
      div[class*="st-key-panel_"] [data-testid="stHorizontalBlock"] [data-testid="stImage"] img {
          width: 100% !important;
          height: auto !important;
          aspect-ratio: 3 / 4;
          object-fit: cover;
          border: 1px solid var(--border);
      }
      div[class*="st-key-panel_result"] [data-testid="stImage"] img {
          width: 100% !important;
          height: auto !important;
          aspect-ratio: 4 / 5;
          object-fit: contain;
          background: var(--bg-soft);
          border: 1px solid var(--border);
      }

      /* ---------- SELECTED STATE ---------- */
      .sel-marker { display: none; }
      [data-testid="stColumn"]:has(.sel-marker) button {
          background: var(--accent) !important;
          color: #FFFFFF !important;
          border-color: var(--accent) !important;
          font-weight: 600 !important;
      }
      [data-testid="stColumn"]:has(.sel-marker) button p {
          color: #FFFFFF !important;
          font-weight: 600 !important;
      }
      [data-testid="stColumn"]:has(.sel-marker) button:hover {
          background: var(--accent-hover) !important;
          border-color: var(--accent-hover) !important;
      }

      /* ---------- BUTTONS ---------- */
      div.stButton > button {
          min-height: 3rem;
          padding: 0.4rem 0.6rem;
          line-height: 1.25;
          border-radius: 8px;
          font-family: 'Inter', sans-serif;
          font-weight: 500;
          font-size: 0.82rem;
          border: 1px solid var(--border);
          color: var(--ink);
          background: var(--surface);
          transition: border-color 0.18s ease, color 0.18s ease, background 0.18s ease;
      }
      div.stButton > button p { text-align: center; margin: 0; }
      div.stButton > button:hover {
          border-color: var(--accent);
          color: var(--accent);
          background: var(--surface);
      }
      div.stButton > button:focus-visible {
          outline: 2px solid var(--accent);
          outline-offset: 2px;
      }

      /* Primary CTA — solid oxblood, centered, tactile */
      .stButton:has(button[kind="primary"]) {
          display: flex;
          justify-content: center;
      }
      div.stButton > button[kind="primary"],
      div.stButton > button[data-testid="baseButton-primary"] {
          width: 100% !important;
          max-width: 480px !important;
          min-height: 3.8rem;
          padding: 1rem 2rem;
          background: var(--accent);
          border: 1px solid var(--accent);
          color: #FFFFFF;
          font-family: 'Playfair Display', serif;
          font-size: 1.22rem;
          font-weight: 500;
          letter-spacing: 0.02em;
          box-shadow: 0 8px 24px rgba(107, 30, 46, 0.18);
          transition: all 0.25s ease;
      }
      div.stButton > button[kind="primary"] p,
      div.stButton > button[data-testid="baseButton-primary"] p {
          color: #FFFFFF !important;
          font-family: 'Playfair Display', serif;
          font-weight: 500;
      }
      div.stButton > button[kind="primary"]:hover,
      div.stButton > button[data-testid="baseButton-primary"]:hover {
          background: var(--accent-hover);
          border-color: var(--accent-hover);
          color: #FFFFFF;
          transform: translateY(-1px);
          box-shadow: 0 12px 28px rgba(107, 30, 46, 0.26);
      }

      /* Download button — champagne gold */
      div.stDownloadButton > button {
          width: 100%;
          min-height: 3.2rem;
          border-radius: 8px;
          font-family: 'Inter', sans-serif;
          font-weight: 600;
          font-size: 0.82rem;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          background: var(--gold);
          border: 1px solid var(--gold);
          color: #FFFFFF;
          transition: all 0.2s ease;
      }
      div.stDownloadButton > button:hover {
          background: #A17F4C;
          border-color: #A17F4C;
          color: #FFFFFF;
      }
      div.stDownloadButton > button:focus-visible {
          outline: 2px solid var(--gold-soft);
          outline-offset: 2px;
      }

      /* ---------- SIDEBAR ---------- */
      section[data-testid="stSidebar"] {
          background: var(--sidebar-bg);
          border-right: 1px solid rgba(212, 185, 138, 0.12);
      }
      section[data-testid="stSidebar"] * { color: #E8E2DA !important; }
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
          color: #9A9086 !important;
          text-align: left;
          font-size: 0.75rem;
      }
      section[data-testid="stSidebar"] hr {
          border-color: rgba(255, 255, 255, 0.08) !important;
          margin: 1.2rem 0 !important;
      }
      section[data-testid="stSidebar"] h3 {
          font-family: 'Inter', sans-serif !important;
          font-size: 0.68rem !important;
          font-weight: 600 !important;
          letter-spacing: 0.18em;
          text-transform: uppercase;
          color: var(--gold-soft) !important;
          margin-bottom: 0.6rem !important;
      }
      section[data-testid="stSidebar"] input {
          background: rgba(255, 255, 255, 0.05) !important;
          border-radius: 6px !important;
          border: 1px solid rgba(212, 185, 138, 0.22) !important;
          color: #E8E2DA !important;
          font-family: 'Inter', sans-serif;
          font-size: 0.82rem;
      }
      section[data-testid="stSidebar"] input:focus {
          border-color: var(--gold-soft) !important;
          box-shadow: 0 0 0 2px rgba(212, 185, 138, 0.2) !important;
          outline: none !important;
      }
      section[data-testid="stSidebar"] [role="radiogroup"] { gap: 0.4rem; }
      section[data-testid="stSidebar"] [role="radiogroup"] label {
          background: rgba(255, 255, 255, 0.03);
          border: 1px solid rgba(212, 185, 138, 0.16);
          border-radius: 6px;
          padding: 0.5rem 0.7rem;
          transition: all 0.2s ease;
      }
      section[data-testid="stSidebar"] [role="radiogroup"] label:hover {
          border-color: rgba(212, 185, 138, 0.4);
          background: rgba(212, 185, 138, 0.06);
      }
      section[data-testid="stSidebar"] .side-logo {
          font-family: 'Playfair Display', serif;
          font-size: 1.7rem;
          font-weight: 600;
          color: #FFFFFF !important;
          margin-bottom: 0.3rem;
          letter-spacing: -0.01em;
      }
      section[data-testid="stSidebar"] .side-logo em {
          color: var(--gold-soft);
          font-style: italic;
          font-weight: 400;
      }

      /* Atelier guide */
      .guide-title {
          font-family: 'Inter', sans-serif;
          font-size: 0.68rem;
          font-weight: 600;
          letter-spacing: 0.18em;
          text-transform: uppercase;
          color: var(--gold-soft) !important;
          margin-bottom: 0.8rem;
      }
      .guide-list {
          font-family: 'Inter', sans-serif;
          font-size: 0.82rem;
          color: #E8E2DA;
          line-height: 1.9;
          font-weight: 300;
      }

      /* ---------- PREVIEW FRAMES (centered editorial size) ---------- */
      div[class*="st-key-fabric_preview"],
      div[class*="st-key-design_preview"] {
          margin-top: 1.2rem;
          max-width: 400px;
          margin-left: auto;
          margin-right: auto;
      }
      div[class*="st-key-fabric_preview"] [data-testid="stImage"] img,
      div[class*="st-key-design_preview"] [data-testid="stImage"] img {
          border-radius: 6px;
          width: 100% !important;
          aspect-ratio: 4 / 5;
          object-fit: cover;
          border: 1px solid var(--border);
      }
      .preview-bar {
          padding: 1rem 0 0;
          margin-top: 1rem;
          border-top: 1px solid var(--border);
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 1rem;
      }
      .preview-label {
          font-size: 0.6rem;
          font-weight: 600;
          letter-spacing: 0.16em;
          text-transform: uppercase;
          color: var(--gold);
          margin-bottom: 0.15rem;
      }
      .preview-name {
          font-family: 'Playfair Display', serif;
          font-size: 1.1rem;
          font-weight: 500;
          color: var(--ink);
          line-height: 1.2;
      }
      .preview-tag {
          font-size: 0.7rem;
          font-weight: 500;
          color: var(--muted);
          background: var(--bg-soft);
          padding: 0.3rem 0.65rem;
          border-radius: 4px;
          white-space: nowrap;
      }

      /* Tailor's promise */
      .tailor-promise {
          margin-top: 0.9rem;
          padding: 0.85rem 1rem;
          background: var(--bg-soft);
          border-left: 2px solid var(--gold);
          border-radius: 0 4px 4px 0;
          font-size: 0.82rem;
          line-height: 1.6;
          color: var(--ink-soft);
      }
      .tailor-promise b { color: var(--ink); font-weight: 600; }

      /* ---------- RESULT GALLERY BADGES ---------- */
      div[class*="st-key-panel_result_before"],
      div[class*="st-key-panel_result_after"] {
          position: relative;
      }
      div[class*="st-key-panel_result_before"]::before {
          content: "RAW TEXTILE";
          position: absolute;
          top: 1.7rem;
          left: 1.7rem;
          z-index: 10;
          background: rgba(28, 25, 23, 0.85);
          color: #FFFFFF;
          font-family: 'Inter', sans-serif;
          font-size: 0.55rem;
          font-weight: 600;
          letter-spacing: 0.16em;
          padding: 0.35rem 0.7rem;
          border-radius: 4px;
      }
      div[class*="st-key-panel_result_after"]::before {
          content: "BESPOKE STITCHED";
          position: absolute;
          top: 1.7rem;
          left: 1.7rem;
          z-index: 10;
          background: var(--gold);
          color: #FFFFFF;
          font-family: 'Inter', sans-serif;
          font-size: 0.55rem;
          font-weight: 600;
          letter-spacing: 0.16em;
          padding: 0.35rem 0.7rem;
          border-radius: 4px;
      }

      /* Result banner */
      .result-banner {
          display: flex;
          align-items: center;
          gap: 1.4rem;
          margin: 2.2rem 0 1.4rem;
          font-family: 'Playfair Display', serif;
          font-size: 1.9rem;
          font-weight: 500;
          color: var(--ink);
          letter-spacing: -0.01em;
      }
      .result-banner::before,
      .result-banner::after {
          content: "";
          flex: 1;
          height: 1px;
          background: var(--border);
      }

      /* ---------- FOOTER ---------- */
      .footer-note {
          text-align: center;
          color: var(--muted);
          font-size: 0.75rem;
          padding: 2rem 0 0.8rem;
          margin-top: 2.5rem;
          border-top: 1px solid var(--border);
          line-height: 1.7;
          font-weight: 300;
      }

      @media (max-width: 820px) {
          .hero { padding: 1.6rem 0 2rem; }
          .hero h1 { font-size: 2.4rem; }
          div[class*="st-key-fabric_preview"],
          div[class*="st-key-design_preview"] { max-width: 100%; }
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# HERO — clean editorial
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero">
      <div class="hero-rule"></div>
      <div class="hero-eyebrow">The Atelier</div>
      <h1>See your fabric, <em>faithfully</em> stitched.</h1>
      <p class="hero-lead">Choose an unstitched fabric and a silhouette. Our AI
      tailor drapes it into a finished outfit — colours, prints, and borders
      preserved.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar: API key + engine switch (logic unchanged)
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
        <div class="guide-title">Atelier Guide</div>
        <div class="guide-list">
          1. Choose or upload a fabric<br>
          2. Pick a dress design<br>
          3. Tap <b>Stitch my dress</b><br>
          4. Download &amp; get styling tips
        </div>
        """,
        unsafe_allow_html=True,
    )

use_gemini = False
use_demo = True  # cached previews; live Gemini when quota available

# ---------------------------------------------------------------------------
# Step 1 & 2: fabric gallery + dress template (stacked vertically)
# ---------------------------------------------------------------------------
if "selected_fabric" not in st.session_state:
    st.session_state["selected_fabric"] = next(iter(SAMPLE_FABRICS))
if "selected_design" not in st.session_state:
    st.session_state["selected_design"] = next(iter(DRESS_TEMPLATES))

# ── Step 1: Fabric ─────────────────────────────────────────────────────────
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
                st.markdown('<span class="sel-marker"></span>', unsafe_allow_html=True)
            if st.button(label, key=f"fabric_{name}", use_container_width=True):
                st.session_state["selected_fabric"] = name
                st.rerun()
            st.caption(tidy_tagline(tagline))

    chosen = st.session_state["selected_fabric"]
    fabric_image = load_image(FABRIC_DIR / SAMPLE_FABRICS[chosen][0])

    with st.container(key="fabric_preview"):
        st.image(fabric_image, use_container_width=True)
        st.markdown(
            f"""
            <div class="preview-bar">
              <div>
                <div class="preview-label">Selected Fabric</div>
                <div class="preview-name">{chosen}</div>
              </div>
              <span class="preview-tag">{tidy_tagline(SAMPLE_FABRICS[chosen][1])}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

spacer(1.2)

# ── Step 2: Dress design ───────────────────────────────────────────────────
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
                st.markdown('<span class="sel-marker"></span>', unsafe_allow_html=True)
            if st.button(label, key=f"design_{name}", use_container_width=True):
                st.session_state["selected_design"] = name
                st.rerun()

    design_name = st.session_state["selected_design"]
    template_image = load_image(TEMPLATE_DIR / DRESS_TEMPLATES[design_name])

    with st.container(key="design_preview"):
        st.image(template_image, use_container_width=True)
        st.markdown(
            f"""
            <div class="preview-bar">
              <div>
                <div class="preview-label">Selected Silhouette</div>
                <div class="preview-name">{design_name}</div>
              </div>
              <span class="preview-tag">Bespoke Cut</span>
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
spacer(1.6)
section_head("Step 3", "Stitch your dress", center=True)

if st.button("Stitch my dress with AI", type="primary"):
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
# Step 4: before / after + download + AI stylist
# ---------------------------------------------------------------------------
if "result_image" in st.session_state:
    st.markdown('<div class="result-banner">Your stitched dress is ready</div>',
                unsafe_allow_html=True)

    before, after = st.columns(2, gap="large")
    with before:
        with st.container(border=True, key="panel_result_before"):
            st.image(st.session_state["result_fabric"], use_container_width=True)
    with after:
        with st.container(border=True, key="panel_result_after"):
            st.image(st.session_state["result_image"], use_container_width=True)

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
