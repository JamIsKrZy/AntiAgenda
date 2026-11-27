"""Small read-only UI pieces shared by the character pages."""

from html import escape

import streamlit as st

from final_proj_chatbot.routes import CHARACTERS, go


def blocks(*parts: str) -> str:
    """Joins HTML blocks with blank lines so markdown leaves their contents alone."""
    return "\n\n".join(parts)


def _text(value: str) -> str:
    """Escapes user text for safe use inside HTML."""
    return escape(value or "").replace("\n", "<br>")


def portrait_html(image: str, name: str = "") -> str:
    if image:
        return (
            f'<div><img class="pw-portrait" src="{escape(image, quote=True)}" '
            f'alt="{escape(name, quote=True)}"></div>'
        )
    return '<div class="pw-portrait pw-portrait--empty">No portrait</div>'


def chips_html(items: list[str]) -> str:
    if not items:
        return '<div class="pw-muted">None yet</div>'
    chips = "".join(f'<span class="pw-chip">{_text(item)}</span>' for item in items)
    return f'<div class="pw-chips">{chips}</div>'


def tier_badge_html(tier: str = "") -> str:
    """Renders a prominent Power Tier Badge with distinct styling."""
    if tier and tier.strip():
        return f'<div class="pw-tier-badge">{_text(tier)}</div>'
    return '<div class="pw-tier-badge pw-tier-badge--unverified">Tier: Unverified</div>'


def metrics_strip_html(metrics: dict | None) -> str:
    """Renders a 4-card metric strip (AP, Reaction Speed, Travel Speed, Reach)."""
    m = metrics or {}
    ap_desc = m.get("peak_joules_descriptor") or (
        f"{m['peak_joules']:.2e} Joules" if m.get("peak_joules") is not None else "Unverified"
    )
    rxn_desc = m.get("peak_reaction_speed_descriptor") or (
        f"{m['peak_reaction_speed_ms']:,.0f} m/s" if m.get("peak_reaction_speed_ms") is not None else "Unverified"
    )
    travel_desc = m.get("peak_travel_speed_descriptor") or (
        f"{m['peak_travel_speed_ms']:,.0f} m/s" if m.get("peak_travel_speed_ms") is not None else "Unverified"
    )
    range_desc = m.get("peak_range_descriptor") or (
        f"{m['peak_range_m']:,.0f} m" if m.get("peak_range_m") is not None else "Unverified"
    )

    cards = [
        (
            "Attack Potency (AP)",
            ap_desc,
            f"{m['peak_joules']:.2e} Joules" if m.get("peak_joules") is not None and m.get("peak_joules_descriptor") else "",
        ),
        (
            "Reaction Speed",
            rxn_desc,
            f"{m['peak_reaction_speed_ms']:,.0f} m/s" if m.get("peak_reaction_speed_ms") is not None and m.get("peak_reaction_speed_descriptor") else "",
        ),
        (
            "Travel / Flight Speed",
            travel_desc,
            f"{m['peak_travel_speed_ms']:,.0f} m/s" if m.get("peak_travel_speed_ms") is not None and m.get("peak_travel_speed_descriptor") else "",
        ),
        (
            "Combat Reach",
            range_desc,
            f"{m['peak_range_m']:,.0f} m" if m.get("peak_range_m") is not None and m.get("peak_range_descriptor") else "",
        ),
    ]

    cards_html = "".join(
        f'<div class="pw-metric-card">'
        f'<div class="pw-metric-label">{_text(title)}</div>'
        f'<div class="pw-metric-value">{_text(val)}</div>'
        f'{f"<div class=\'pw-metric-sub\'>{_text(sub)}</div>" if sub else ""}'
        f'</div>'
        for title, val, sub in cards
    )
    return f'<div class="pw-metrics-strip">{cards_html}</div>'


STANDARD_CATEGORIES = [
    ("Power_AP", "Attack Potency (AP)"),
    ("Strength", "Strength"),
    ("Speed", "Combat Speed"),
    ("Durability", "Durability"),
    ("Combat_I2Q", "Combat IQ & Skill"),
    ("Endurance_Stamina", "Endurance & Stamina"),
    ("Range", "Combat Reach / Range"),
    ("Agility_Mobility", "Agility & Mobility"),
]


