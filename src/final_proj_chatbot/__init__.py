from pathlib import Path
import sys

import streamlit as st


# Backend modules use the ``src.backend`` import path. Streamlit may launch with
# the repository's ``src`` directory as its working directory, in which case
# Python needs the repository root on sys.path to resolve that namespace.
_source_dir = Path(__file__).resolve().parent.parent
_repository_root = _source_dir.parent
if (_repository_root / "src" / "backend").is_dir():
    repository_root = str(_repository_root)
    if repository_root not in sys.path:
        sys.path.insert(0, repository_root)


def main() -> None:
    st.set_page_config(page_title="Power Scaling ❤️‍🔥❤️‍🔥❤️‍🔥", layout="centered")
    from final_proj_chatbot.routes import ALL_PAGES

    navigation = st.navigation(ALL_PAGES, position="top")
    navigation.run()


if __name__ == "__main__":
    main()
