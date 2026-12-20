"""
La partie IA de l'application : charge les 4 modèles exportés par le notebook
(models/carad_<vue>.pt) et analyse une photo.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
import streamlit as st
import torch

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))
from patchcore import PatchCore  # noqa: E402

DOSSIER_MODELES = RACINE / "models"
VUES = ["avant", "arriere", "gauche", "droite"]
NOMS_VUES = {"avant": "Avant", "arriere": "Arrière", "gauche": "Côté gauche", "droite": "Côté droit"}
SURFACE_MIN = 15          # en pixels (sur 320×320) : plus petit = bruit, ignoré
MARGE_DEPART = 12         # un défaut du retour à moins de 12 px d'un défaut du départ = déjà là


def modeles_disponibles():
    return {v: DOSSIER_MODELES / f"carad_{v}.pt" for v in VUES if (DOSSIER_MODELES / f"carad_{v}.pt").exists()}


@st.cache_resource(show_spinner="Chargement du modèle PatchCore…")
def charger():
    """Le CNN est chargé UNE seule fois, puis gardé en mémoire pour toutes les analyses."""
    poids = not (DOSSIER_MODELES / "SANS_POIDS_IMAGENET").exists()   # (fichier utilisé seulement pour les tests)
    if not poids:
        torch.manual_seed(0)
    pc = PatchCore(device="cuda" if torch.cuda.is_available() else "cpu", poids_imagenet=poids)
    modeles = {v: torch.load(f, map_location="cpu", weights_only=False) for v, f in modeles_disponibles().items()}
    return pc, modeles


def preparer(image_rgb, modele):
    """Même préparation qu'à l'entraînement : image en 512×512, découpe de la voiture, 320×320."""
    if image_rgb.shape[:2] != (512, 512):
        image_rgb = cv2.resize(image_rgb, (512, 512), interpolation=cv2.INTER_AREA)
    x0, y0, x1, y1 = modele["boite"]
    t = modele["taille"]
    return cv2.resize(image_rgb[y0:y1, x0:x1], (t, t), interpolation=cv2.INTER_AREA)


def position(cx, cy, taille):
    lignes = ["haut", "milieu", "bas"]
    colonnes = ["gauche", "centre", "droite"]
    return f"{lignes[min(2, int(3 * cy / taille))]} · {colonnes[min(2, int(3 * cx / taille))]}"


def zones(masque, taille, carte=None):
    """Les défauts trouvés = les taches connectées de la zone rouge (+ leur valeur maximale sur la carte)."""
    n, etiq, stats, centres = cv2.connectedComponentsWithStats(masque.astype(np.uint8), 8)
    res = []
    for i in range(1, n):
        x, y, w, h, surface = stats[i]
        if surface >= SURFACE_MIN:
            m = etiq == i
            res.append({"boite": (int(x), int(y), int(w), int(h)), "surface": int(surface),
                        "position": position(centres[i][0], centres[i][1], taille), "etiquette": i,
                        "masque": m, "pic": float(carte[m].max()) if carte is not None else 0.0})
    return sorted(res, key=lambda d: -d["pic"])


def gravite(zone, seuil_pixel, vmax):
    """Indice 0-1 : 0 = au seuil, 1 = aussi anormal que les pires défauts du test."""
    indice = float(np.clip((zone["pic"] - seuil_pixel) / (vmax - seuil_pixel + 1e-6), 0, 1))
    niveau = "CRITICAL" if indice >= 0.6 or zone["surface"] >= 800 else "MAJOR" if indice >= 0.3 else "MINOR"
    return indice, niveau


def masque_voiture(img):
    """Les pixels de la voiture (pas le fond noir), un peu élargis : un défaut est forcément sur la voiture."""
    v = (cv2.cvtColor(img, cv2.COLOR_RGB2GRAY) > 15).astype(np.uint8)
    v = cv2.morphologyEx(v, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    return cv2.erode(v, np.ones((5, 5), np.uint8)) > 0


def masque_defauts(img, carte, seuil_pixel):
    """Zone rouge = pixels au-dessus du seuil, SUR la voiture, sans les petits points isolés."""
    m = (carte > seuil_pixel) & masque_voiture(img)
    return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0


def seuil_zone(m, facteur=1.0):
    """Seuil des zones rouges : jamais plus bas que 90 % du seuil d'image.
    (Une voiture saine n'atteint presque jamais le seuil d'image : ce qui le dépasse est vraiment anormal.)"""
    return max(m["seuil_pixel"], 0.9 * m["seuil_image"]) * facteur


def analyser(image_rgb, vue, facteur=1.0):
    """facteur = réglage du seuil d'alerte (1 = seuil appris ; < 1 plus sensible ; > 1 moins sensible)."""
    pc, modeles = charger()
    m = modeles[vue]
    img = preparer(image_rgb, m)
    pc.utiliser(m)
    cartes, scores = pc.predire(img[None])
    carte, score = cartes[0], float(scores[0])
    seuil_img, seuil_pix = m["seuil_image"] * facteur, seuil_zone(m, facteur)
    masque = masque_defauts(img, carte, seuil_pix)
    defaut = score > seuil_img
    liste = zones(masque, m["taille"], carte) if defaut else []
    for z in liste:
        z["indice"], z["niveau"] = gravite(z, seuil_pix, m["vmax"])
    return {"vue": vue, "image": img, "carte": carte.astype(np.float32), "score": score, "defaut": bool(defaut),
            "zones": liste, "seuil_image": seuil_img, "seuil_pixel": seuil_pix, "vmax": m["vmax"],
            "score_min": m["score_min"], "masque": masque, "boite": tuple(m["boite"])}


