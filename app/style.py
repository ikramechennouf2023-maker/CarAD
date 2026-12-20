"""
Thème visuel « DEEP-INSPECT AI » : noir carbone, cartes anthracite, accent orange.
"""
import math

import streamlit as st

ORANGE, ROUGE, AMBRE, JAUNE, VERT, CYAN = "#FF5F00", "#EF4444", "#F59E0B", "#EAB308", "#22C55E", "#38BDF8"
NOMS_NIVEAUX = {"CRITICAL": "CRITIQUE", "MAJOR": "MAJEUR", "MINOR": "MINEUR", "OK": "OK"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp, button, input, textarea { font-family: 'Inter', sans-serif; }
.stApp { background: #0A0C10; color: #E6EDF3; }
header[data-testid="stHeader"] { background: transparent; height: 2.6rem; pointer-events: none; }
header[data-testid="stHeader"] * { pointer-events: none; }
header[data-testid="stHeader"] button, header[data-testid="stHeader"] a,
header[data-testid="stHeader"] [data-testid="stStatusWidget"] * { pointer-events: auto; }
.block-container { padding-top: 2.8rem; padding-bottom: 2rem; max-width: 1500px; }
h1, h2, h3 { color: #FFFFFF; letter-spacing: .01em; }

/* ---- barre du haut ---- */
.st-key-topbar { background: #0F1218; border: 1px solid #232834; border-radius: 12px; padding: 12px 16px 14px; margin-bottom: 6px; }
.brand-title { font-size: 2.1rem; font-weight: 800; color: #FFFFFF; letter-spacing: .02em; line-height: 1.1; white-space: nowrap; }
.brand-title span { color: #FF5F00; }
.brand-badge { display: inline-block; font-size: .68rem; color: #FF8A4C; background: rgba(255,95,0,.12);
  border: 1px solid rgba(255,95,0,.35); padding: 2px 9px; border-radius: 999px; margin-top: 4px; }
.status { text-align: right; font-size: .7rem; color: #8B949E; line-height: 1.7; }
.status-pill { display: inline-block; color: #22C55E; background: rgba(34,197,94,.1); border: 1px solid rgba(34,197,94,.3);
  padding: 3px 10px; border-radius: 999px; font-weight: 700; letter-spacing: .03em; }
[class*="st-key-nav_"] [data-testid="stPageLink"] a { justify-content: center; border-radius: 8px; padding: 6px 4px; }
[class*="st-key-nav_"] [data-testid="stPageLink"] p { color: #8B949E; font-size: .78rem; text-align: center; white-space: normal; word-break: keep-all; line-height: 1.15; }
[class*="st-key-nav_"] [data-testid="stPageLink"] a:hover { background: #171B24; }
.st-key-nav_actif [data-testid="stPageLink"] a { background: #171B24; border-bottom: 2px solid #FF5F00; border-radius: 8px 8px 2px 2px; }
.st-key-nav_actif [data-testid="stPageLink"] p { color: #FFFFFF; font-weight: 700; }

/* ---- cartes ---- */
[class*="st-key-panel"] { background: #12151C; border: 1px solid #232834; border-radius: 12px; padding: 14px 16px 18px; }
.panel-title { font-size: .76rem; font-weight: 700; letter-spacing: .08em; color: #9DA7B3; text-transform: uppercase;
  border-bottom: 1px solid #232834; padding-bottom: 8px; margin-bottom: 10px; }
.label { font-size: .68rem; color: #8B949E; text-transform: uppercase; letter-spacing: .06em; }

/* ---- KPIs ---- */
.kpis { display: flex; flex-wrap: wrap; gap: 6px 0; align-items: flex-start; justify-content: space-around; }
.kpi { flex: 1 1 70px; text-align: center; padding: 0 4px; border-left: 1px solid #232834; min-width: 70px; }
.kpi:first-child { border-left: none; }
.kpi-num { white-space: nowrap; font-size: 1.45rem; font-weight: 800; color: #FFFFFF; line-height: 1.1; }
.kpi-lbl { word-break: keep-all; font-size: .6rem; color: #8B949E; text-transform: uppercase; letter-spacing: .05em; }

/* ---- cartes d'anomalies ---- */
.defect { background: #171B24; border: 1px solid #262C3A; border-left: 4px solid #EF4444; border-radius: 8px; padding: 8px 12px; margin-bottom: 4px; }
.defect.MAJOR { border-left-color: #F59E0B; } .defect.MINOR { border-left-color: #EAB308; } .defect.OK { border-left-color: #22C55E; }
.defect.IGNORE { opacity: .45; }
.defect-head { display: flex; justify-content: space-between; align-items: center; }
.defect-name { font-size: .86rem; font-weight: 600; margin-top: 3px; color: #E6EDF3; }
.defect-sub { font-size: .74rem; color: #8B949E; }
.badge { white-space: nowrap; display: inline-block; font-size: .62rem; font-weight: 800; padding: 2px 7px; border-radius: 4px; letter-spacing: .05em; }
.CRITICAL .badge, .badge.CRITICAL { background: rgba(239,68,68,.18); color: #F87171; }
.MAJOR .badge, .badge.MAJOR { background: rgba(245,158,11,.18); color: #FBBF24; }
.MINOR .badge, .badge.MINOR { background: rgba(234,179,8,.18); color: #FDE047; }
.OK .badge, .badge.OK { background: rgba(34,197,94,.18); color: #4ADE80; }
.meta { font-size: .78rem; color: #9DA7B3; line-height: 1.75; }
.meta b { color: #E6EDF3; font-weight: 600; }
.vide { background: #0B0E14; border: 1px dashed #2E3545; border-radius: 10px; padding: 90px 20px; text-align: center; color: #8B949E; }

/* ---- boutons ---- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  border-radius: 8px; font-weight: 700; font-size: .82rem; border: 1px solid #2E3545; background: #171B24; color: #E6EDF3; }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background: linear-gradient(135deg, #FF5F00, #E04F00); color: #FFFFFF; border: none; box-shadow: 0 0 18px rgba(255,95,0,.28); }
.stButton > button[kind="primary"]:hover { background: linear-gradient(135deg, #FF731D, #FF5F00); }
[class*="st-key-mini"] .stButton > button { font-size: .7rem; padding: 2px 6px; min-height: 0; height: 28px; white-space: nowrap; }
[class*="st-key-mini"] .stButton > button p { white-space: nowrap; overflow: visible; }
.vignette { display: flex; flex-direction: column; gap: 3px; margin: 2px 0 4px; }

/* ---- widgets ---- */
[data-testid="stWidgetLabel"] p { font-size: .68rem; color: #8B949E; text-transform: uppercase; letter-spacing: .06em; }
[data-testid="stFileUploaderDropzone"] { background: #0B0E14; border: 1px dashed #2E3545; }
[data-testid="stImage"] img { border-radius: 8px; }
/* uploader en français */
[data-testid="stFileUploaderDropzoneInstructions"] span { display: none; }
[data-testid="stFileUploaderDropzoneInstructions"] > div::before { content: "Glisser-déposer une photo ici"; font-size: .82rem; color: #E6EDF3; }
[data-testid="stFileUploaderDropzoneInstructions"] > div::after { content: "PNG ou JPG · 20 Mo max"; display: block; font-size: .7rem; color: #8B949E; }
[data-testid="stFileUploaderDropzone"] button * { display: none !important; }
[data-testid="stFileUploaderDropzone"] button::after { content: "Parcourir"; font-size: .8rem; }
</style>
"""


def appliquer():
    st.markdown(CSS, unsafe_allow_html=True)


def titre(texte):
    st.markdown(f'<div class="panel-title">{texte}</div>', unsafe_allow_html=True)


def jauge(valeur, sous_titre):
    """Jauge semi-circulaire en SVG (0 à 100)."""
    v = max(0, min(100, valeur))
    a = math.pi * (1 - v / 100)
    x, y = 100 + 80 * math.cos(a), 100 - 80 * math.sin(a)
    couleur = ROUGE if v >= 75 else ORANGE if v >= 50 else JAUNE if v >= 25 else VERT
    return f"""
<svg viewBox="0 0 200 128" width="100%" style="max-width:250px">
  <defs><filter id="lueur"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
  <path d="M 20 100 A 80 80 0 0 1 180 100" stroke="#1F2430" stroke-width="14" fill="none" stroke-linecap="round"/>
  <path d="M 20 100 A 80 80 0 0 1 {x:.1f} {y:.1f}" stroke="{couleur}" stroke-width="14" fill="none" stroke-linecap="round" filter="url(#lueur)"/>
  <text x="100" y="66" text-anchor="middle" font-size="9" fill="#8B949E" letter-spacing="1">INDICE DE DOMMAGE</text>
  <text x="100" y="95" text-anchor="middle" font-size="30" font-weight="800" fill="{couleur}">{v:.0f}<tspan font-size="13" fill="#8B949E"> / 100</tspan></text>
  <text x="100" y="120" text-anchor="middle" font-size="8.5" fill="{couleur}">[{sous_titre}]</text>
</svg>"""


def carte_defaut(niveau, nom, sous, droite, ignore=False):
    st.markdown(f"""
<div class="defect {niveau} {'IGNORE' if ignore else ''}">
  <div class="defect-head"><span class="badge">{NOMS_NIVEAUX.get(niveau, niveau)}</span><span class="defect-sub">{droite}</span></div>
  <div class="defect-name">{nom}</div><div class="defect-sub">{sous}</div>
</div>""", unsafe_allow_html=True)
