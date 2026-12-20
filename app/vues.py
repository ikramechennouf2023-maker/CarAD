"""
Les pages de l'application CarAD.
"""
import base64
import random
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import streamlit as st

import base
import ia_app as ia
import style
import viewer360

MATERIEL = "GPU" if ia.torch.cuda.is_available() else "CPU"   # matériel réellement utilisé par le CNN

# 👉 DOSSIER DES IMAGES BLENDER (pour le mode démo) : copie ici le dossier « blender » de Fifi
# Dataset de Fifi : on cherche à plusieurs endroits (sur le site en ligne : petit échantillon demo_data/voitures)
_CANDIDATS = [base.RACINE / "data" / "blender", base.RACINE / "blender",
              base.RACINE / "blender" / "blender", base.RACINE / "demo_data" / "voitures"]
DOSSIER_BLENDER = next((d for d in _CANDIDATS if (d / "voiture_avant" / "test").exists()), _CANDIDATS[0])

# 👉 RENDUS 360° DE FIFI (script scripts/render_turntable.py) :
#    data/turntable/depart/angle_000.png … angle_350.png   (voiture saine)
#    data/turntable/retour/angle_000.png … angle_350.png   (même voiture, abîmée)
DOSSIER_360 = base.RACINE / "data" / "turntable"
if not DOSSIER_360.exists():
    DOSSIER_360 = base.RACINE / "demo_data" / "turntable"
# angle de la caméra (en degrés) qui correspond à chaque vue du modèle : à vérifier avec les rendus de Fifi
ANGLES_VUES = {"avant": 0, "droite": 90, "arriere": 180, "gauche": 270}


def rendus_360(etat):
    """Liste triée [(angle, chemin)] des rendus 360° (depart ou retour), vide s'ils n'existent pas."""
    d = DOSSIER_360 / etat
    if not d.exists():
        return []
    res = []
    for p in d.iterdir():
        chiffres = "".join(c for c in p.stem if c.isdigit())
        if p.suffix.lower() in {".png", ".jpg", ".jpeg"} and chiffres:
            res.append((float(chiffres), p))
    return sorted(res)


def rendu_cle(etat, vue):
    """Le rendu 360° le plus proche de l'angle d'une vue (celui que l'IA analyse)."""
    rendus = rendus_360(etat)
    if not rendus:
        return None
    cible = ANGLES_VUES[vue]
    return min(rendus, key=lambda r: min(abs(r[0] - cible), 360 - abs(r[0] - cible)))[1]


def lire_rgb_chemin(p):
    return cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB)


def images_360(etat, analyses):
    """Images du visualiseur : tous les rendus 360° (si Fifi les a faits), sinon les 4 vues.
    analyses : {vue: (photo_rgb, res, nouveaux, anciens)} → dommages dessinés sur les angles analysés."""
    rendus = rendus_360(etat)
    cles = {rendu_cle(etat, v): v for v in analyses} if rendus else {}
    def element(angle, vue, image):
        photo, res, nouv, anc = analyses[vue]
        n = len(nouv)
        info = (f"<b style='color:#F87171'>{n} nouveau(x) dommage(s)</b>" if n else "<b style='color:#4ADE80'>aucun nouveau dommage</b>")
        if anc:
            info += f" · <span style='color:#FBBF24'>{len(anc)} déjà présent(s)</span>"
        info += f"<br>vue analysée par l'IA · score {res['score']:.2f}"
        cibles = []
        for k, z in enumerate(nouv, 1):
            x, y = ia.centre_512(res, z)
            cibles.append({"x": x, "y": y, "texte": f"ANOMALIE #{k:02d} | {style.NOMS_NIVEAUX[z['niveau']]} ({100 * z['indice']:.0f}%)",
                           "sous": f"{z['position']} · {z['surface']} px"})
        return {"angle": angle, "image": ia.dessiner_512(photo, res, nouv, anc), "nom": ia.NOMS_VUES[vue], "info": info,
                "alerte": n > 0, "cibles": cibles}
    if rendus:
        liste = []
        for angle, p in rendus:
            if p in cles:
                liste.append(element(angle, cles[p], None))
            else:
                liste.append({"angle": angle, "image": cv2.resize(lire_rgb_chemin(p), (512, 512)), "nom": "", "info": "", "alerte": False})
        return liste
    return [element(ANGLES_VUES[v], v, None) for v in sorted(analyses, key=lambda v: ANGLES_VUES[v])]


# ======================= OUTILS =======================

def lire_photo(fichier):
    img = cv2.imdecode(np.frombuffer(fichier.getvalue(), np.uint8), cv2.IMREAD_COLOR)
    return None if img is None else cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def verifier_modeles():
    dispo = ia.modeles_disponibles()
    if not dispo:
        st.error("Aucun modèle dans `models/`. Lance la partie 7 du notebook Colab, puis copie "
                 "`carad_avant.pt`, `carad_arriere.pt`, `carad_gauche.pt` et `carad_droite.pt` dans `models/`.")
        st.stop()
    return list(dispo)


def demo_disponible():
    return DOSSIER_BLENDER.exists() and any(DOSSIER_BLENDER.rglob("test"))


