from html import escape
import os

import streamlit as st

from final_proj_chatbot.models.CharacterRepository import get_character_repo
from final_proj_chatbot.pages.templates.character_ui import (
    _text,
    best_feats_html,
    blocks,
    chips_html,
    confirm_delete,
    equipment_html,
    feats_html,
    granular_feats_html,
    metrics_strip_html,
    portrait_html,
    render_not_found,
    stat_matrix_html,
    tier_badge_html,
)
from final_proj_chatbot.routes import CHARACTERS, EDIT, go, selected_character_id
from final_proj_chatbot.styles.style import inject_styles
from src.backend.parser.image_fetcher import is_verified_character_image

st.set_page_config(
    page_title="Power Scaling - Character Details ❤️‍🔥❤️‍🔥❤️‍🔥",
    layout="wide",
)

repo = get_character_repo()

# A delete was confirmed here: the Characters page carries it out.
if st.session_state.get("pending_delete"):
    go(CHARACTERS)

character = repo.get_character(selected_character_id())
if character is None:
    inject_styles()
    render_not_found()
    st.stop()

# Refresh legacy/missing portraits once when opening a global character profile.
if (
    repo.is_global_character(character.id)
    and character.slug
    and not is_verified_character_image(character.image)
    and (os.getenv("SERPAPI_API_KEY") or os.getenv("SERP_API_KEY"))
    and os.getenv("GEMINI_API_KEY")
):
    try:
        from final_proj_chatbot.service.backend_service import get_or_process_character_sync

        refreshed_profile = get_or_process_character_sync(character.slug)
        if refreshed_profile:
            character = repo.add_global_character(refreshed_profile)
    except Exception as exc:
        st.caption(f"Portrait refresh unavailable: {exc}")

# Dynamically shift arena spotlight to match character's power tier
inject_styles(scale=character.tier if character.tier else None)

if st.button("Characters", icon=":material/arrow_back:", type="tertiary"):
    go(CHARACTERS)

left, right = st.columns([1, 2], gap="large")

with left:
    with st.container(key="profile_card"):
        profile_parts = [
            portrait_html(character.image, character.name),
            f'<div class="pw-name">{escape(character.name)}</div>',
            tier_badge_html(character.tier),
            f'<div class="pw-origin">{escape(character.origin)}</div>',
        ]
        if character.source_url.startswith(("https://", "http://")):
            profile_parts.append(
                f'<a class="pw-source-link" href="{escape(character.source_url, quote=True)}" '
                'target="_blank" rel="noopener noreferrer">Open Reddit thread ↗</a>'
            )
        if character.summary:
            profile_parts.append(f'<div class="pw-summary-desc">{_text(character.summary)}</div>')
        profile_parts.extend([
            '<div class="pw-label">Power ups</div>',
            chips_html(character.power_ups),
            '<div class="pw-label">Equipment Inventory</div>',
            equipment_html(character.equipment),
        ])
        st.markdown(
            blocks(*profile_parts),
            unsafe_allow_html=True,
        )
        if not repo.is_global_character(character.id):
            delete_col, edit_col = st.columns(2)
            if delete_col.button("Delete", icon=":material/delete:", key="del_current", width="stretch"):
                confirm_delete(character.id, character.name)
            if edit_col.button("Edit", icon=":material/edit:", type="primary", width="stretch"):
                go(EDIT, character.id)

with right:
    # 1. Power Tier & Key Metrics Bar
    st.markdown(metrics_strip_html(character.metrics), unsafe_allow_html=True)

    # 2. 10-Point Powerscaling Matrix
    with st.container(key="matrix_card"):
        st.markdown('<div class="pw-title">10-Point Powerscaling Matrix</div>', unsafe_allow_html=True)
        st.markdown(stat_matrix_html(character.stat_matrix_10), unsafe_allow_html=True)

    # 3. Verified Feats Receipts & Archive
    with st.container(key="feats_card"):
        st.markdown('<div class="pw-title">Verified Feat Receipts</div>', unsafe_allow_html=True)
        if character.best_feats_summary:
            st.markdown(best_feats_html(character.best_feats_summary), unsafe_allow_html=True)
        elif character.feats:
            with st.container(height=280, border=False, key="feats_scroll"):
                st.markdown(feats_html(character.feats), unsafe_allow_html=True)
        else:
            st.markdown('<div class="pw-empty">No feats recorded.</div>', unsafe_allow_html=True)

        with st.expander("🔍 View All Verified Feat Receipts", expanded=False):
            archive_feats = []
            if getattr(character, "slug", ""):
                try:
                    from final_proj_chatbot.service.backend_service import get_character_feats_sync

                    archive_feats = get_character_feats_sync(character.slug)
                except Exception:
                    archive_feats = []

            if not archive_feats and character.feats:
                archive_feats = character.feats

            st.markdown(granular_feats_html(archive_feats), unsafe_allow_html=True)