def stat_matrix_html(stat_matrix_10: dict | None) -> str:
    """Renders the 10-Point Powerscaling Matrix including Hax and Weaknesses."""
    sm = stat_matrix_10 or {}

    # 1. Standard 8 Categories Grid
    cards_html = []
    for cat_key, display_name in STANDARD_CATEGORIES:
        c_data = sm.get(cat_key) or {}
        if isinstance(c_data, dict):
            rating = c_data.get("rating") or "Unverified"
            highlight = c_data.get("highlight") or "None verified"
            count = c_data.get("verified_feat_count", 0)
        else:
            rating = str(c_data) if c_data else "Unverified"
            highlight = "None verified"
            count = 0

        plural_s = "feat" if count == 1 else "feats"
        card = (
            f'<div class="pw-stat-card">'
            f'<div class="pw-stat-header">'
            f'<span class="pw-stat-cat">{_text(display_name)}</span>'
            f'<div class="pw-stat-chips">'
            f'<span class="pw-stat-rating">{_text(rating)}</span>'
            f'<span class="pw-stat-count">{count} {plural_s}</span>'
            f'</div>'
            f'</div>'
            f'<div class="pw-stat-highlight">"{_text(highlight)}"</div>'
            f'</div>'
        )
        cards_html.append(card)

    grid_html = f'<div class="pw-matrix-grid">{"".join(cards_html)}</div>'

    # 2. Hax & Special Abilities Section
    hax_data = sm.get("Hax_Abilities") or {}
    hax_tier = hax_data.get("hax_tier") or "None"
    abilities = hax_data.get("abilities") or []
    tier_class = hax_tier.lower()

    ability_cards = []
    for ab in abilities:
        ab_name = ab.get("name") or "Special Ability"
        act_type = ab.get("activation_type") or "Active"
        act_speed = ab.get("activation_speed") or ""
        bypass = bool(ab.get("durability_bypass", False))
        range_lim = ab.get("range_limit") or ""
        desc = ab.get("description") or ""

        tags = []
        if bypass:
            tags.append('<span class="pw-tag pw-tag--bypass">⚡ Durability Bypass</span>')
        if act_type:
            tags.append(f'<span class="pw-tag pw-tag--{_text(act_type.lower())}">{_text(act_type)}</span>')
        if act_speed:
            tags.append(f'<span class="pw-tag">{_text(act_speed)}</span>')
        if range_lim:
            tags.append(f'<span class="pw-tag">Range: {_text(range_lim)}</span>')

        tags_html = f'<div class="pw-hax-tags">{"".join(tags)}</div>' if tags else ""
        desc_html = f'<div class="pw-hax-desc">{_text(desc)}</div>' if desc else ""

        ability_cards.append(
            f'<div class="pw-hax-card">'
            f'<div class="pw-hax-name">{_text(ab_name)}</div>'
            f'{tags_html}'
            f'{desc_html}'
            f'</div>'
        )

    abilities_content = (
        f'<div class="pw-hax-list">{"".join(ability_cards)}</div>'
        if ability_cards
        else '<div class="pw-muted">No special hax abilities verified.</div>'
    )

    hax_html = (
        f'<div class="pw-hax-section">'
        f'<div class="pw-hax-top">'
        f'<span class="pw-hax-title">Hax & Special Abilities</span>'
        f'<span class="pw-hax-badge pw-hax-badge--{_text(tier_class)}">{_text(hax_tier)} Tier Hax</span>'
        f'</div>'
        f'{abilities_content}'
        f'</div>'
    )

    # 3. Weaknesses & Anti-Feats Card
    weak_data = sm.get("Weaknesses_AntiFeats") or {}
    vulnerabilities = weak_data.get("vulnerabilities") or []

    if vulnerabilities:
        items = "".join(f'<li class="pw-weakness-item">{_text(v)}</li>' for v in vulnerabilities)
        weak_content = f'<ul class="pw-weakness-list">{items}</ul>'
    else:
        weak_content = '<div class="pw-muted">No notable weaknesses or anti-feats verified.</div>'

    weak_html = (
        f'<div class="pw-weakness-card">'
        f'<div class="pw-weakness-title">⚠️ Weaknesses & Anti-Feats</div>'
        f'{weak_content}'
        f'</div>'
    )

    return f"{grid_html}\n\n{hax_html}\n\n{weak_html}"


def equipment_html(equipment: list[dict] | None) -> str:
    """Renders character equipment inventory with disarm indicator and granted traits."""
    if not equipment:
        return '<div class="pw-muted">No standard gear recorded</div>'

    items_html = []
    for item in equipment:
        name = item.get("name") or "Gear"
        eq_type = item.get("type") or "Equipment"
        can_disarm = bool(item.get("can_be_disarmed", False))
        grants = item.get("grants") or []
        desc = item.get("description") or ""

        disarm_badge = (
            '<span class="pw-eq-disarmable">⚠️ Disarmable</span>'
            if can_disarm
            else '<span class="pw-eq-bound">🛡️ Inherent / Bound</span>'
        )

        grant_chips = ""
        if isinstance(grants, list) and grants:
            grant_chips = "".join(f'<span class="pw-eq-grant">{_text(str(g))}</span>' for g in grants)
        elif isinstance(grants, str) and grants.strip():
            grant_chips = f'<span class="pw-eq-grant">{_text(grants)}</span>'

        tags_row = f'<div class="pw-eq-tags">{disarm_badge}{grant_chips}</div>'
        desc_row = f'<div class="pw-eq-desc">{_text(desc)}</div>' if desc else ""

        items_html.append(
            f'<div class="pw-equipment-card">'
            f'<div class="pw-eq-title-row">'
            f'<span class="pw-eq-name">{_text(name)}</span>'
            f'<span class="pw-eq-type">{_text(eq_type)}</span>'
            f'</div>'
            f'{tags_row}'
            f'{desc_row}'
            f'</div>'
        )

    return f'<div class="pw-equipment-list">{"".join(items_html)}</div>'


