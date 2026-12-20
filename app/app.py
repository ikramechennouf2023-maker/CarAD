"""
CarAD · DEEP-INSPECT AI : contrôle des dommages des voitures de location (PatchCore).
Lancer depuis la racine du projet :   streamlit run app/app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

import base  # noqa: E402
import style  # noqa: E402
import vues  # noqa: E402

st.set_page_config(page_title="CarAD", page_icon="🚗", layout="wide", initial_sidebar_state="collapsed")
style.appliquer()
base.init_db()

# Sur le site en ligne : le compte admin est créé à partir des Secrets (jamais écrit dans le code)
if base.nb_utilisateurs() == 0:
    try:
        base.creer_utilisateur("admin", st.secrets["ADMIN_PASSWORD"], "admin", "Administrateur")
        if "AGENT_PASSWORD" in st.secrets:
            base.creer_utilisateur("agent1", st.secrets["AGENT_PASSWORD"], "agent", "Agent 1")
    except Exception:
        pass   # en local (pas de Secrets) : l'app propose de créer le compte admin

u = st.session_state.get("utilisateur")
if not u:
    st.navigation([st.Page(vues.page_connexion, title="Connexion")], position="hidden").run()
    st.stop()

pages = [
    st.Page(vues.page_hub, title="Inspection", url_path="hub", default=True),
    st.Page(vues.page_depart, title="Départ", url_path="depart"),
    st.Page(vues.page_retour, title="Retour", url_path="retour"),
    st.Page(vues.page_analytics, title="Modèle", url_path="analytics"),
    st.Page(vues.page_historique, title="Historique", url_path="historique"),
]
if u["role"] == "admin":
    pages.append(st.Page(vues.page_utilisateurs, title="Opérateurs", url_path="operateurs"))
actuelle = st.navigation(pages, position="hidden")

# ---- barre du haut ----
with st.container(key="topbar"):
    cols = st.columns([1.3] + [1] * len(pages) + [1], vertical_alignment="center")
    cols[0].markdown('<div class="brand-title">Car<span>AD</span></div>', unsafe_allow_html=True)
    for col, p in zip(cols[1:-1], pages):
        with col.container(key="nav_actif" if p.url_path == actuelle.url_path else f"nav_{p.url_path}"):
            st.page_link(p, label=p.title)
    with cols[-1], st.container(key="mini_logout"):
        if st.button("Déconnexion", use_container_width=True):
            st.session_state.clear(); st.rerun()


actuelle.run()