def voiture_demo(vues, proba_defaut=0.5):
    """Tire au hasard une image de test Blender par vue (saine ou avec défaut)."""
    choix = {}
    for d in [p.parent for p in DOSSIER_BLENDER.rglob("test") if p.is_dir()]:
        vue = d.name.replace("voiture_", "")
        if vue not in vues:
            continue
        types = [t for t in (d / "test").iterdir() if t.is_dir()]
        sains = [t for t in types if t.name == "good"]
        defauts = [t for t in types if t.name != "good"]
        dossier = random.choice(defauts) if (random.random() < proba_defaut and defauts) else (sains or types)[0]
        photos = sorted(p for p in dossier.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"})
        if not photos:
            continue
        photo = random.choice(photos)
        choix[vue] = (photo, dossier.name)
    return choix


def enregistrer(res, photo_rgb, location_id, moment, agent):
    nom = f"{location_id}_{moment}_{res['vue']}"
    photo, carte = base.PHOTOS / f"{nom}.png", base.PHOTOS / f"{nom}.npz"
    cv2.imwrite(str(photo), cv2.cvtColor(photo_rgb, cv2.COLOR_RGB2BGR))
    np.savez_compressed(carte, carte=res["carte"].astype(np.float16), image=res["image"])
    base.ajouter_controle(location_id, moment, res["vue"], str(photo), str(carte), res["score"],
                          res["defaut"], len(res["zones"]), agent)


def relire(controle):
    """Reconstruit l'analyse d'un contrôle enregistré."""
    _, modeles = ia.charger()
    m = modeles[controle["vue"]]
    z = np.load(controle["carte"])
    carte = z["carte"].astype(np.float32)
    masque = ia.masque_defauts(z["image"], carte, ia.seuil_zone(m))
    res = {"vue": controle["vue"], "image": z["image"], "carte": carte, "score": controle["score"],
           "defaut": bool(controle["defaut"]), "vmax": m["vmax"], "score_min": m["score_min"],
           "seuil_image": m["seuil_image"], "seuil_pixel": m["seuil_pixel"], "masque": masque, "boite": tuple(m["boite"])}
    res["zones"] = ia.zones(masque, m["taille"], carte) if res["defaut"] else []
    for zz in res["zones"]:
        zz["indice"], zz["niveau"] = ia.gravite(zz, ia.seuil_zone(m), m["vmax"])
    return res


def indice_dommage(resultats):
    """0-100 : 50 = au seuil d'alerte, 100 = deux fois le seuil (ou plus)."""
    if not resultats:
        return 0
    return float(max(min(100, 50 * r["score"] / r["seuil_image"]) for r in resultats.values()))


def niveau_global(zones):
    for n, mot in [("CRITICAL", "ÉLEVÉE"), ("MAJOR", "MOYENNE"), ("MINOR", "FAIBLE")]:
        if any(z["niveau"] == n for z in zones):
            return mot
    return "AUCUNE"


COUL_NIVEAU = {"ÉLEVÉE": style.ROUGE, "MOYENNE": style.AMBRE, "FAIBLE": style.JAUNE, "AUCUNE": style.VERT}


def png_b64(img):
    _, buf = cv2.imencode(".png", cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    return base64.b64encode(buf.tobytes()).decode()


def rapport_html(resultats, decisions, vehicule, agent):
    """Rapport d'inspection (HTML autonome, images intégrées)."""
    lignes, total = [], 0
    for vue, r in resultats.items():
        for n, z in enumerate(r["zones"], 1):
            total += 1
            etat = decisions.get(f"{vue}_{n}", "à vérifier")
            lignes.append(f"<tr><td>{n:02d}</td><td>{ia.NOMS_VUES[vue]}</td><td>{style.NOMS_NIVEAUX.get(z['niveau'], z['niveau'])}</td><td>{z['position']}</td>"
                          f"<td>{z['surface']} px</td><td>{z['indice'] * 100:.0f} %</td><td>{etat}</td></tr>")
    imgs = "".join(f"<figure><img src='data:image/png;base64,{png_b64(ia.hud(r, 'Photo'))}'><figcaption>{ia.NOMS_VUES[v]} · score {r['score']:.2f}</figcaption></figure>"
                   for v, r in resultats.items())
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Rapport CarAD</title>
<style>body{{font-family:Inter,Arial,sans-serif;background:#0A0C10;color:#E6EDF3;padding:30px}}h1 span{{color:#FF5F00}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #232834;padding:8px;text-align:left}}th{{color:#8B949E}}
figure{{display:inline-block;margin:8px;width:23%}}img{{width:100%;border-radius:8px}}figcaption{{color:#8B949E;font-size:12px}}</style></head>
<body><h1><span>CarAD</span> · Rapport d'inspection</h1>
<p>Véhicule : <b>{vehicule}</b> · Agent : <b>{agent}</b> · Date : {base.maintenant()}</p>
<p>Indice de dommage : <b>{indice_dommage(resultats):.0f}/100</b> · Anomalies : <b>{total}</b></p>
<table><tr><th>n°</th><th>Vue</th><th>Gravité</th><th>Position</th><th>Surface</th><th>Indice</th><th>Décision</th></tr>{''.join(lignes) or '<tr><td colspan=7>Aucune anomalie</td></tr>'}</table>
<div>{imgs}</div><p style="color:#8B949E;font-size:12px">Méthode : PatchCore (Wide-ResNet-50). Le modèle localise les zones anormales ; il ne classe pas le type de défaut.</p></body></html>"""


# ======================= CONNEXION =======================

def page_connexion():
    _, centre, _ = st.columns([1, 1.1, 1])
    with centre:
        st.markdown("<div style='height:8vh'></div>", unsafe_allow_html=True)
        st.markdown('<div class="brand-title" style="font-size:3.4rem;text-align:center">Car<span>AD</span></div>'
                    '<p class="mono" style="text-align:center;color:#64748B;font-size:.68rem;letter-spacing:.08em;margin:.4rem 0 1.2rem">'
                    'AI ANOMALY DETECTION // BLENDER SYNTHETIC ENGINE</p>',
                    unsafe_allow_html=True)
        with st.container(key="panel_login"):
            if base.nb_utilisateurs() == 0:
                style.titre("Premier lancement · compte administrateur")
                with st.form("premier", border=False):
                    ident = st.text_input("Identifiant", value="admin")
                    mdp = st.text_input("Mot de passe", type="password")
                    mdp2 = st.text_input("Confirmer", type="password")
                    if st.form_submit_button("Créer le compte", type="primary", use_container_width=True):
                        if len(mdp) < 6:
                            st.error("Au moins 6 caractères.")
                        elif mdp != mdp2:
                            st.error("Les deux mots de passe sont différents.")
                        else:
                            base.creer_utilisateur(ident.strip(), mdp, "admin", "Administrateur")
                            st.rerun()
                return
            style.titre("Connexion opérateur")
            with st.form("connexion", border=False):
                ident = st.text_input("Identifiant")
                mdp = st.text_input("Mot de passe", type="password")
                if st.form_submit_button("SE CONNECTER →", type="primary", use_container_width=True):
                    u = base.verifier(ident.strip(), mdp)
                    if u:
                        st.session_state.utilisateur = u
                        st.rerun()
                    st.error("Identifiant ou mot de passe incorrect.")


# ======================= INSPECTION HUB =======================

def page_hub():
    vues = verifier_modeles()
    ss = st.session_state
    ss.setdefault("hub", {}); ss.setdefault("photos", {}); ss.setdefault("decisions", {}); ss.setdefault("verite", {})
    if ss.get("vue_active") not in vues:
        ss.vue_active = vues[0]

    # ---- barre de contrôle ----
    with st.container(key="panel_ctrl"):
        c1, c2, c3, c4, c5 = st.columns([2, 2, 2, 2, 1.8], vertical_alignment="bottom")
        locs = base.locations_en_cours()
        vehicule = c1.selectbox("Véhicule", ["Inspection libre (sans location)"] + [f"{l['immatriculation']} · {l['client']}" for l in locs])
        sources = ["Mes photos (upload)"] + (["Démo · retour par immatriculation", "Démo · rendus Blender de Fifi",
                                              "Démo · scénario location (départ → retour)"] if demo_disponible() else [])
        source = c2.selectbox("Source des images", sources)
        c3.selectbox("Vue de la caméra", vues, key="vue_active", format_func=lambda v: ia.NOMS_VUES[v])
        facteur = c4.slider("Seuil d'alerte (× seuil appris)", 0.50, 1.50, 1.00, 0.05)
        lancer = c5.button("🔄 ACTUALISER" if "immatriculation" in source else "🎬 NOUVEAU SCÉNARIO" if "scénario" in source else "🎲 NOUVELLE INSPECTION" if source.startswith("Démo")
                           else "RELANCER L'INSPECTION", type="primary", use_container_width=True)
    vue_active = ss.vue_active

    # ---- démo : retour par immatriculation ----
    if "immatriculation" in source:
        ss.source_prec = source
        page_retour_demo(vues, facteur, vue_active)
        return

    # ---- scénario de démo départ → retour ----
    if "scénario" in source:
        if lancer or ss.get("source_prec") != source or "scenario" not in ss:
            with st.spinner("Scénario en cours : départ, retour, comparaison… (≈ 20 s)"):
                ss.scenario = scenario_location(ss.utilisateur["identifiant"], vues)
        ss.source_prec = source
        afficher_scenario(ss.scenario)
        return

    # ---- choix des photos ----
    ss.setdefault("cle_analyse", None); ss.setdefault("demo_id", 0)
    if source.startswith("Mes photos"):
        with st.expander("📤 Photos du véhicule (1 à 4 vues) · l'analyse se lance toute seule", expanded=not ss.hub):
            cols = st.columns(len(vues))
            ids = []
            for col, v in zip(cols, vues):
                f = col.file_uploader(ia.NOMS_VUES[v], type=["png", "jpg", "jpeg"], key=f"up_{v}")
                if f:
                    ids.append((v, f.file_id))
                    if ss.get(f"id_{v}") != f.file_id:
                        ss.photos[v] = lire_photo(f); ss.verite.pop(v, None); ss[f"id_{v}"] = f.file_id
                else:
                    ss.photos.pop(v, None); ss.pop(f"id_{v}", None)
        cle = ("upload", tuple(ids), facteur)
    else:
        if lancer or ss.get("source_prec") != source or not ss.verite:
            demo = voiture_demo(vues)
            if not demo:
                st.error(f"Aucune image de démo trouvée dans {DOSSIER_BLENDER}")
            ss.photos, ss.verite = {}, {}
            for v, (p, t) in demo.items():
                ss.photos[v] = cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB)
                ss.verite[v] = f"{t} · {p.name}"
            ss.demo_id += 1
        cle = ("demo", ss.demo_id, facteur)
    ss.source_prec = source

    # ---- analyse automatique dès que les photos ou le seuil changent ----
    if lancer or cle != ss.cle_analyse:
        ss.cle_analyse = cle
        photos = {v: img for v, img in ss.photos.items() if img is not None}
        if photos:
            with st.spinner("Inspection PatchCore en cours…"):
                ss.hub = {v: ia.analyser(img, v, facteur) for v, img in photos.items()}
            ss.decisions = {}
        else:
            ss.hub = {}

    res = ss.hub
    gauche, droite = st.columns([2.15, 1], gap="medium")

    # ---- canevas ----
    with gauche, st.container(key="panel_canvas"):
        style.titre("Zone d'inspection du véhicule · vision par ordinateur")
        couche = ss.get("couche", "Carte de chaleur")
        r = res.get(vue_active)
        if r:
            st.image(ia.hud(r, couche), use_container_width=True)
        else:
            st.markdown('<div class="vide"><div style="font-size:1.1rem;font-weight:600;color:#E6EDF3">Zone d\'inspection</div>'
                        '<div style="font-size:.85rem;margin-top:6px">Ajoute des photos dans « Photos du véhicule » : '
                        '<b style="color:#FF5F00">l\'analyse se lance toute seule</b>. Ou choisis la démo Blender.</div></div>', unsafe_allow_html=True)
        st.radio("Couche", ["Photo", "Carte de chaleur", "Masque"], horizontal=True, key="couche",
                 index=1, label_visibility="collapsed")
        cols = st.columns(len(vues))
        for col, v in zip(cols, vues):
            with col:
                rv = res.get(v)
                if rv is None:
                    st.markdown(f'<div class="vide" style="padding:38px 6px;font-size:.75rem">{ia.NOMS_VUES[v]}</div>', unsafe_allow_html=True)
                    continue
                st.image(ia.hud(rv, "Photo"), use_container_width=True)
                n = len(rv["zones"])
                niv, txt = ("CRITICAL", f"⚠ {n} ANOMALIE{'S' if n > 1 else ''}") if n else ("OK", "✓ OK")
                st.markdown(f'<div class="vignette"><span class="label">{ia.NOMS_VUES[v]}</span>'
                            f'<span><span class="badge {niv}">{txt}</span></span></div>', unsafe_allow_html=True)
                with st.container(key=f"mini_voir_{v}"):
                    st.button("Voir", key=f"voir_{v}", use_container_width=True,
                              on_click=lambda v=v: ss.__setitem__("vue_active", v))

    # ---- colonne droite ----
    toutes = [(v, n, z) for v, rv in res.items() for n, z in enumerate(rv["zones"], 1)]
    actives = [(v, n, z) for v, n, z in toutes if ss.decisions.get(f"{v}_{n}") != "ignorée"]
    with droite:
        with st.container(key="panel_tele"):
            style.titre("Télémétrie & niveau de dommage")
            idx = indice_dommage(res)
            sous = "AUCUNE INSPECTION" if not res else "ANOMALIES SÉVÈRES" if idx >= 75 else "ANOMALIES" if idx >= 50 else "VÉHICULE INTACT"
            st.markdown(f'<div style="text-align:center">{style.jauge(idx, sous)}</div>', unsafe_allow_html=True)
            k = st
            moy = np.mean([z["indice"] for _, _, z in actives]) * 100 if actives else 0
            niv = niveau_global([z for _, _, z in actives]) if res else "—"
            k.markdown(f"""<div class="kpis">
  <div class="kpi"><div class="kpi-num">{len(actives)}</div><div class="kpi-lbl">Anomalies</div></div>
  <div class="kpi"><div class="kpi-num">{moy:.0f}%</div><div class="kpi-lbl">Indice moyen</div></div>
  <div class="kpi"><div class="kpi-num" style="color:{COUL_NIVEAU.get(niv, '#8B949E')};font-size:1.05rem;line-height:2rem">{niv}</div><div class="kpi-lbl">Gravité</div></div>
</div>""", unsafe_allow_html=True)

        with st.container(key="panel_triage"):
            style.titre("Détail & tri des anomalies")
            if not res:
                st.caption("Les anomalies trouvées s'afficheront ici après l'inspection.")
            for v, n, z in toutes:
                cle = f"{v}_{n}"
                dec = ss.decisions.get(cle)
                style.carte_defaut(z["niveau"], f"Anomalie {n:02d} · {ia.NOMS_VUES[v]}",
                                   f"zone {z['position']} · {z['surface']} px",
                                   f"indice {z['indice'] * 100:.0f}%" + (f" · {dec}" if dec else ""), ignore=dec == "ignorée")
                with st.container(key=f"mini_{cle}"):
                    b1, b2 = st.columns(2)
                    b1.button("✓ Valider", key=f"ok_{cle}", use_container_width=True,
                              on_click=lambda c=cle: ss.decisions.__setitem__(c, "approuvée"))
                    b2.button("✕ Ignorer", key=f"no_{cle}", use_container_width=True,
                              on_click=lambda c=cle: ss.decisions.__setitem__(c, "ignorée"))
            for v, rv in res.items():
                if not rv["zones"]:
                    style.carte_defaut("OK", f"{ia.NOMS_VUES[v]} · intacte",
                                       f"score {rv['score']:.2f} < seuil {rv['seuil_image']:.2f}", "100 % intacte")

        with st.container(key="panel_meta"):
            style.titre("Source synthétique & modèle")
            _, modeles = ia.charger()
            m = modeles.get(vue_active, {})
            a, b = st.columns([1.7, 1])
            verite = ss.verite.get(vue_active)
            ligne_verite = f'<b>Vérité Blender :</b> <span style="color:{style.CYAN}">{verite}</span>' if verite else ""
            a.markdown(f"""<div class="meta">
<b>Données :</b> rendus Blender 512×512 (format MVTec AD)<br>
<b>Modèle :</b> PatchCore · Wide-ResNet-50 (couches 2+3)<br>
<b>Banque mémoire :</b> {len(m.get('banque', []))} zones · seuil image {m.get('seuil_image', 0):.2f}<br>
<b>Image AUROC (test) :</b> <span style="color:{style.CYAN}">{m.get('image_auroc', 0):.3f}</span><br>{ligne_verite}
</div>""", unsafe_allow_html=True)
            if res.get(vue_active):
                b.image(res[vue_active]["image"], use_container_width=True)
            if res:
                st.download_button("VALIDER LE TRI & GÉNÉRER LE RAPPORT", rapport_html(res, ss.decisions, vehicule, ss.utilisateur["nom"]),
                                   file_name=f"rapport_carad_{base.maintenant().replace(' ', '_').replace(':', 'h')}.html",
                                   mime="text/html", type="primary", use_container_width=True)
                csv = pd.DataFrame([{"vue": v, "anomalie": n, "gravite": style.NOMS_NIVEAUX.get(z["niveau"]), "position": z["position"],
                                     "surface_px": z["surface"], "indice": round(z["indice"], 3),
                                     "decision": ss.decisions.get(f"{v}_{n}", "")} for v, n, z in toutes])
                st.download_button("Exporter les anomalies (CSV)", csv.to_csv(index=False).encode(), "anomalies_carad.csv",
                                   "text/csv", use_container_width=True)


# ======================= DÉPART / RETOUR =======================

def quatre_photos(cle):
    vues = verifier_modeles()
    cols = st.columns(len(vues))
    fichiers = {}
    for col, v in zip(cols, vues):
        with col:
            fichiers[v] = st.file_uploader(ia.NOMS_VUES[v], type=["png", "jpg", "jpeg"], key=f"{cle}_{v}")
            if fichiers[v]:
                st.image(fichiers[v], use_container_width=True)
    return fichiers


def photos_demo_depart(vues, abimee=False):
    """Photos de départ : voiture saine, ou (abimee=True) avec 1 à 2 vues déjà abîmées (images de défauts du dataset)."""
    photos = {}
    deja = set(random.sample(vues, random.choice([1, 2]))) if abimee and demo_disponible() else set()
    for v in vues:
        if v in deja:
            types = sorted(d.name for d in (DOSSIER_BLENDER / f"voiture_{v}" / "test").iterdir() if d.is_dir() and d.name != "good")
            t = random.choice(types)
            trouve = _chercher(v, t, True)
            if trouve:
                p, img, _ = trouve
                photos[v] = (img, f"déjà abîmée : {t} · {p.name}")
                continue
        p = None if abimee else rendu_cle("depart", v)
        if p is None:
            choix = [x for x in sorted((DOSSIER_BLENDER / f"voiture_{v}" / "test" / "good").iterdir())
                     if x.suffix.lower() in {".png", ".jpg", ".jpeg"}] if (DOSSIER_BLENDER / f"voiture_{v}").exists() else []
            p = random.choice(choix) if choix else None
        if p is not None:
            photos[v] = (lire_rgb_chemin(p), p.name)
    return photos


def page_depart():
    u = st.session_state.utilisateur
    ss = st.session_state
    vues = verifier_modeles()
    with st.container(key="panel_dep"):
        style.titre("Départ de location · état du véhicule")
        c1, c2 = st.columns(2)
        immat = c1.text_input("Immatriculation", placeholder="12345-A-6")
        client = c2.text_input("Client")
        demo = (demo_disponible() or bool(rendus_360("depart"))) and st.toggle(
            "📸 Utiliser les photos de démo (rendus Blender de Fifi)", value=True)
        if demo:
            d1, d2 = st.columns([3, 1], vertical_alignment="bottom")
            etat = d1.radio("État de la voiture au départ",
                            ["Saine", "Déjà abîmée (1 à 2 dommages)"], horizontal=True, key="etat_dep_demo",
                            disabled=not demo_disponible())
            abimee = etat.startswith("Déjà")
            autres = d2.button("🔄 AUTRES PHOTOS", use_container_width=True)
            if autres or "photos_dep_demo" not in ss or set(ss.photos_dep_demo) != set(vues) \
                    or ss.get("photos_dep_abimee") != abimee:
                with st.spinner("Choix des photos de démo…"):
                    ss.photos_dep_demo = photos_demo_depart(vues, abimee)
                ss.photos_dep_abimee = abimee
            photos = {v: img for v, (img, _) in ss.photos_dep_demo.items()}
            cols = st.columns(len(vues))
            for col, v in zip(cols, vues):
                if v in photos:
                    col.image(photos[v], caption=f"{ia.NOMS_VUES[v]} · {ss.photos_dep_demo[v][1]}", use_container_width=True)
        else:
            fichiers = quatre_photos("dep")
            photos = {v: lire_photo(f) for v, f in fichiers.items() if f is not None}
        manque = [ia.NOMS_VUES[v] for v in vues if v not in photos]
        if manque:
            st.caption("Il manque : " + ", ".join(manque))
        go = st.button("ENREGISTRER LE DÉPART", type="primary", disabled=bool(manque) or not immat or not client)
    if go:
        loc = base.nouvelle_location(immat, client, u["identifiant"])
        ss.pop("photos_dep_demo", None)
        with st.container(key="panel_dep_res"):
            style.titre(f"Location n° {loc} · {immat.upper()} · {client}")
            cols = st.columns(len(photos))
            with st.spinner("Analyse des 4 vues…"):
                for col, (v, photo) in zip(cols, photos.items()):
                    res = ia.analyser(photo, v)
                    enregistrer(res, photo, loc, "depart", u["identifiant"])
                    col.image(ia.hud(res, "Photo"), use_container_width=True)
                    badge = (f'<span class="badge MAJOR">{len(res["zones"])} DÉFAUT(S) DÉJÀ PRÉSENT(S)</span>'
                             if res["zones"] else '<span class="badge OK">OK</span>')
                    col.markdown(f'<span class="label">{ia.NOMS_VUES[v]}</span> {badge}', unsafe_allow_html=True)
            st.success(f"Départ enregistré pour {immat.upper()}. Pour la démo du retour : onglet Inspection → "
                       "« Démo · retour par immatriculation », puis tape cette immatriculation.")


def afficher_comparaison(blocs, total, verites=None, cle="panel_ret_res"):
    """Départ | Retour | nouveaux dommages, pour chaque vue."""
    with st.container(key=cle):
        couleur = style.ROUGE if total else style.VERT
        texte = f"{total} NOUVEAU(X) DOMMAGE(S) PENDANT LA LOCATION" if total else "VÉHICULE RENDU SANS NOUVEAU DOMMAGE"
        st.markdown(f'<div style="font-size:1.4rem;font-weight:800;color:{couleur};margin-bottom:8px">{texte}</div>', unsafe_allow_html=True)
        for v, dep, res, nouveaux, anciens in blocs:
            style.titre(ia.NOMS_VUES[v])
            c1, c2, c3 = st.columns([1, 1, 1.1])
            vd, vr = (verites or {}).get(v, ("", ""))
            if dep:
                c1.image(ia.entourer(dep), caption="Départ" + (f" · vérité : {vd}" if vd else ""), use_container_width=True)
            c2.image(ia.entourer(res, nouveaux, anciens),
                     caption="Retour (rouge = nouveau · orange = déjà là)" + (f" · vérité : {vr}" if vr else ""), use_container_width=True)
            with c3:
                if not nouveaux:
                    style.carte_defaut("OK", "Aucun nouveau dommage",
                                       f"{len(anciens)} défaut(s) déjà présent(s) au départ" if anciens else "vue intacte", "")
                for n, z in enumerate(nouveaux, 1):
                    style.carte_defaut(z["niveau"], f"Nouveau dommage {n:02d}", f"zone {z['position']} · {z['surface']} px", "NOUVEAU")


def page_retour():
    u = st.session_state.utilisateur
    en_cours = base.locations_en_cours()
    with st.container(key="panel_ret"):
        style.titre("Retour de location · comparaison départ / retour")
        if not en_cours:
            st.info("Aucune location en cours. Enregistre d'abord un départ."); return
        loc = st.selectbox("Location", en_cours,
                           format_func=lambda l: f"n° {l['id']} · {l['immatriculation']} · {l['client']} · départ {l['date_depart']}")
        fichiers = quatre_photos(f"ret{loc['id']}")
        manque = [ia.NOMS_VUES[v] for v, f in fichiers.items() if f is None]
        if manque:
            st.caption("Il manque : " + ", ".join(manque))
        go = st.button("COMPARER DÉPART / RETOUR", type="primary", disabled=bool(manque))
    if not go:
        return
    departs = {c["vue"]: c for c in base.controles(loc["id"], "depart")}
    total, blocs = 0, []
    with st.spinner("Analyse et comparaison…"):
        for v, f in fichiers.items():
            photo = lire_photo(f)
            res = ia.analyser(photo, v)
            enregistrer(res, photo, loc["id"], "retour", u["identifiant"])
            dep = relire(departs[v]) if v in departs else None
            nouveaux, anciens = ia.nouveaux_dommages(res["zones"], dep["zones"] if dep else [])
            for d in nouveaux:
                base.ajouter_dommage(loc["id"], v, d)
            total += len(nouveaux)
            blocs.append((v, dep, res, nouveaux, anciens))
    base.terminer_location(loc["id"], u["identifiant"], total)
    afficher_comparaison(blocs, total)



# ======================= SCÉNARIO DE DÉMO (départ → retour) =======================

def _chercher(vue, dossier, veut_defaut, sauf=(), essais=8):
    """Cherche une image de test que le modèle analyse comme prévu (pour une démo fiable)."""
    photos = [p for p in sorted((DOSSIER_BLENDER / f"voiture_{vue}" / "test" / dossier).glob("*"))
              if p.suffix.lower() in {".png", ".jpg", ".jpeg"} and p.name not in sauf]
    random.shuffle(photos)
    secours = None
    for p in photos[:essais]:
        img = cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB)
        r = ia.analyser(img, vue)
        secours = secours or (p, img, r)
        if (r["defaut"] and r["zones"]) if veut_defaut else not r["defaut"]:
            return p, img, r
    return secours


def scenario_location(agent, vues):
    """Crée une location de démo : départ (avec parfois un défaut déjà présent), puis retour avec de nouveaux défauts."""
    types = {v: sorted(d.name for d in (DOSSIER_BLENDER / f"voiture_{v}" / "test").iterdir() if d.is_dir() and d.name != "good")
             for v in vues}
    ordre = random.sample(vues, len(vues))
    deja = ordre[0]                 # 1 vue : défaut déjà présent au départ (même photo au retour)
    nouvelles = ordre[1:3]          # 2 vues : nouveau défaut au retour
    loc = base.nouvelle_location(f"DEMO-{random.randint(1000, 9999)}", "Client démo", agent)
    blocs, verites, total = [], {}, 0
    for v in vues:
        if v == deja:
            t = random.choice(types[v]); p, img, r_dep = _chercher(v, t, True)
            p2, img2, r_ret = p, img, ia.analyser(img, v)
            verites[v] = (f"{t} · {p.name}", f"{t} (le même) · {p.name}")
        else:
            p, img, r_dep = _chercher(v, "good", False)
            if v in nouvelles:
                t = random.choice(types[v]); p2, img2, r_ret = _chercher(v, t, True)
                verites[v] = (f"saine · {p.name}", f"{t} · {p2.name}")
            else:
                p2, img2, r_ret = _chercher(v, "good", False, sauf=(p.name,))
                verites[v] = (f"saine · {p.name}", f"saine · {p2.name}")
        enregistrer(r_dep, img, loc, "depart", agent)
        enregistrer(r_ret, img2, loc, "retour", agent)
        r_ret["image_orig"] = img2
        nouveaux, anciens = ia.nouveaux_dommages(r_ret["zones"], r_dep["zones"])
        for d in nouveaux:
            base.ajouter_dommage(loc, v, d)
        total += len(nouveaux)
        blocs.append((v, r_dep, r_ret, nouveaux, anciens))
    base.terminer_location(loc, agent, total)
    return {"location": base.location(loc), "blocs": blocs, "verites": verites, "total": total}


def afficher_scenario(sc):
    l = sc["location"]
    with st.container(key="panel_scen"):
        style.titre("Scénario de démo · location complète (départ → retour)")
        st.markdown(f"""<div class="meta">
<b>Location n° {l['id']} :</b> {l['immatriculation']} · {l['client']} · départ {l['date_depart']} · retour {l['date_retour']}<br>
① <b>Départ :</b> l'agent photographie les 4 vues · ② <b>Retour :</b> nouvelles photos · ③ l'IA compare<br>
<span style="color:#F59E0B">Orange</span> = défaut déjà présent au départ (pas compté) ·
<span style="color:#EF4444">Rouge</span> = NOUVEAU dommage · la « vérité » vient des données Blender
</div>""", unsafe_allow_html=True)
    viewer360.afficher(images_360("aucun", {b[0]: (b[2]["image_orig"], b[2], b[3], b[4]) for b in sc["blocs"]}),
                       titre="Voiture au retour · glisse pour tourner autour")
    afficher_comparaison(sc["blocs"], sc["total"], sc["verites"], cle="panel_scen_res")
    st.caption("Cette location est enregistrée : tu la retrouves dans l'onglet Historique.")



# ======================= DÉMO : RETOUR PAR IMMATRICULATION =======================

def normaliser_plaque(p):
    return "".join(c for c in str(p).upper() if c.isalnum())


def retour_demo(loc, agent, vues, facteur=1.0):
    """Simule le retour de la voiture : rendus 360° « retour » de Fifi, sinon 1 à 2 vues avec un nouveau défaut."""
    departs = {c["vue"]: c for c in base.controles(loc["id"], "depart")}
    # rendus 360° « retour » seulement si la voiture est partie saine (sinon les dommages du départ disparaîtraient)
    a_rendus = bool(rendus_360("retour")) and not any(relire(c)["zones"] for c in departs.values())
    # les nouveaux dommages vont de préférence sur des vues encore intactes au départ
    intactes = [v for v in vues if v in departs and not relire(departs[v])["zones"]] or [v for v in vues if v in departs]
    abimees = set() if a_rendus else set(random.sample(intactes, min(len(intactes), random.choice([1, 2]))))
    analyses, blocs, verites, total = {}, [], {}, 0
    for v in vues:
        if v not in departs:
            continue
        dep = relire(departs[v])
        if a_rendus:
            p = rendu_cle("retour", v); img = lire_rgb_chemin(p)
            res = ia.analyser(img, v, facteur); verites[v] = ("départ", f"rendu 360° retour · {p.name}")
        elif v in abimees:
            types = sorted(d.name for d in (DOSSIER_BLENDER / f"voiture_{v}" / "test").iterdir() if d.is_dir() and d.name != "good")
            t = random.choice(types)
            p, img, _ = _chercher(v, t, True)
            res = ia.analyser(img, v, facteur)
            verites[v] = ("départ", f"NOUVEAU : {t} · {p.name}")
        else:
            img = lire_rgb_chemin(departs[v]["photo"])
            res = ia.analyser(img, v, facteur)
            verites[v] = ("départ", "inchangée" + (" (dommage déjà présent au départ)" if dep["zones"] else ""))
        enregistrer(res, img, loc["id"], "retour", agent)
        nouveaux, anciens = ia.nouveaux_dommages(res["zones"], dep["zones"])
        for d in nouveaux:
            base.ajouter_dommage(loc["id"], v, d)
        total += len(nouveaux)
        analyses[v] = (img, res, nouveaux, anciens)
        blocs.append((v, dep, res, nouveaux, anciens))
    base.terminer_location(loc["id"], agent, total)
    return {"location": base.location(loc["id"]), "analyses": analyses, "blocs": blocs, "verites": verites, "total": total}


def _cases_bandeau(cases, r, en_cours):
    """Remplit le bandeau immatriculation : statut, nouveaux dommages, dates."""
    l = r["location"]
    reste = ", ".join(x["immatriculation"] for x in en_cours) or "AUCUNE"
    cases[0].markdown(f'<div class="label">Voitures en location</div><div class="bande-val">{reste}</div>'
                      f'<div class="bande-sub">location n° {l["id"]} · {l["client"]} · rendue (retour démo)</div>', unsafe_allow_html=True)
    n = r["total"]
    cases[1].markdown(f'<span class="pastille rouge">⚠ {n} NOUVEAU{"X" if n > 1 else ""} DOMMAGE{"S" if n > 1 else ""}</span>' if n
                      else '<span class="pastille vert">✓ AUCUN NOUVEAU DOMMAGE</span>', unsafe_allow_html=True)
    cases[2].markdown(f'<div class="label">Départ</div><div class="bande-val">{l["date_depart"]}</div>', unsafe_allow_html=True)
    cases[3].markdown(f'<div class="label">Retour</div><div class="bande-val">{l["date_retour"]}</div>', unsafe_allow_html=True)


def afficher_retour_demo(r, vue_active):
    ss = st.session_state
    ss.setdefault("decisions_retour", {})
    l = r["location"]
    # toutes les nouvelles anomalies, de la plus grave à la moins grave
    anomalies = sorted(((v, k, z) for v, (_, _, nouv, _) in r["analyses"].items() for k, z in enumerate(nouv, 1)),
                       key=lambda a: -a[2]["indice"])
    gauche, droite = st.columns([62, 38], gap="small")

    with droite:
        choix = None
        if len(anomalies) > 1:
            with st.container(key="panel_choix"):
                choix = st.radio("Anomalie affichée", range(len(anomalies)), horizontal=True, key=f"anom_{l['id']}",
                                 format_func=lambda i: f"#{anomalies[i][1]:02d} · {ia.NOMS_VUES[anomalies[i][0]]}")
        elif anomalies:
            choix = 0
        focus = anomalies[choix][0] if anomalies else vue_active
        bloc = next((b for b in r["blocs"] if b[0] == focus), r["blocs"][0])
        v, dep, res, nouveaux, anciens = bloc

        # ---- comparatif départ / retour ----
        with st.container(key="panel_cmp"):
            n = r["total"]
            style.titre((f'<em>{n} nouveau(x) dommage(s)</em> pendant la location' if n else "Aucun nouveau dommage")
                        + f" · comparatif départ vs retour · {ia.NOMS_VUES[v]}")
            c1, c2 = st.columns(2)
            with c1:
                tag = (f'<span class="cmp-tag mid">DÉPART · {len(dep["zones"])} DÉJÀ PRÉSENT(S)</span>' if dep["zones"]
                       else '<span class="cmp-tag ok">DÉPART · VÉHICULE SAIN</span>')
                st.markdown(tag, unsafe_allow_html=True)
                st.image(ia.entourer(dep), use_container_width=True)
            with c2:
                tag = ('<span class="cmp-tag ko">RETOUR · ANOMALIE DÉTECTÉE</span>' if nouveaux
                       else '<span class="cmp-tag ok">RETOUR · OK</span>')
                st.markdown(tag, unsafe_allow_html=True)
                st.image(ia.entourer(res, nouveaux, anciens), use_container_width=True)
            verite = r["verites"].get(v, ("", ""))[1]
            if verite:
                st.markdown(f'<div class="mono" style="font-size:.66rem;color:#64748B">fichier retour : {verite}</div>', unsafe_allow_html=True)

        # ---- fiche anomalie ----
        _, modeles = ia.charger()
        m = modeles[v]
        auroc = m.get("image_auroc")
        pied = (f'<div class="fiche-pied">MODÈLE <b>PatchCore · Wide-ResNet-50</b> · vue <b>{v}</b> · {MATERIEL}<br>'
                f'SCORE IMAGE <b>{res["score"]:.2f}</b> / SEUIL <b>{res["seuil_image"]:.2f}</b>'
                + (f' · AUROC IMAGE <b>{auroc:.3f}</b>' if auroc is not None else "") + "</div>")
        if anomalies:
            _, k, z = anomalies[choix]
            sev = max(1, round(100 * z["indice"]))
            with st.container(key="panel_fiche"):
                st.markdown(f"""
<div style="display:flex;justify-content:space-between;align-items:center">
  <span class="badge {z['niveau']}">{style.NOMS_NIVEAUX[z['niveau']]}</span><span class="label">Fiche anomalie</span></div>
<div class="fiche-titre">NOUVEAU DOMMAGE #{k:02d}</div>
<div class="pilules"><span class="pilule">VUE : {ia.NOMS_VUES[v].upper()}</span><span class="pilule">ZONE : {z['position'].upper()}</span>
  <span class="pilule">SURFACE : {z['surface']} px</span></div>
<div class="sev-lbl"><span>SÉVÉRITÉ · {style.NOMS_NIVEAUX[z['niveau']]}</span><b>{sev}%</b></div>
<div class="sev"><div style="width:{sev}%"></div></div>
<div class="fiche-desc">Zone anormale <b>absente au départ</b> et détectée au retour sur la vue {ia.NOMS_VUES[v].lower()}.
Pic d'anomalie <span class="mono">{z['pic']:.2f}</span> pour un seuil de zone de <span class="mono">{ia.seuil_zone(m):.2f}</span>.
À vérifier par l'agent avant facturation au client.</div>""", unsafe_allow_html=True)
                cle = (l["id"], v, k)
                b1, b2 = st.columns(2)
                if b1.button("✓ VALIDER L'ANOMALIE", type="primary", use_container_width=True, key=f"val_{cle}"):
                    ss.decisions_retour[cle] = "valide"
                with b2, st.container(key="btn_faux"):
                    if st.button("✕ FAUX POSITIF", use_container_width=True, key=f"faux_{cle}"):
                        ss.decisions_retour[cle] = "faux"
                d = ss.decisions_retour.get(cle)
                if d == "valide":
                    st.markdown('<div class="decision valide">✓ Anomalie validée par l\'agent : dommage à facturer.</div>', unsafe_allow_html=True)
                elif d == "faux":
                    st.markdown('<div class="decision faux">✕ Marquée comme faux positif : non facturée.</div>', unsafe_allow_html=True)
                st.markdown(pied, unsafe_allow_html=True)
        else:
            with st.container(key="panel_ficheok"):
                st.markdown(f"""<span class="badge OK">OK</span>
<div class="fiche-titre">VÉHICULE RENDU SANS NOUVEAU DOMMAGE</div>
<div class="fiche-desc">Les 4 vues du retour correspondent à l'état du départ
{('(les défauts déjà présents au départ ne sont pas comptés)' if any(b[2]["zones"] for b in r["blocs"]) else '')}.</div>{pied}""",
                            unsafe_allow_html=True)

    with gauche:
        viewer360.afficher(images_360("retour", r["analyses"]), hauteur=540,
                           titre="Voiture au retour · inspection HUD 3D", depart=ia.NOMS_VUES[focus])

    with st.expander("Détail des 4 vues · départ | retour"):
        afficher_comparaison(r["blocs"], r["total"], r["verites"], cle="panel_rdemo_res")
    st.caption("Ce retour est enregistré : la location est terminée et visible dans l'onglet Historique.")


def page_retour_demo(vues, facteur=1.0, vue_active=None):
    ss = st.session_state
    ss.setdefault("retours_demo", {})
    en_cours = base.locations_en_cours()
    with st.container(key="panel_plaque"):
        c1, c2, c3, c4, c5 = st.columns([1.45, 1.7, 1.35, 1, 1], vertical_alignment="center")
        plaque = c1.text_input("Immatriculation", placeholder="12345-A-6", key="plaque_demo")
        cases = [c2.empty(), c3.empty(), c4.empty(), c5.empty()]
        cases[0].markdown('<div class="label">Voitures en location</div><div class="bande-val">'
                          + (", ".join(x["immatriculation"] for x in en_cours) or "AUCUNE") + '</div>'
                          + ('' if en_cours else '<div class="bande-sub">Enregistre d\'abord un départ (onglet Départ).</div>'),
                          unsafe_allow_html=True)
    if not plaque:
        return
    cible = normaliser_plaque(plaque)
    deja = next((r for r in ss.retours_demo.values() if normaliser_plaque(r["location"]["immatriculation"]) == cible), None)
    loc = next((x for x in en_cours if normaliser_plaque(x["immatriculation"]) == cible), None)
    if loc:
        with st.spinner("La voiture revient… analyse des 4 vues et comparaison avec le départ"):
            ss.retours_demo[loc["id"]] = retour_demo(loc, ss.utilisateur["identifiant"], vues, facteur)
        r = ss.retours_demo[loc["id"]]
    elif deja:
        r = deja
    else:
        st.warning(f"Aucune voiture en location avec l'immatriculation « {plaque} ».")
        return
    _cases_bandeau(cases, r, base.locations_en_cours())
    afficher_retour_demo(r, vue_active or vues[0])


# ======================= HISTORIQUE =======================

def page_historique():
    locs = base.toutes_locations()
    with st.container(key="panel_hist"):
        style.titre("Historique de la flotte · locations et contrôles")
        if not locs:
            st.info("Aucune location pour l'instant."); return
        df = pd.DataFrame(locs)
        df["statut"] = df["statut"].map({"en_cours": "🟡 en cours", "terminee": "🟢 terminée"})
        st.dataframe(df[["id", "immatriculation", "client", "date_depart", "agent_depart", "date_retour",
                         "agent_retour", "statut", "nouveaux_dommages"]], hide_index=True, use_container_width=True)
        loc = st.selectbox("Détail", locs, format_func=lambda l: f"n° {l['id']} · {l['immatriculation']} · {l['client']}")
    ctr = base.controles(loc["id"])
    with st.container(key="panel_hist_det"):
        for moment, nom in [("depart", "Départ"), ("retour", "Retour")]:
            liste = sorted([c for c in ctr if c["moment"] == moment], key=lambda c: ia.VUES.index(c["vue"]))
            if not liste:
                continue
            style.titre(nom)
            cols = st.columns(4)
            for col, c in zip(cols, liste):
                if Path(c["carte"]).exists():
                    col.image(ia.entourer(relire(c)), caption=f"{ia.NOMS_VUES[c['vue']]} · score {c['score']:.2f}", use_container_width=True)
        dmg = base.dommages(loc["id"])
        if dmg:
            style.titre("Nouveaux dommages au retour")
            st.dataframe(pd.DataFrame(dmg)[["vue", "position", "surface"]], hide_index=True, use_container_width=True)


# ======================= MODEL ANALYTICS =======================

def page_analytics():
    vues = verifier_modeles()
    _, modeles = ia.charger()
    with st.container(key="panel_an"):
        style.titre("Analyse du modèle · PatchCore par vue")
        cols = st.columns(len(vues))
        for col, v in zip(cols, vues):
            m = modeles[v]
            col.markdown(f"""<div class="kpi" style="border:none;text-align:left">
<div class="kpi-lbl">{ia.NOMS_VUES[v]}</div><div class="kpi-num" style="color:{style.ORANGE}">{m['image_auroc']:.3f}</div>
<div class="kpi-lbl">Image AUROC</div></div>
<div class="meta" style="margin-top:6px">banque : <b>{len(m['banque'])}</b> zones<br>seuil image : <b>{m['seuil_image']:.2f}</b><br>
seuil pixel : <b>{m['seuil_pixel']:.2f}</b><br>découpe : <b>{tuple(m['boite'])}</b></div>""", unsafe_allow_html=True)
    csv = base.RACINE / "models" / "resultats_auroc.csv"
    with st.container(key="panel_an2"):
        style.titre("Résultats détaillés (notebook)")
        if csv.exists():
            R = pd.read_csv(csv)
            for col, t in [("image_AUROC", "Image AUROC"), ("pixel_AUROC", "Pixel AUROC")]:
                st.markdown(f"**{t}**")
                st.dataframe(R.pivot(index="vue", columns="défaut", values=col).round(3), use_container_width=True)
        else:
            st.caption("Copie `resultats_auroc.csv` (dossier Drive `carad-resultats/`) dans `models/` pour voir le détail par défaut.")
    locs = pd.DataFrame(base.toutes_locations())
    dmg = pd.DataFrame(base.dommages())
    with st.container(key="panel_an3"):
        style.titre("Activité de la flotte")
        n = len(locs)
        term = int((locs["statut"] == "terminee").sum()) if n else 0
        avec = int(((locs["statut"] == "terminee") & (locs["nouveaux_dommages"] > 0)).sum()) if n else 0
        st.markdown(f"""<div class="kpis">
<div class="kpi"><div class="kpi-num">{n}</div><div class="kpi-lbl">Locations</div></div>
<div class="kpi"><div class="kpi-num">{n - term}</div><div class="kpi-lbl">En cours</div></div>
<div class="kpi"><div class="kpi-num" style="color:{style.ROUGE}">{avec}</div><div class="kpi-lbl">Rendues avec dommage</div></div>
<div class="kpi"><div class="kpi-num">{len(base.controles())}</div><div class="kpi-lbl">Photos analysées</div></div></div>""", unsafe_allow_html=True)
        if not dmg.empty:
            g1, g2 = st.columns(2)
            g1.bar_chart(dmg["vue"].map(ia.NOMS_VUES).value_counts(), color=style.ORANGE)
            g2.bar_chart(dmg["position"].value_counts(), color=style.CYAN)


# ======================= OPÉRATEURS =======================

def page_utilisateurs():
    with st.container(key="panel_users"):
        style.titre("Opérateurs & rôles")
        st.dataframe(pd.DataFrame(base.utilisateurs()), hide_index=True, use_container_width=True)
        with st.form("nouveau", border=False):
            c1, c2, c3, c4 = st.columns(4)
            ident = c1.text_input("Identifiant")
            nom = c2.text_input("Nom")
            role = c3.selectbox("Rôle", ["agent", "admin"])
            mdp = c4.text_input("Mot de passe", type="password")
            if st.form_submit_button("AJOUTER", type="primary"):
                if not ident or len(mdp) < 6:
                    st.error("Identifiant obligatoire et mot de passe d'au moins 6 caractères.")
                else:
                    base.creer_utilisateur(ident.strip(), mdp, role, nom); st.rerun()
        autres = [x["identifiant"] for x in base.utilisateurs() if x["identifiant"] != st.session_state.utilisateur["identifiant"]]
        if autres:
            c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
            cible = c1.selectbox("Supprimer un compte", autres)
            if c2.button("Supprimer", use_container_width=True):
                base.supprimer_utilisateur(cible); st.rerun()
