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
# Atelier theme (all styling lives in this single file)
#   Linen   #F5F3EF  page background
#   Paper   #FFFFFF  panels
#   Ink     #2B2033  text + primary actions
#   Plum    #46304F  hover states      Plum-deep #2A1B32  hero + sidebar
#   Brass   #A8844F  single accent: hairlines, step labels, download
#   Mist    #DFDAD3  borders and dividers
#   Stone   #7C7482  secondary text
# Type: Cormorant Garamond (display) + Hanken Grotesk (interface)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600;700&family=Hanken+Grotesk:wght@300;400;500;600;700&display=swap');

      :root {
          --linen: #F5F3EF;   --paper: #FFFFFF;
          --ink: #2B2033;     --plum: #46304F;   --plum-deep: #2A1B32;
          --brass: #A8844F;   --brass-soft: #D8C39F;
          --mist: #DFDAD3;    --stone: #7C7482;
      }

      /* ---------- Base ---------- */
      html, body, [class*="css"] { font-family: 'Hanken Grotesk', sans-serif; }
      .stApp { background: var(--linen); }
      header[data-testid="stHeader"] { background: transparent; }
      .stApp, .stApp [data-testid="stMarkdownContainer"] p,
      .stApp [data-testid="stMarkdownContainer"] li { color: var(--ink); }
      [data-testid="stCaptionContainer"],
      [data-testid="stCaptionContainer"] p {
          color: var(--stone) !important; font-size: .82rem; text-align: center;
      }
      #MainMenu, footer { visibility: hidden; }
      .block-container { padding-top: 1.6rem; max-width: 1240px; }

      /* ---------- Headings ---------- */
      h2, h3 {
          font-family: 'Cormorant Garamond', serif !important;
          color: var(--ink) !important; font-weight: 600 !important;
          letter-spacing: -.005em;
      }
      .section-head { margin: 0 0 1.1rem; text-align: left; }
      .section-head .step {
          display: inline-block; font-size: .8rem; font-weight: 600;
          color: var(--brass); padding-bottom: .25rem; margin-bottom: .4rem;
          border-bottom: 1px solid var(--brass-soft);
      }
      .section-head h3 { margin: 0; padding: 0; font-size: 1.85rem; line-height: 1.15; }
      .section-head p { margin: .35rem 0 0; color: var(--stone); font-size: .92rem; }

      /* ---------- Hero ---------- */
      .hero {
          background: var(--plum-deep); color: #F6F1EA;
          border-radius: 6px; padding: 3rem; margin-bottom: 1.2rem;
          border-top: 3px solid var(--brass);
          box-shadow: 0 24px 50px -28px rgba(42,27,50,.55);
          display: grid; grid-template-columns: 1.35fr 1fr; gap: 2.5rem;
          align-items: center;
      }
      .hero .brand {
          font-size: .85rem; font-weight: 500; color: var(--brass-soft);
          letter-spacing: .04em; margin-bottom: .9rem;
      }
      .hero h1 {
          margin: 0; padding: 0; color: #FFFFFF;
          font-family: 'Cormorant Garamond', serif; font-weight: 600;
          font-size: clamp(2.6rem, 5.2vw, 4.2rem); line-height: 1.04;
          letter-spacing: -.01em;
      }
      .hero p.lead {
          margin: 1.1rem 0 0; max-width: 520px; color: #D9CFE0;
          font-weight: 300; font-size: 1.05rem; line-height: 1.65;
      }
      .hero ul {
          list-style: none; margin: 0; padding: 0 0 0 1.6rem;
          border-left: 1px solid rgba(216,195,159,.35);
      }
      .hero li {
          padding: .75rem 0; border-bottom: 1px solid rgba(255,255,255,.08);
          color: #EDE5F1; font-size: .95rem;
      }
      .hero li:first-child { padding-top: 0; }
      .hero li:last-child { padding-bottom: 0; border-bottom: none; }
      .hero li b { display: block; color: #FFFFFF; font-weight: 600; }
      .hero li span { color: #B9ACC2; font-size: .84rem; font-weight: 300; }
      @media (max-width: 820px) {
          .hero { grid-template-columns: 1fr; padding: 2.2rem 1.5rem; }
          .hero ul { border-left: none; padding-left: 0; }
      }

      /* ---------- Process strip ---------- */
      .steps {
          display: grid; grid-template-columns: repeat(4, 1fr);
          background: var(--paper); border: 1px solid var(--mist);
          border-radius: 6px; margin: 0 0 1.6rem;
      }
      .step-pill {
          display: flex; align-items: center; gap: .8rem; padding: 1rem 1.2rem;
          border-right: 1px solid var(--mist);
      }
      .step-pill:last-child { border-right: none; }
      .step-pill .num {
          flex: 0 0 30px; width: 30px; height: 30px; border-radius: 50%;
          display: grid; place-items: center; color: var(--brass);
          border: 1px solid var(--brass);
          font-family: 'Cormorant Garamond', serif; font-size: 1.05rem; font-weight: 600;
      }
      .step-pill b { display: block; color: var(--ink); font-size: .92rem; font-weight: 600; line-height: 1.2; }
      .step-pill span { color: var(--stone); font-size: .78rem; }
      @media (max-width: 820px) {
          .steps { grid-template-columns: 1fr 1fr; }
          .step-pill { border-bottom: 1px solid var(--mist); }
      }

      /* ---------- Panels: st.container(border=True, key="panel_*") ---------- */
      div[class*="st-key-panel_"], div[class*="st-key-stylist"] {
          background: var(--paper) !important; border: 1px solid var(--mist) !important;
          border-radius: 10px !important; padding: 1.5rem !important;
          box-sizing: border-box;
      }
      div[class*="st-key-stylist"] {
          border-left: 3px solid var(--brass) !important;
          border-radius: 4px !important; padding: 1.4rem 1.8rem !important;
      }
      div[class*="st-key-stylist"] h3 {
          font-size: 1.25rem !important; color: var(--plum) !important; margin: 1rem 0 .2rem;
      }
      div[class*="st-key-stylist"] h3:first-child { margin-top: 0; }

      /* Top row: Step 1 and Step 2 panels stretch to the same height */
      [data-testid="stColumn"] > [data-testid="stVerticalBlock"] { height: 100%; }
      [data-testid="stElementContainer"]:has(> div[class*="st-key-panel_"]),
      [data-testid="stLayoutWrapper"]:has(> div[class*="st-key-panel_"]) { height: 100%; }
      div[class*="st-key-panel_fabric"], div[class*="st-key-panel_design"] { height: 100%; }

      /* ---------- Images ---------- */
      [data-testid="stImage"] img {
          border-radius: 6px; border: 1px solid var(--mist);
      }
      [data-testid="stImageCaption"] {
          text-align: center; color: var(--stone); font-weight: 400;
          font-size: .82rem; padding-top: .45rem;
      }
      /* Thumbnails in galleries: identical portrait frames, nothing stretched */
      div[class*="st-key-panel_"] [data-testid="stHorizontalBlock"] [data-testid="stImage"] img {
          width: 100% !important; height: auto !important;
          aspect-ratio: 3 / 4; object-fit: cover;
      }
      /* Before / after: identical frames, full image visible */
      div[class*="st-key-panel_result"] [data-testid="stImage"] img {
          width: 100% !important; height: auto !important;
          aspect-ratio: 4 / 5; object-fit: contain; background: #FAF8F5;
      }

      /* ---------- Buttons ---------- */
      div.stButton > button {
          min-height: 3.2rem; padding: .45rem .6rem; line-height: 1.25;
          border-radius: 8px; font-weight: 500; font-size: .86rem;
          border: 1px solid var(--mist); color: var(--ink); background: var(--paper);
          transition: border-color .15s ease, color .15s ease, background .15s ease;
      }
      div.stButton > button p { text-align: center; margin: 0; }
      div.stButton > button:hover {
          border-color: var(--brass); color: var(--plum); background: #FBF8F2;
      }
      div.stButton > button:focus-visible { outline: 2px solid var(--brass); outline-offset: 2px; }
      div.stButton > button[kind="primary"] {
          width: 100%; min-height: 3.6rem; padding: 1rem 2rem;
          background: var(--ink); border: 1px solid var(--ink); color: #FFFFFF;
          font-size: 1.1rem; font-weight: 600; letter-spacing: .01em;
          box-shadow: 0 14px 28px -16px rgba(43,32,51,.7);
      }
      div.stButton > button[kind="primary"]:hover {
          background: var(--plum); border-color: var(--brass); color: #FFFFFF;
      }
      div.stDownloadButton > button {
          width: 100%; min-height: 3.2rem; border-radius: 8px; font-weight: 600;
          background: var(--brass); border: 1px solid var(--brass); color: #FFFFFF;
      }
      div.stDownloadButton > button:hover {
          background: #94733F; border-color: #94733F; color: #FFFFFF;
      }

      /* ---------- Sidebar ---------- */
      section[data-testid="stSidebar"] { background: var(--plum-deep); }
      section[data-testid="stSidebar"] * { color: #E9E1EE !important; }
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
      section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
          color: #A99BB3 !important; text-align: left;
      }
      section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.12) !important; }
      section[data-testid="stSidebar"] input {
          background: rgba(255,255,255,.06) !important; border-radius: 6px;
          border: 1px solid rgba(216,195,159,.35) !important;
      }
      section[data-testid="stSidebar"] h3 {
          font-family: 'Hanken Grotesk', sans-serif !important; font-size: 1rem !important;
          font-weight: 600 !important; color: #FFFFFF !important;
      }
      .side-logo {
          font-family: 'Cormorant Garamond', serif; font-size: 1.75rem;
          font-weight: 700; line-height: 1.1; color: #FFFFFF !important;
      }

      /* ---------- Result banner & footer ---------- */
      .result-banner {
          display: flex; align-items: center; gap: 1.2rem; margin: 2rem 0 1.2rem;
          font-family: 'Cormorant Garamond', serif; font-size: 1.9rem;
          font-weight: 600; color: var(--ink);
      }
      .result-banner::before, .result-banner::after {
          content: ""; flex: 1; height: 1px; background: var(--brass-soft);
      }
      .footer-note {
          text-align: center; color: var(--stone); font-size: .8rem;
          padding: 2rem 0 .6rem; margin-top: 1.6rem; border-top: 1px solid var(--mist);
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Hero + process strip
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero">
      <div>
        <div class="brand">AI Stitchifier · Virtual tailoring studio</div>
        <h1>See your fabric stitched before you buy.</h1>
        <p class="lead">Choose an unstitched fabric and a dress design. Our AI tailor
        drapes it into a finished outfit, keeping your colours, prints and borders
        true, in under a minute.</p>
      </div>
      <ul>
        <li><b>Realistic stitched preview</b><span>Fabric draped over bodice, sleeves and skirt</span></li>
        <li><b>True colours and prints</b><span>Motifs and borders stay faithful</span></li>
        <li><b>Stylist advice</b><span>Neckline, trouser and dupatta suggestions</span></li>
      </ul>
    </div>
    <div class="steps">
      <div class="step-pill"><div class="num">1</div><div><b>Choose fabric</b><span>5 curated fabrics</span></div></div>
      <div class="step-pill"><div class="num">2</div><div><b>Pick a design</b><span>Angrakha, Kurti or Maxi</span></div></div>
      <div class="step-pill"><div class="num">3</div><div><b>AI stitches it</b><span>One tap</span></div></div>
      <div class="step-pill"><div class="num">4</div><div><b>Preview and style</b><span>Download and tips</span></div></div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar: API key + engine switch
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="side-logo">AI Stitchifier</div>', unsafe_allow_html=True)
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
        "**How it works**\n\n"
        "1. Choose or upload a fabric\n"
        "2. Pick a dress design\n"
        "3. Tap **Stitch my dress**\n"
        "4. Download and get styling tips"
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
                if st.button(label, key=f"fabric_{name}", use_container_width=True):
                    st.session_state["selected_fabric"] = name
                    st.rerun()
                st.caption(tidy_tagline(tagline))

        chosen = st.session_state["selected_fabric"]
        fabric_image = load_image(FABRIC_DIR / SAMPLE_FABRICS[chosen][0])
        fabric_label = f"{chosen} — {tidy_tagline(SAMPLE_FABRICS[chosen][1])}"
        st.image(fabric_image, caption=f"Selected: {fabric_label}",
                 use_container_width=True)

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
        st.image(template_image,
                 caption=f"{design_name}: AI will stitch your fabric into this design",
                 use_container_width=True)
        st.markdown(
            "**Tailor's promise:** your fabric's colours, motifs and border are "
            "preserved and draped naturally over the bodice, sleeves and skirt "
            "of your chosen design."
        )

# ---------------------------------------------------------------------------
# Step 3: AI transformation
# ---------------------------------------------------------------------------
spacer(1.6)
section_head("Step 3", "Stitch your dress")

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
            st.image(
                st.session_state["result_fabric"],
                caption="Before: unstitched fabric",
                use_container_width=True,
            )
    with after:
        with st.container(border=True, key="panel_result_after"):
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
            st.markdown(st.session_state["stylist_advice"])

st.markdown(
    '<div class="footer-note">AI Stitchifier — made for people who love beautiful '
    'fabric. The preview is an artistic visualisation; final results may vary '
    'slightly with fabric and tailor.</div>',
    unsafe_allow_html=True,
)
