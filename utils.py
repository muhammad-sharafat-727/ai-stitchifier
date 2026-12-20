"""
AI Stitchifier - utility functions.

Engines:
  1. Google Gemini (primary)  - multimodal image editing via google-genai SDK
  2. Hugging Face Spaces (fallback) - free image-editing Space via gradio_client
  3. Gemini text model - AI Fashion Stylist recommendations

Every function returns (result, error_message). On success error is None;
on failure result is None and error is a user-friendly message.
"""

import io
import os
import tempfile

from PIL import Image

# ---------------------------------------------------------------------------
# Model / Space configuration (change here if names change upstream)
# ---------------------------------------------------------------------------
GEMINI_IMAGE_MODEL = "gemini-2.5-flash-image"   # multimodal image editing
GEMINI_TEXT_MODEL = "gemini-3.5-flash-lite"     # stylist recommendations
HF_SPACE = "black-forest-labs/FLUX.1-Kontext-Dev"  # free image-editing Space


def _clean_gemini_key(api_key):
    """Trim pasted whitespace/quotes; return (key, error_or_None).

    Catches the common mix-up of pasting a Hugging Face token (hf_...)
    where the Gemini API key belongs.
    """
    key = (api_key or "").strip().strip('"').strip("'").strip()
    if key.lower().startswith("hf_"):
        return "", (
            "This looks like a Hugging Face token (hf_...), not a Gemini "
            "API key. Put the Gemini key from aistudio.google.com in the "
            "sidebar / GEMINI_API_KEY secret, and the hf_ token only in "
            "the HF_TOKEN secret."
        )
    return key, None

TRANSFORM_PROMPT = (
    "You are given two images. Image 1 is an unstitched dress fabric swatch. "
    "Image 2 is a plain white dress design template on a mannequin in a "
    "studio.\n\n"
    "Task: realistically stitch the fabric from Image 1 into the dress "
    "design in Image 2. Extract the exact color palette, motifs, prints and "
    "border patterns from the fabric and map/drape them naturally onto the "
    "dress, following the crossover bodice, sleeves and flared skirt. Place "
    "border patterns along the hemline, neckline and sleeve edges where a "
    "tailor would. Preserve the dress silhouette, natural fabric folds, "
    "seams, lighting, shadows and studio fashion-photography realism of "
    "Image 2. Keep the same mannequin, pose and background. Do not add text, "
    "logos, people or extra garments. Output only the final stitched dress "
    "photograph."
)

STYLIST_PROMPT = (
    "You are an expert Pakistani fashion stylist. Look at this unstitched "
    "dress fabric, which will be stitched into an elegant dress. Give short, "
    "practical tailoring advice in exactly these three sections with markdown "
    "headings:\n"
    "### Neckline & Sleeves\n"
    "Recommend finishing details (lace, gota, piping, buttons) that match the "
    "fabric's colors and print.\n"
    "### Trouser\n"
    "Recommend a matching trouser style (churidar, straight trousers, "
    "sharara, tulip pants) and its color.\n"
    "### Dupatta\n"
    "Suggest dupatta fabric, color and styling.\n"
    "Keep each section to 2-3 sentences. Be specific about colors seen in "
    "the fabric."
)


# ---------------------------------------------------------------------------
# Image helpers
# ---------------------------------------------------------------------------
def load_image(source, max_side=1024):
    """Load an image from a path or uploaded file, convert to RGB, resize."""
    image = Image.open(source).convert("RGB")
    if max(image.size) > max_side:
        image.thumbnail((max_side, max_side), Image.LANCZOS)
    return image


def image_to_bytes(image, fmt="PNG"):
    """Serialize a PIL image to bytes (for download buttons)."""
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def _save_temp(image):
    """Save a PIL image to a temp file and return its path (for gradio)."""
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    image.save(path, format="PNG")
    return path


# ---------------------------------------------------------------------------
# Engine 1: Google Gemini image transformation
# ---------------------------------------------------------------------------
def transform_with_gemini(api_key, fabric_image, template_image):
    """Map the fabric onto the dress template using Gemini image editing."""
    api_key, key_error = _clean_gemini_key(api_key)
    if key_error:
        return None, key_error
    if not api_key:
        return None, "Gemini API key is missing. Add it in the sidebar."
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=GEMINI_IMAGE_MODEL,
            contents=[TRANSFORM_PROMPT, fabric_image, template_image],
        )
        for part in response.candidates[0].content.parts:
            if getattr(part, "inline_data", None) and part.inline_data.data:
                result = Image.open(io.BytesIO(part.inline_data.data)).convert("RGB")
                return result, None
        return None, (
            "Gemini did not return an image. Try again, or switch to the "
            "free Hugging Face engine in the sidebar."
        )
    except Exception as exc:  # noqa: BLE001 - surface friendly message
        message = str(exc)
        if "429" in message or "quota" in message.lower():
            return None, (
                "Gemini free-tier limit reached. Wait a minute and retry, or "
                "switch to the free Hugging Face engine in the sidebar."
            )
        if "api key" in message.lower() or "400" in message:
            return None, "The Gemini API key looks invalid. Please check it."
        return None, f"Gemini engine error: {message}"


