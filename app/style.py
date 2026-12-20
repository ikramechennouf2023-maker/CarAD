"""
Thème visuel « Futuristic HUD Telemetry » : noir carbone, grille technique, accent orange, HUD cyan.
"""
import math

import streamlit as st

ORANGE, ROUGE, AMBRE, JAUNE, VERT, CYAN = "#FF5F00", "#EF4444", "#F59E0B", "#EAB308", "#22C55E", "#22D3EE"
NOMS_NIVEAUX = {"CRITICAL": "CRITIQUE", "MAJOR": "MAJEUR", "MINOR": "MINEUR", "OK": "OK"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');
html, body, [class*="css"], .stApp, button, input, textarea { font-family: 'Inter', sans-serif; }
.mono, .mono * { font-family: 'JetBrains Mono', ui-monospace, monospace !important; }
.stApp { color: #E6EDF3; background-color: #070A0F;
  background-image: radial-gradient(ellipse at 50% -10%, rgba(255,95,0,.07), transparent 55%),
    linear-gradient(rgba(17,24,39,.55) 1px, transparent 1px), linear-gradient(90deg, rgba(17,24,39,.55) 1px, transparent 1px);
  background-size: 100% 100%, 40px 40px, 40px 40px; }
header[data-testid="stHeader"] { display: none; }
[data-testid="stToolbar"], [data-testid="stDecoration"] { display: none; }
.block-container { padding-top: 1.1rem; padding-bottom: 2rem; max-width: 1560px; }
h1, h2, h3 { color: #FFFFFF; letter-spacing: .01em; }

/* ---- barre du haut ---- */
.st-key-topbar { background: rgba(13,17,23,.92); border: 1px solid #1E293B; border-radius: 12px; padding: 10px 16px; margin-bottom: 4px; }
.brand { display: flex; align-items: center; gap: 12px; min-width: 0; }
.brand-title { font-size: 2rem; font-weight: 800; color: #FFFFFF; letter-spacing: .01em; line-height: 1; white-space: nowrap; }
.brand-title span { color: #FF5F00; }
.brand-sub { font-family: 'JetBrains Mono', monospace; font-size: .56rem; line-height: 1.45; color: #64748B; letter-spacing: .06em;
  border-left: 1px solid #1E293B; padding-left: 10px; }
.status { display: flex; flex-direction: column; align-items: flex-end; gap: 3px; font-family: 'JetBrains Mono', monospace; font-size: .62rem; color: #64748B; white-space: nowrap; }
.status-pill { display: inline-flex; align-items: center; gap: 5px; color: #22C55E; background: rgba(34,197,94,.08);
  border: 1px solid rgba(34,197,94,.3); padding: 2px 8px; border-radius: 999px; font-weight: 700; }
.status-pill::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: #22C55E; box-shadow: 0 0 6px #22C55E; }
.status-op { color: #CBD5E1; } .status-op b { color: #FF5F00; }
[class*="st-key-nav_"] [data-testid="stPageLink"] a { justify-content: center; border-radius: 8px; padding: 6px 2px; }
[class*="st-key-nav_"] [data-testid="stPageLink"] p { color: #94A3B8; font-size: .78rem; text-align: center; white-space: nowrap; line-height: 1.15; }
[class*="st-key-nav_"] [data-testid="stPageLink"] a:hover { background: #121722; }
.st-key-nav_actif [data-testid="stPageLink"] a { position: relative; }
.st-key-nav_actif [data-testid="stPageLink"] a::after { content: ""; position: absolute; left: 22%; right: 22%; bottom: -2px; height: 2px;
  background: #FF5F00; border-radius: 2px; box-shadow: 0 0 10px #FF5F00; }
.st-key-nav_actif [data-testid="stPageLink"] p { color: #FFFFFF; font-weight: 700; }
.st-key-nav_actif [data-testid="stPageLink"] p::before { content: "● "; color: #FF5F00; font-size: .6rem; vertical-align: middle; }

@media (max-width: 1250px) { .brand-sub { display: none; } [class*="st-key-nav_"] [data-testid="stPageLink"] p { font-size: .72rem; } }


/* ---- téléphone ---- */
@media (max-width: 640px) {
  .block-container { padding-left: .6rem; padding-right: .6rem; padding-top: .6rem; }
  .st-key-topbar { padding: 8px 10px; }
  .st-key-topbar [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; overflow-x: auto; gap: 2px; scrollbar-width: none; }
  .st-key-topbar [data-testid="stColumn"] { min-width: auto !important; width: auto !important; flex: 0 0 auto !important; }
  .st-key-topbar .brand-title { font-size: 1.45rem; margin-right: 4px; }
  .st-key-topbar .status { display: none; }
  .st-key-topbar .stButton > button p { font-size: .7rem; }
  [class*="st-key-nav_"] [data-testid="stPageLink"] p { font-size: .74rem; }
  [class*="st-key-panel"] { padding: 10px 12px 12px; }
}

/* ---- cartes ---- */
[class*="st-key-panel"] { background: rgba(13,17,23,.94); border: 1px solid #1E293B; border-radius: 12px; padding: 12px 16px 16px; }
.panel-title { font-size: .72rem; font-weight: 700; letter-spacing: .08em; color: #94A3B8; text-transform: uppercase;
  border-bottom: 1px solid #1E293B; padding-bottom: 8px; margin-bottom: 10px; }
.panel-title em { font-style: normal; color: #FF5F00; }
.label { font-size: .66rem; color: #64748B; text-transform: uppercase; letter-spacing: .07em; }
/* accents d'angle orange */
.crochets, [class*="st-key-panel_plaque"] {
  background-image: linear-gradient(#FF5F00,#FF5F00), linear-gradient(#FF5F00,#FF5F00), linear-gradient(#FF5F00,#FF5F00), linear-gradient(#FF5F00,#FF5F00),
    linear-gradient(#FF5F00,#FF5F00), linear-gradient(#FF5F00,#FF5F00), linear-gradient(#FF5F00,#FF5F00), linear-gradient(#FF5F00,#FF5F00);
  background-repeat: no-repeat;
  background-size: 16px 2px, 2px 16px, 16px 2px, 2px 16px, 16px 2px, 2px 16px, 16px 2px, 2px 16px;
  background-position: top left, top left, top right, top right, bottom left, bottom left, bottom right, bottom right; }

/* ---- bandeau immatriculation ---- */
.st-key-panel_plaque input { font-family: 'JetBrains Mono', monospace !important; font-size: 1.25rem; font-weight: 700; letter-spacing: .14em;
  color: #FFFFFF; background: #070A0F; text-transform: uppercase; }
.st-key-panel_plaque [data-baseweb="input"] { border: 1px solid #334155; border-left: 4px solid #1D4ED8; }
.plaque { display: inline-flex; align-items: stretch; border: 2px solid #CBD5E1; border-radius: 6px; overflow: hidden; background: #0B0F17;
  font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: 1.3rem; color: #FFFFFF; }
.plaque span { padding: 3px 10px; } .plaque span + span { border-left: 2px solid #CBD5E1; }
.bande-val { font-family: 'JetBrains Mono', monospace; font-size: .92rem; font-weight: 700; color: #FFFFFF; margin-top: 4px; overflow-wrap: anywhere; }
.bande-sub { font-size: .72rem; color: #94A3B8; margin-top: 2px; }
.pastille { display: inline-flex; align-items: center; gap: 6px; font-size: .72rem; font-weight: 800; letter-spacing: .05em; padding: 7px 12px;
  border-radius: 8px; white-space: nowrap; }
.pastille.rouge { color: #FCA5A5; background: rgba(239,68,68,.14); border: 1px solid rgba(239,68,68,.6); box-shadow: 0 0 14px rgba(239,68,68,.2); }
.pastille.vert { color: #4ADE80; background: rgba(34,197,94,.1); border: 1px solid rgba(34,197,94,.45); }

/* ---- comparatif départ / retour ---- */
.cmp-tag { display: inline-block; font-size: .64rem; font-weight: 800; letter-spacing: .05em; padding: 2px 8px; border-radius: 4px; margin-bottom: 4px; }
.cmp-tag.ok { color: #4ADE80; background: rgba(34,197,94,.12); border: 1px solid rgba(34,197,94,.4); }
.cmp-tag.ko { color: #FCA5A5; background: rgba(239,68,68,.14); border: 1px solid rgba(239,68,68,.5); }
.cmp-tag.mid { color: #FBBF24; background: rgba(245,158,11,.12); border: 1px solid rgba(245,158,11,.45); }

/* ---- fiche anomalie ---- */
.st-key-panel_fiche { border: 1px solid rgba(239,68,68,.65) !important; box-shadow: 0 0 24px rgba(239,68,68,.12), inset 0 0 0 1px rgba(239,68,68,.12);
  background: linear-gradient(180deg, rgba(239,68,68,.07), rgba(13,17,23,.96) 40%) !important; }
.st-key-panel_ficheok { border-color: rgba(34,197,94,.5) !important; }
.st-key-panel_choix { padding: 6px 14px 4px !important; }
.fiche-titre { font-size: 1.15rem; font-weight: 800; color: #FFFFFF; margin: 6px 0 8px; letter-spacing: .01em; }
.pilules { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
.pilule { font-family: 'JetBrains Mono', monospace; font-size: .68rem; color: #CBD5E1; background: #121722; border: 1px solid #1E293B;
  border-radius: 999px; padding: 3px 10px; white-space: nowrap; }
.sev-lbl { display: flex; justify-content: space-between; font-size: .66rem; font-weight: 700; letter-spacing: .06em; color: #94A3B8; margin-bottom: 4px; }
.sev-lbl b { font-family: 'JetBrains Mono', monospace; color: #F87171; font-size: .8rem; }
.sev { height: 8px; background: #1E293B; border-radius: 999px; overflow: hidden; margin-bottom: 10px; }
.sev div { height: 100%; background: linear-gradient(90deg, #FF5F00, #EF4444); box-shadow: 0 0 10px rgba(239,68,68,.6); border-radius: 999px; }
.fiche-desc { font-size: .8rem; color: #CBD5E1; line-height: 1.55; margin-bottom: 10px; }
.fiche-pied { font-family: 'JetBrains Mono', monospace; font-size: .64rem; color: #64748B; border-top: 1px solid #1E293B; padding-top: 8px; margin-top: 8px; line-height: 1.7; }
.fiche-pied b { color: #CBD5E1; font-weight: 500; }
.st-key-btn_faux .stButton > button { background: rgba(239,68,68,.08); color: #FCA5A5; border: 1px solid rgba(239,68,68,.5); }
.st-key-btn_faux .stButton > button:hover { background: rgba(239,68,68,.18); color: #FFFFFF; border-color: #EF4444; }
.st-key-panel_fiche .stButton > button p { white-space: normal; font-size: .74rem; line-height: 1.2; }
.decision { font-size: .76rem; font-weight: 700; padding: 6px 10px; border-radius: 8px; margin-top: 6px; }
.decision.valide { color: #FFB27A; background: rgba(255,95,0,.12); border: 1px solid rgba(255,95,0,.45); }
.decision.faux { color: #94A3B8; background: #121722; border: 1px solid #334155; }

/* ---- KPIs ---- */
.kpis { display: flex; flex-wrap: wrap; gap: 6px 0; align-items: flex-start; justify-content: space-around; }
.kpi { flex: 1 1 70px; text-align: center; padding: 0 4px; border-left: 1px solid #1E293B; min-width: 70px; }
.kpi:first-child { border-left: none; }
.kpi-num { white-space: nowrap; font-size: 1.45rem; font-weight: 800; color: #FFFFFF; line-height: 1.1; }
.kpi-lbl { word-break: keep-all; font-size: .6rem; color: #8B949E; text-transform: uppercase; letter-spacing: .05em; }

/* ---- cartes d'anomalies ---- */
.defect { background: #121722; border: 1px solid #1E293B; border-left: 4px solid #EF4444; border-radius: 8px; padding: 8px 12px; margin-bottom: 4px; }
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
.vide { background: #070A0F; border: 1px dashed #334155; border-radius: 10px; padding: 90px 20px; text-align: center; color: #8B949E; }

/* ---- boutons ---- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  border-radius: 8px; font-weight: 700; font-size: .82rem; border: 1px solid #334155; background: #121722; color: #E6EDF3; }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background: linear-gradient(135deg, #FF5F00, #E04F00); color: #FFFFFF; border: none; box-shadow: 0 0 18px rgba(255,95,0,.28); }
.stButton > button[kind="primary"]:hover { background: linear-gradient(135deg, #FF731D, #FF5F00); }
[class*="st-key-mini"] .stButton > button { font-size: .7rem; padding: 2px 6px; min-height: 0; height: 28px; white-space: nowrap; }
[class*="st-key-mini"] .stButton > button p { white-space: nowrap; overflow: visible; }
.vignette { display: flex; flex-direction: column; gap: 3px; margin: 2px 0 4px; }

/* ---- widgets ---- */
[data-testid="stWidgetLabel"] p { font-size: .68rem; color: #8B949E; text-transform: uppercase; letter-spacing: .06em; }
[data-testid="stFileUploaderDropzone"] { background: #070A0F; border: 1px dashed #334155; }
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
