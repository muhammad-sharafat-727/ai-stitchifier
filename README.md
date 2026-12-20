# 🧵 AI Stitchifier

AI-powered fashion e-commerce MVP: customers select or upload an unstitched
fabric and instantly preview it stitched into a **Classic Angrakha Frock**,
with AI tailoring recommendations. Built with Streamlit + Google Gemini
(free tier), with a free Hugging Face Space as fallback engine.

## Project structure

```
ai-stitchifier/
├── app.py                  # Streamlit UI (4-step flow)
├── utils.py                # Gemini + Hugging Face engines, stylist, helpers
├── requirements.txt
├── .gitignore
├── .env.example            # local API key template
├── assets/
│   ├── fabrics/            # sample unstitched fabric swatches
│   │   ├── maroon_gold.jpg
│   │   ├── emerald_floral.jpg
│   │   └── mustard_ajrak.jpg
│   └── templates/
│       └── angrakha_template.png   # plain white Angrakha frock template
└── .streamlit/
    └── secrets.toml.example
```

## Run locally

```bash
python -m venv venv
# Windows: venv\Scripts\activate   |   macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Get a free Gemini API key from **Google AI Studio** (aistudio.google.com →
"Get API key"), then either paste it in the app sidebar or copy
`.env.example` to `.env` and fill it in.

## Deploy free on Streamlit Community Cloud

1. Push this folder to a GitHub repository:
   ```bash
   git init && git add . && git commit -m "AI Stitchifier MVP"
   git branch -M main
   git remote add origin https://github.com/<your-username>/ai-stitchifier.git
   git push -u origin main
   ```
2. Go to **share.streamlit.io** → sign in with GitHub → **Create app**.
3. Select your repository, branch `main`, main file `app.py`.
4. Open **Advanced settings → Secrets** and add:
   ```toml
   GEMINI_API_KEY = "your-free-gemini-key"
   ```
5. Click **Deploy**. Your app gets a public `*.streamlit.app` link.

## Engines

| Engine | Cost | Quality | Notes |
|---|---|---|---|
| Google Gemini (`gemini-2.5-flash-image`) | Free tier | Best — sees fabric + dress together | Needs free API key |
| Hugging Face FLUX Kontext Space | Free | Approximate — fabric colors described in text | No key; may queue |

The AI Fashion Stylist uses `gemini-2.5-flash` for neckline, trouser and
dupatta recommendations.

## Adding more dress designs

1. Save a plain/white dress photo into `assets/templates/`.
2. Add it to `DRESS_TEMPLATES` in `app.py` — done.