def nouveaux_dommages(zones_retour, zones_depart):
    """Un défaut du retour est NOUVEAU s'il n'y avait aucun défaut au même endroit au départ."""
    if not zones_depart:
        return zones_retour, []
    deja = np.zeros_like(zones_depart[0]["masque"], dtype=np.uint8)
    for z in zones_depart:
        deja[z["masque"]] = 1
    deja = cv2.dilate(deja, np.ones((2 * MARGE_DEPART + 1, 2 * MARGE_DEPART + 1), np.uint8)) > 0
    nouveaux, anciens = [], []
    for z in zones_retour:
        (anciens if (z["masque"] & deja).sum() > 0.3 * z["surface"] else nouveaux).append(z)
    return nouveaux, anciens


# ---------- IMAGES À AFFICHER ----------

def chaleur(res):
    """La carte de chaleur posée sur l'image (bleu = normal, rouge = anormal)."""
    c = np.clip((res["carte"] - res["score_min"] * 0.5) / (res["vmax"] - res["score_min"] * 0.5 + 1e-6), 0, 1)
    couleur = cv2.applyColorMap((c * 255).astype(np.uint8), cv2.COLORMAP_JET)[:, :, ::-1]
    return cv2.addWeighted(res["image"], 0.55, couleur, 0.45, 0)


def entourer(res, nouveaux=None, anciens=()):
    """L'image avec les défauts entourés et numérotés (rouge = nouveau, orange = déjà là au départ)."""
    img = res["image"].copy()
    nouveaux = res["zones"] if nouveaux is None else nouveaux
    for couleur, liste in [((255, 160, 0), anciens), ((230, 30, 30), nouveaux)]:
        for d in liste:
            cs, _ = cv2.findContours(d["masque"].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(img, cs, -1, couleur, 2)
    for k, d in enumerate(nouveaux, 1):
        x, y, w, h = d["boite"]
        cv2.putText(img, str(k), (x + w + 3, max(14, y)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 30, 30), 2)
    return img


def hud(res, couche="Carte de chaleur"):
    """Image principale du canevas : couche choisie + défauts numérotés façon HUD."""
    base_img = {"Photo": res["image"], "Carte de chaleur": chaleur(res),
                "Masque": np.dstack([res.get("masque", np.zeros(res["image"].shape[:2], bool)) * 255] * 3).astype(np.uint8)}
    img = base_img.get(couche, res["image"]).copy()
    # on remet la voiture à ses VRAIES proportions (la découpe était étirée en carré pour le CNN)
    x0, y0, x1, y1 = res.get("boite", (0, 0, 1, 1))
    W = 900
    H = int(np.clip(W * (y1 - y0) / max(1, x1 - x0), 300, 620))
    img = cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)
    kx, ky = W / res["image"].shape[1], H / res["image"].shape[0]
    couleurs = {"CRITICAL": (239, 68, 68), "MAJOR": (245, 158, 11), "MINOR": (234, 179, 8)}
    for n, z in enumerate(res["zones"], 1):
        c = couleurs.get(z.get("niveau"), (239, 68, 68))
        m = cv2.resize(z["masque"].astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(img, cs, -1, c, 2, cv2.LINE_AA)
        x, w = int(z["boite"][0] * kx), int(z["boite"][2] * kx)
        y, h = int(z["boite"][1] * ky), int(z["boite"][3] * ky)
        tx, ty = min(x + w + 18, W - 150), max(22, y - 12)
        cv2.line(img, (x + w, y), (tx - 4, ty + 4), c, 1, cv2.LINE_AA)
        cv2.putText(img, f"DEFAUT {n:02d}", (tx, ty), cv2.FONT_HERSHEY_DUPLEX, 0.5, c, 1, cv2.LINE_AA)
        cv2.putText(img, f"indice {z.get('indice', 0) * 100:.0f}%", (tx, ty + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (230, 237, 243), 1, cv2.LINE_AA)
    return img


# ---------- AFFICHAGE SUR L'IMAGE ENTIÈRE (512×512) : pour le visualiseur 360° ----------

def vers_512(res, masque, forme=(512, 512)):
    """Replace un masque de la voiture découpée (320×320) dans l'image entière."""
    x0, y0, x1, y1 = res["boite"]
    plein = np.zeros(forme, np.uint8)
    plein[y0:y1, x0:x1] = cv2.resize(masque.astype(np.uint8), (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
    return plein > 0


def dessiner_512(photo_rgb, res, nouveaux=None, anciens=()):
    """La photo entière avec les dommages entourés (rouge = nouveau, orange = déjà là) et numérotés."""
    img = cv2.resize(photo_rgb, (512, 512), interpolation=cv2.INTER_AREA) if photo_rgb.shape[:2] != (512, 512) else photo_rgb.copy()
    nouveaux = res["zones"] if nouveaux is None else nouveaux
    for couleur, liste in [((255, 160, 0), anciens), ((239, 68, 68), nouveaux)]:
        for d in liste:
            m = vers_512(res, d["masque"]).astype(np.uint8)
            m = cv2.dilate(m, np.ones((5, 5), np.uint8))
            cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(img, cs, -1, couleur, 2, cv2.LINE_AA)
    for k, d in enumerate(nouveaux, 1):
        ys, xs = np.where(vers_512(res, d["masque"]))
        if len(xs):
            cv2.putText(img, f"{k}", (int(xs.max()) + 6, max(14, int(ys.min()))), cv2.FONT_HERSHEY_DUPLEX, 0.6, (239, 68, 68), 1, cv2.LINE_AA)
    return img


def centre_512(res, zone):
    """Centre d'un dommage dans l'image entière, en fraction (0-1) de la largeur / hauteur."""
    ys, xs = np.where(vers_512(res, zone["masque"]))
    return (float(xs.mean()) / 512, float(ys.mean()) / 512) if len(xs) else (0.5, 0.5)
