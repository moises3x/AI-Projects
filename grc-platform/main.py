"""GRC Angola — Plataforma de Governança, Risco e Conformidade.

Enterprise GRC SaaS for Angolan critical infrastructure and oil & gas
upstream/midstream operators. Entry point: routes every Streamlit rerun
through the state-machine guard before rendering the active view.
"""

import streamlit as st

from utils.router import enforce_routing_guard, render_current_page

st.set_page_config(
    page_title="GRC Angola — Infraestruturas Críticas",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main():
    enforce_routing_guard()
    render_current_page()


if __name__ == "__main__":
    main()