# ---------------------------------------------------------------------------
# Engine 2: Hugging Face Space fallback (free, no key needed)
# ---------------------------------------------------------------------------
def transform_with_huggingface(fabric_image, template_image, hf_token=""):
    """
    Fallback: send the template + instruction to a free FLUX Kontext Space.
    Note: single-image editing Spaces cannot see the fabric swatch directly,
    so the fabric colors are described from its dominant palette instead.
    Results are approximate compared with Gemini.

    An optional Hugging Face token (HF_TOKEN in Streamlit Secrets / .env)
    authenticates the request so it uses the account's own ZeroGPU quota
    instead of the small shared unauthenticated pool.
    """
    fabric_path = template_path = None
    try:
        from gradio_client import Client, handle_file

        palette = _dominant_colors(fabric_image)
        prompt = (
            "Change the plain white dress into a stitched dress made "
            f"from fabric in these colors: {palette}, with an elegant printed "
            "floral pattern and a decorative border along the hemline, "
            "neckline and sleeves. Keep the same dress shape, mannequin, "
            "pose, folds, lighting and studio background. Photorealistic "
            "fashion product photo."
        )
        fabric_path = _save_temp(fabric_image)
        template_path = _save_temp(template_image)

        token = (hf_token or os.getenv("HF_TOKEN", "")).strip()
        if token:
            try:
                client = Client(HF_SPACE, token=token)
            except TypeError:  # older gradio_client used hf_token=
                client = Client(HF_SPACE, hf_token=token)
        else:
            client = Client(HF_SPACE)
        result = client.predict(
            input_image=handle_file(template_path),
            prompt=prompt,
            seed=0,
            randomize_seed=True,
            guidance_scale=2.5,
            steps=28,
            api_name="/infer",
        )
        output_path = result[0] if isinstance(result, (list, tuple)) else result
        if isinstance(output_path, dict):
            output_path = output_path.get("path")
        return load_image(output_path, max_side=2048), None
    except Exception as exc:  # noqa: BLE001
        if "ZeroGPU" in str(exc) or "quota" in str(exc).lower():
            return None, (
                "Hugging Face free quota is finished for now. Please switch "
                "to the Google Gemini engine in the sidebar — it is the main "
                "engine and gives the best result."
            )
        return None, (
            "The free Hugging Face Space is busy or unavailable right now. "
            f"Please retry in a few minutes. ({exc})"
        )
    finally:
        for path in (fabric_path, template_path):
            if path and os.path.exists(path):
                os.remove(path)


def _dominant_colors(image, count=3):
    """Return a short text description of the fabric's main colors."""
    small = image.resize((80, 80)).quantize(colors=count).convert("RGB")
    colors = small.getcolors(maxcolors=10000) or []
    colors.sort(reverse=True)
    names = []
    for _, (r, g, b) in colors[:count]:
        names.append(_color_name(r, g, b))
    return ", ".join(dict.fromkeys(names))  # de-duplicated, order kept


def _color_name(r, g, b):
    """Very small RGB -> color-name mapper for prompts."""
    palette = {
        "maroon": (128, 0, 0), "red": (200, 30, 30), "pink": (230, 150, 170),
        "orange": (230, 130, 40), "mustard yellow": (200, 160, 40),
        "yellow": (230, 210, 80), "green": (40, 140, 70),
        "emerald green": (20, 120, 90), "teal": (0, 140, 140),
        "blue": (40, 80, 190), "navy blue": (25, 40, 100),
        "purple": (120, 60, 160), "brown": (130, 85, 50),
        "cream": (240, 230, 200), "white": (245, 245, 245),
        "black": (25, 25, 25), "gold": (190, 155, 60),
    }
    return min(
        palette,
        key=lambda name: sum((a - b) ** 2 for a, b in zip(palette[name], (r, g, b))),
    )


# ---------------------------------------------------------------------------
# AI Fashion Stylist (Gemini text)
# ---------------------------------------------------------------------------
def get_stylist_advice(api_key, fabric_image):
    """Return markdown tailoring recommendations for the selected fabric."""
    api_key, key_error = _clean_gemini_key(api_key)
    if key_error:
        return None, key_error
    if not api_key:
        return None, "Add a Gemini API key in the sidebar to get stylist advice."
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=GEMINI_TEXT_MODEL,
            contents=[STYLIST_PROMPT, fabric_image],
        )
        text = (response.text or "").strip()
        if not text:
            return None, "The stylist returned no advice. Please try again."
        return text, None
    except Exception as exc:  # noqa: BLE001
        message = str(exc)
        if "API_KEY_INVALID" in message or "api key not valid" in message.lower():
            return None, (
                "The Gemini API key is not valid. Check that the sidebar / "
                "GEMINI_API_KEY secret holds the key from "
                "aistudio.google.com (not the hf_ Hugging Face token), "
                "with no extra spaces or quotes."
            )
        return None, f"Stylist error: {exc}"