def best_feats_html(best_feats: list[dict] | None) -> str:
    """Renders top peak verified feat receipts."""
    if not best_feats:
        return '<div class="pw-empty" style="padding: 1.5rem;">No verified peak feat receipts available.</div>'

    cards = []
    for f in best_feats:
        cat = f.get("category") or ""
        title = f.get("title") or "Verified Feat"
        metric = f.get("metric") or ""
        receipt = f.get("receipt") or ""

        cat_tag = f'<span class="pw-tag" style="margin-right: 0.4rem;">{_text(cat)}</span>' if cat else ""

        cards.append(
            f'<div class="pw-receipt-card">'
            f'<div class="pw-receipt-top">'
            f'<span class="pw-receipt-title">{cat_tag}{_text(title)}</span>'
            f'{f"<span class=\'pw-receipt-metric\'>{_text(metric)}</span>" if metric else ""}'
            f'</div>'
            f'{f"<div class=\'pw-receipt-proof\'>{_text(receipt)}</div>" if receipt else ""}'
            f'</div>'
        )

    return f'<div class="pw-receipts-list">{"".join(cards)}</div>'


def granular_feats_html(feats: list) -> str:
    """Renders all granular feats for the deep-dive expander."""
    if not feats:
        return '<div class="pw-empty" style="padding: 1rem;">No granular feat receipts recorded.</div>'

    cards = []
    for f in feats:
        if isinstance(f, dict):
            title = f.get("title") or f.get("name") or "Feat"
            desc = f.get("raw_proof") or f.get("receipt") or f.get("description") or ""
            cat = f.get("category") or ""
            scale = f.get("energy_scale") or f.get("speed_scale") or f.get("range_scale") or ""
            scale_val = scale.value if hasattr(scale, "value") else str(scale) if scale else ""

            top_row = [f'<span class="pw-receipt-title">{_text(title)}</span>']
            if cat:
                top_row.insert(0, f'<span class="pw-tag" style="margin-right: 0.4rem;">{_text(str(cat))}</span>')
            if scale_val:
                top_row.append(f'<span class="pw-receipt-metric">{_text(scale_val)}</span>')

            cards.append(
                f'<div class="pw-feat" style="margin-bottom: 0.5rem;">'
                f'<div class="pw-receipt-top">{"".join(top_row)}</div>'
                f'<div class="pw-receipt-proof" style="margin-top: 0.25rem;">{_text(desc)}</div>'
                f'</div>'
            )
        else:
            # CharacterFeat dataclass or generic object
            desc = getattr(f, "description", "") or getattr(f, "name", "")
            cards.append(f'<div class="pw-feat">{_text(desc)}</div>')

    return f'<div class="pw-feats">{cards_html if (cards_html := "".join(cards)) else ""}</div>'


def feats_html(feats: list) -> str:
    if not feats:
        return '<div class="pw-empty">No feats recorded.</div>'
    cards = "".join(f'<div class="pw-feat">{_text(f.description)}</div>' for f in feats)
    return f'<div class="pw-feats">{cards}</div>'


def render_not_found() -> None:
    st.markdown(
        '<div class="pw-empty">We couldn\'t find this character.</div>',
        unsafe_allow_html=True,
    )
    if st.button("Back to characters", icon=":material/arrow_back:"):
        go(CHARACTERS)


@st.dialog("Delete character")
def confirm_delete(character_id: str, name: str) -> None:
    """Asks first. The actual delete runs in the Characters page (see pending_delete)."""
    st.markdown(
        f'<div class="pw-dialog-name">{_text(name)}</div>', unsafe_allow_html=True
    )
    st.write("This character will be removed from this browser. This can't be undone.")
    with st.container(key="confirm_delete"):
        cancel_col, delete_col = st.columns(2)
        if cancel_col.button("Cancel", width="stretch"):
            st.rerun()
        if delete_col.button("Delete", type="primary", width="stretch"):
            st.session_state["pending_delete"] = character_id
            st.rerun()