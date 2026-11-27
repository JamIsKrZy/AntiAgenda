from html import escape
from uuid import uuid4

import streamlit as st
from final_proj_chatbot.security.rate_limit import CharacterEnrichmentLimiter

from final_proj_chatbot.pages.templates.character_ui import blocks, confirm_delete, portrait_html
from final_proj_chatbot.models.Character import Character
from final_proj_chatbot.models.CharacterRepository import get_character_repo
from final_proj_chatbot.service.backend_service import (
    get_or_process_character_sync,
    list_enriched_characters_sync,
    search_characters_sync,
)
from final_proj_chatbot.routes import DETAILS, go
from final_proj_chatbot.styles.style import inject_styles

st.set_page_config(
    page_title="Power Scaling - Characters ❤️‍🔥❤️‍🔥❤️‍🔥",
    layout="wide",
)
inject_styles()

CARDS_PER_ROW = 5


@st.cache_resource
def _enrichment_limiter() -> CharacterEnrichmentLimiter:
    return CharacterEnrichmentLimiter(max_characters=5, window_seconds=24 * 60 * 60)


def _enrichment_client_id() -> str:
    """Use the forwarded client IP when Streamlit exposes it, else session scope."""
    try:
        client_ip = st.context.ip
    except Exception:
        # IP access is unavailable in some Streamlit hosting/runtime contexts.
        client_ip = None
    if client_ip:
        return str(client_ip)
    return st.session_state.setdefault("enrichment_client_id", str(uuid4()))

repo = get_character_repo()

# Deletes are carried out here, in a normal script run, so the LocalStorage
# write is rendered with the page (the confirm dialog only sets the flag).
pending_id = st.session_state.pop("pending_delete", None)
if pending_id:
    doomed = repo.get_character(pending_id)
    if doomed and repo.delete_character(pending_id):
        st.toast(f"Deleted {doomed.name}", icon=":material/delete:")


def render_card(character: Character) -> None:
    with st.container(key=f"char_card_{character.id}"):
        st.markdown(
            blocks(
                portrait_html(character.image, character.name),
                f'<div class="pw-card-name">{escape(character.name)}</div>',
                f'<div class="pw-card-origin">{escape(character.origin)}</div>',
                (f'<a class="pw-source-link" href="{escape(character.source_url, quote=True)}" target="_blank" rel="noopener noreferrer">Reddit thread ↗</a>'
                 if character.source_url.startswith(("https://", "http://")) else ""),
            ),
            unsafe_allow_html=True,
        )
        if st.button(
            f"Open details for {character.name}",
            key=f"open_{character.id}",
            type="tertiary",
            width="stretch",
        ):
            go(DETAILS, character.id)
        if not repo.is_global_character(character.id):
            _, delete_col = st.columns([4, 1], gap="small")
            if delete_col.button(
                "", icon=":material/delete:", key=f"del_{character.id}", help="Delete", width="stretch"
            ):
                confirm_delete(character.id, character.name)


try:
    database_characters = list_enriched_characters_sync()
    characters = [repo.add_global_character(record) for record in database_characters]
except Exception as exc:
    st.error(f"Could not load enriched characters: {exc}")
    characters = []

with st.container(key="page_head"):
    title_col, new_col = st.columns([4, 1], vertical_alignment="center")
    title_col.markdown(
        f'<div class="pw-pagehead">Characters <span class="pw-count">{len(characters)}</span></div>',
        unsafe_allow_html=True,
    )
    if new_col.button("Fetch character data", icon=":material/download:", type="primary", width="stretch"):
        st.session_state["show_character_fetch"] = True
        st.rerun()

with st.expander("Fetch a character profile from the database", expanded=st.session_state.pop("show_character_fetch", False)):
    st.caption("Search the Respect Threads database, then fetch the character's full profile and enrichment.")
    search_query = st.text_input(
        "Search by character, alias, or slug",
        placeholder="Try a name like Spider-Man or Goku",
        key="global_char_search",
    )
    if search_query.strip():
        try:
            matches = search_characters_sync(search_query, limit=8)
        except Exception as exc:
            st.error(f"Character search is unavailable: {exc}")
            matches = []

        if not matches:
            st.caption("No matching Respect Threads characters found.")
        for index, match in enumerate(matches):
            slug = match.get("slug") or match.get("version_slug")
            character_name = match.get("character_name")
            version_name = match.get("version_name")
            name = (
                f"{character_name} ({version_name})"
                if character_name and version_name and character_name != version_name
                else character_name or version_name or slug or "Unknown"
            )
            verse = match.get("verse_name") or "Unknown verse"
            status = f"✅ {match.get('tier') or 'Enriched'}" if match.get("is_enriched") else "⏳ Enrich on selection"
            left, right = st.columns([5, 1], vertical_alignment="center")
            left.markdown(f"**{name}** · {verse} · {status}")
            if slug and right.button("Fetch data", key=f"global_character_{slug}_{index}", type="secondary"):
                if not match.get("is_enriched"):
                    client_ip = _enrichment_client_id()
                    allowed, remaining = _enrichment_limiter().allow(client_ip, str(slug))
                    if not allowed:
                        st.error("This IP has reached the limit of 5 distinct character enrichments per 24 hours.")
                        st.stop()
                    st.caption(f"Enrichment quota: {remaining} of 5 distinct characters remain for this IP in the next 24 hours.")
                added = False
                try:
                    if match.get("is_enriched"):
                        profile = get_or_process_character_sync(slug)
                    else:
                        with st.spinner("⚡ AntiAgenda Engine: Extracting feats & computing physics tiers..."):
                            profile = get_or_process_character_sync(slug)
                    if profile:
                        repo.add_global_character(profile)
                        st.toast(f"{name} is ready to use.", icon="✅")
                        added = True
                    else:
                        st.warning("That character could not be loaded from the database.")
                except Exception as exc:
                    st.error(f"Could not load {name}: {exc}")
                if added:
                    st.rerun()

if not characters:
    st.markdown(
        '<div class="pw-empty">No enriched character profiles found in the database yet. Search above to fetch one.</div>',
        unsafe_allow_html=True,
    )
else:
    for start in range(0, len(characters), CARDS_PER_ROW):
        columns = st.columns(CARDS_PER_ROW, gap="small")
        for column, character in zip(columns, characters[start : start + CARDS_PER_ROW]):
            with column:
                render_card(character)
