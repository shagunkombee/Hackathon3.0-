"""
Vision-to-Cart demo UI (MCP-style client): progressive steps + PDP links.

Run: streamlit run streamlit_app.py
Requires Ollama: pull models e.g. `ollama pull llama3.2` and `ollama pull llava`
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import streamlit as st
from PIL import Image as PILImage

import vision_cart  # noqa: F401 — loads .env via vision_cart.config

from vision_cart.config import ROOT
from vision_cart.health import ollama_reachable
from vision_cart.placeholder_images import demo_product_thumbnail_url
from vision_cart.pipelines import run_image_pipeline, run_nl_pipeline

st.set_page_config(page_title="Vision-to-Cart", layout="wide")
st.markdown(
    """
<style>
.stProgress > div > div > div > div { background-color: #7c3aed; }
.big-card { padding: 1rem 0; }
</style>
""",
    unsafe_allow_html=True,
)

if "steps" not in st.session_state:
    st.session_state.steps = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "img_search_result" not in st.session_state:
    st.session_state.img_search_result = None
if "img_file_fingerprint" not in st.session_state:
    st.session_state.img_file_fingerprint = None
if "nl_search_result" not in st.session_state:
    st.session_state.nl_search_result = None
if "nl_query_key" not in st.session_state:
    st.session_state.nl_query_key = ""


def pdp_url(pid: str) -> str:
    return f"https://www.magrabi.com/p/{pid}"


def _render_thumbnail(src: str | None, *, pid: str, name: str, category: str) -> None:
    """Local paths load via PIL so Streamlit never shows a broken URL widget."""
    fallback_meta = {"name": name, "category": category or ""}

    def _draw_fallback() -> None:
        fb = demo_product_thumbnail_url(pid, fallback_meta)
        st.image(PILImage.open(Path(fb)), use_container_width=True)

    raw = (src or "").strip()
    if not raw:
        _draw_fallback()
        return

    pth = Path(raw)
    try:
        if pth.is_file():
            im = PILImage.open(pth)
            im.load()
            st.image(im, use_container_width=True)
            return
        if raw.startswith(("http://", "https://")):
            st.image(raw, use_container_width=True)
            return
        alt = ROOT / raw.lstrip("/\\")
        if alt.is_file():
            st.image(PILImage.open(alt), use_container_width=True)
            return
        st.image(raw, use_container_width=True)
    except Exception:
        _draw_fallback()


def run_with_progress(fn, *args, **kwargs):
    st.session_state.steps = []
    progress = st.progress(0.0, text="Starting…")
    status = st.empty()

    def cb(phase: str, detail: str):
        st.session_state.steps.append((phase, detail))
        status.markdown(
            "**" + phase.replace("_", " ").title() + "** — " + detail
        )

    kwargs["cb"] = cb
    try:
        result = fn(*args, **kwargs)
    finally:
        progress.progress(1.0, text="Done")
    return result


def render_similar_products(
    matches: list,
    *,
    key_prefix: str = "sim",
    max_items: int = 10,
) -> None:
    """List-style UI for ranked similar products (image + NL flows)."""
    if not matches:
        st.warning(
            "No similar products found. Check your catalog or try another image / query."
        )
        return

    st.markdown("### Similar products")
    st.caption("Ordered by match score (higher = more similar to your search).")

    shown = matches[:max_items]
    for i, m in enumerate(shown, start=1):
        pid = str(m.get("id", ""))
        name = m.get("name") or "Unknown product"
        score = float(m.get("score") or 0)
        score_norm = score if score <= 1.0 else score / 100.0
        score_norm = min(1.0, max(0.0, score_norm))
        score_pct = score_norm * 100
        reasons = m.get("reasons") or []
        reason_txt = " · ".join(reasons) if reasons else "—"
        cat = str(m.get("category") or "")
        raw_img = m.get("image_url")
        if isinstance(raw_img, str):
            img_u = raw_img.strip() or None
        else:
            img_u = raw_img if raw_img else None
        link = m.get("pdp_url") or pdp_url(pid)

        with st.container(border=True):
            row_img, row_meta = st.columns([1, 3], gap="medium")
            with row_img:
                _render_thumbnail(img_u, pid=pid or f"row-{i}", name=name, category=cat)
            with row_meta:
                st.markdown(f"**{i}. {name}**  ·  `{pid}`")
                st.progress(score_norm, text=f"Match ~{score_pct:.0f}%")
                st.markdown(f"**Why this match:** {reason_txt}")
                st.markdown(
                    f"<p><a href={json.dumps(link)} target=\"_blank\" rel=\"noopener noreferrer\">"
                    "Open product page ↗</a></p>",
                    unsafe_allow_html=True,
                )


with st.sidebar:
    st.subheader("Runtime")
    if os.environ.get("MAGRABI_DATABASE_URL") or os.environ.get("DATABASE_URL"):
        st.success("Catalog: Saleor PostgreSQL (MAGRABI_DATABASE_URL).")
        st.caption("HTTPS PDP/media URLs use your CDN as-is. Relative media paths need MAGRABI_MEDIA_BASE_URL.")
    else:
        st.info("Catalog: local `inputs/catalog.json`. Optional: MAGRABI_DATABASE_URL for live data.")
    if ollama_reachable():
        st.success("Ollama reachable — LLM + vision enabled.")
    else:
        st.warning(
            "Ollama not running on http://127.0.0.1:11434. "
            "App still works: image uses color heuristics; text uses keyword fallbacks."
        )
        st.caption("Install from https://ollama.com then: `ollama pull llama3.2` and `ollama pull llava`.")

st.title("Vision-to-Cart")
st.caption("MCP commerce demo — image + NL → ranked catalog → PDP")

tab_img, tab_nl = st.tabs(["Image discovery", "Natural language"])

def _file_fingerprint(uploader_file) -> str | None:
    if uploader_file is None:
        return None
    fid = getattr(uploader_file, "file_id", None)
    if fid:
        return str(fid)
    return f"{uploader_file.name}:{uploader_file.size}"


with tab_img:
    up = st.file_uploader("Upload any photo", type=["png", "jpg", "jpeg", "webp"])
    fp = _file_fingerprint(up)
    if fp != st.session_state.img_file_fingerprint:
        st.session_state.img_file_fingerprint = fp
        st.session_state.img_search_result = None

    col_a, col_b = st.columns([1, 2])
    with col_a:
        go_img = st.button("Find matches", type="primary", width="stretch")

    if up and go_img:
        try:
            raw = up.getvalue()
            if not raw:
                st.error("Could not read the uploaded file. Try uploading again.")
            else:
                b64 = base64.b64encode(raw).decode("ascii")
                with st.spinner("Working…"):
                    res = run_with_progress(run_image_pipeline, b64)
                st.session_state.last_result = res
                st.session_state.img_search_result = {
                    "res": res,
                    "raw": raw,
                    "steps": list(st.session_state.steps),
                }
        except Exception as e:
            st.session_state.img_search_result = None
            st.error(f"Pipeline error: {e}")

    pack = st.session_state.img_search_result
    if pack and up:
        res = pack["res"]
        raw = pack["raw"]
        step_rows = pack.get("steps") or st.session_state.steps
        with st.expander("Progress steps", expanded=False):
            for ph, det in step_rows:
                st.text(f"{ph}: {det}")
        st.image(raw, caption="Your image", use_container_width=True)
        st.subheader("Vision summary")
        cap = res.get("caption") or ""
        if not str(cap).strip():
            st.warning("No caption produced — check Ollama vision or image format.")
        else:
            st.write(cap)
        with st.expander("Derived attributes (JSON)", expanded=False):
            st.json(res.get("features", {}))
        matches = res.get("matches") or []
        _has_db = bool(
            os.environ.get("MAGRABI_DATABASE_URL") or os.environ.get("DATABASE_URL")
        )
        if matches and not _has_db:
            st.caption(
                "Thumbnails rotate from `inputs/reference_product_images/` (plus drawn fallbacks). "
                "Each search picks images in a new order."
            )
        render_similar_products(matches, key_prefix="img")

        st.divider()
        with st.expander("Raw pipeline JSON", expanded=False):
            st.json(res)

with tab_nl:
    q = st.text_input(
        "Ask anything",
        placeholder='e.g. "sunglasses like at Cannes" or "minimal gold frame glasses"',
    )
    qkey = (q or "").strip()
    if qkey != st.session_state.nl_query_key:
        st.session_state.nl_query_key = qkey
        st.session_state.nl_search_result = None

    go_nl = st.button("Search catalog", type="primary", key="nl_go")
    if go_nl and q.strip():
        try:
            with st.spinner("Working…"):
                res = run_with_progress(run_nl_pipeline, q.strip())
            st.session_state.last_result = res
            st.session_state.nl_search_result = {
                "res": res,
                "steps": list(st.session_state.steps),
            }
        except Exception as e:
            st.session_state.nl_search_result = None
            st.error(f"Pipeline error: {e}")

    nl_pack = st.session_state.nl_search_result
    if nl_pack and q.strip():
        res = nl_pack["res"]
        step_rows = nl_pack.get("steps") or []
        with st.expander("Progress steps", expanded=False):
            for ph, det in step_rows:
                st.text(f"{ph}: {det}")
        with st.expander("Parsed intent & web context", expanded=False):
            st.json(res.get("intent", {}))
            for s in res.get("web_snippets", [])[:6]:
                st.markdown(f"**{s.get('title')}**")
                st.caption((s.get("body") or "")[:400])
        with st.expander("Derived attributes (JSON)", expanded=False):
            st.json(res.get("features", {}))

        matches = res.get("matches") or []
        _has_db = bool(
            os.environ.get("MAGRABI_DATABASE_URL") or os.environ.get("DATABASE_URL")
        )
        if matches and not _has_db:
            st.caption(
                "Thumbnails rotate from `inputs/reference_product_images/` (plus drawn fallbacks). "
                "Each search picks images in a new order."
            )
        render_similar_products(matches, key_prefix="nl")

        with st.expander("Raw pipeline JSON", expanded=False):
            st.json(res)

st.divider()
st.markdown(
    "**MCP server:** `python mcp_server.py` (stdio). "
    "Configure `OLLAMA_HOST`, `VISION_CART_TEXT_MODEL` (default `llama3.2`), "
    "`VISION_CART_VISION_MODEL` (default `llava`)."
)
