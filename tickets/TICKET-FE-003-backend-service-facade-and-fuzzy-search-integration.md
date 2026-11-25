# TICKET-FE-003: Database Autocomplete & On-Demand Ingestion Search Integration

- **Status:** Open
- **Priority:** P1 (Integration)
- **Component:** Frontend Service / Streamlit Character Selection
- **Target Files:**
  - `src/final_proj_chatbot/service/backend_service.py`
  - `src/final_proj_chatbot/pages/character_list.py`
  - `src/final_proj_chatbot/pages/arena.py`
  - `src/final_proj_chatbot/models/CharacterRepository.py`
- **Backend Dependency:** [TICKET-008: Backend Service Facade & Fuzzy Search API](file:///mnt/data/Workspaces/Projects/AntiAgenda/tickets/TICKET-008-backend-service-facade-and-fuzzy-search.md)
- **Assignee:** Frontend Developer

---

## 1. Objective
Connect the Streamlit frontend to the backend service facade (`src/backend/service.py`) and Supabase Cloud PostgreSQL database. Currently, the frontend only loads manually created characters from browser `LocalStorage`. This ticket integrates the **15,000+ character master list** via fuzzy trigram search (`pg_trgm`), enables instant selection in the Arena and Character List, and provides on-demand enrichment with real-time UI feedback.

---

## 2. Technical Requirements

### 2.1 Frontend Service Bridge (`src/final_proj_chatbot/service/backend_service.py`)
Provide synchronous wrappers for Streamlit's execution model:

```python
from typing import Any, Optional
import src.backend.service as backend

def search_characters_sync(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """Fuzzy trigram search querying Supabase characters and character_versions."""
    return backend.search_characters_sync(query, limit=limit)

def get_or_process_character_sync(slug: str) -> Optional[dict[str, Any]]:
    """Retrieves enriched character profile (<15ms if cached, or runs on-demand pipeline)."""
    return backend.get_or_process_character_sync(slug)
```

---

### 2.2 Autocomplete & Character Search UI (`character_list.py` & `arena.py`)

#### A. Global Character Search Bar
- Add a search input with live typing debouncing or `st.selectbox` / `st.multiselect`:
  ```python
  search_query = st.text_input("🔍 Search 15,000+ Respect Threads...", key="global_char_search")
  if search_query:
      matches = search_characters_sync(search_query, limit=8)
      # Render selectable suggestions with verse and enrichment status badges:
      # e.g. "Son Goku (Base) [Dragon Ball] - ✅ Enriched (Tier 5-C)"
      # e.g. "Peter Parker (Earth-616) [Marvel] - ⏳ Click to Enrich"
  ```

#### B. On-Demand Enrichment Loading State
When a user selects an un-enriched skeleton:
- Display a sleek Streamlit spinner:
  ```python
  with st.spinner("⚡ AntiAgenda Engine: Extracting feats & computing physics tiers..."):
      profile = get_or_process_character_sync(selected_slug)
  ```
- Once enriched, the character is immediately committed to Supabase and cached. Subsequent selections load in **<15ms**.

---

### 2.3 Hybrid Character Repository (`src/final_proj_chatbot/models/CharacterRepository.py`)
Allow the frontend to seamlessly support both:
1. **Local Custom Characters:** User-created fighters in browser `LocalStorage`.
2. **Global Canon Characters:** Enriched fighters loaded from Supabase PostgreSQL.

---

## 3. Acceptance Criteria
- [ ] Users can search 15,000+ characters by name, alias, or slug with typo tolerance (`pg_trgm`).
- [ ] Selecting an un-enriched character triggers the on-demand enrichment pipeline with user-friendly loading status.
- [ ] Selecting an already-enriched character returns in <15ms without UI stutter.
- [ ] Enriched characters can be directly selected as Fighter 1 or Fighter 2 in the Arena.
- [ ] Seamlessly callable from Streamlit without `RuntimeError: This event loop is already running`.
