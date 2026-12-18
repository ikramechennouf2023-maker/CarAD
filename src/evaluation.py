"""
Mesures et figures pour la détection d'anomalies.

  - Image AUROC : le modèle sait-il dire « cette voiture a un défaut » ?
  - Pixel AUROC : sait-il montrer OÙ est le défaut (comparé aux masques) ?
  - Seuil F1    : le seuil de pixel qui donne la meilleure zone détectée (pour les figures).
"""
import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_auc_score


def evaluer_vue(nom, scores, cartes, masques, types):
    """Tableau : une ligne pour tous les défauts, puis une par type de défaut."""
    lignes = []
    est_def = types != "good"
    for t in ["TOUS"] + sorted(set(types) - {"good"}):
        garde = (types == "good") | (est_def if t == "TOUS" else types == t)
        y = est_def[garde].astype(int)
        lignes.append({
            "vue": nom, "défaut": t, "images": int(garde.sum()),
            "image_AUROC": roc_auc_score(y, scores[garde]),
            "pixel_AUROC": roc_auc_score(masques[garde].ravel(), cartes[garde].ravel()),
        })
    return pd.DataFrame(lignes)


def seuil_pixels(cartes, masques, n=2_000_000, graine=0):
    """Seuil qui maximise le F1 au niveau des pixels (sur un échantillon pour aller vite)."""
    v, m = cartes.ravel(), masques.ravel()
    rng = np.random.default_rng(graine)
    idx = np.concatenate([np.where(m)[0], rng.choice(len(v), min(n, len(v)), replace=False)])
    p, r, s = precision_recall_curve(m[idx], v[idx])
    f1 = 2 * p * r / (p + r + 1e-9)
    return float(s[np.argmax(f1[:-1])])


def figure_exemples(nom, imgs, cartes, masques, types, noms, seuil, vmax=None, par_type=1):
    """Pour chaque type : image | vrai masque | carte de chaleur | zone détectée."""
    choix = []
    for t in ["good"] + sorted(set(types) - {"good"}):
        idx = np.where(types == t)[0][:par_type]
        choix += list(idx)
    vmax = vmax or np.percentile(cartes, 99.9)
    fig, axes = plt.subplots(len(choix), 4, figsize=(13, 3.2 * len(choix)))
    for ligne, i in zip(np.atleast_2d(axes), choix):
        img = imgs[i]
        contour = img.copy()
        cs, _ = cv2.findContours(masques[i].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(contour, cs, -1, (0, 255, 0), 2)
        pred = img.copy()
        zone = cartes[i] > seuil
        pred[zone] = (0.4 * pred[zone] + 0.6 * np.array([255, 0, 0])).astype(np.uint8)
        cs2, _ = cv2.findContours(zone.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(pred, cs2, -1, (255, 255, 0), 1)
        ligne[0].imshow(img); ligne[0].set_title(f"{types[i]} · {noms[i]}", fontsize=9)
        ligne[1].imshow(contour); ligne[1].set_title("vrai défaut (vert)", fontsize=9)
        ligne[2].imshow(img); ligne[2].imshow(cartes[i], cmap="jet", alpha=0.5, vmin=0, vmax=vmax)
        ligne[2].set_title(f"carte de chaleur · score {cartes[i].max():.2f}", fontsize=9)
        ligne[3].imshow(pred); ligne[3].set_title("zone détectée (rouge)", fontsize=9)
        for a in ligne:
            a.axis("off")
    fig.suptitle(f"Vue {nom}", fontsize=13)
    fig.tight_layout()
    return fig


def figure_scores(nom, scores, types):
    """Histogramme des scores : les voitures saines doivent être à gauche, les endommagées à droite."""
    fig, ax = plt.subplots(figsize=(7, 3.2))
    bins = np.linspace(scores.min(), scores.max(), 30)
    ax.hist(scores[types == "good"], bins=bins, alpha=0.7, label="saines (good)", color="#1E7F46")
    ax.hist(scores[types != "good"], bins=bins, alpha=0.7, label="endommagées", color="#C8102E")
    ax.set_xlabel("score d'anomalie de l'image"); ax.set_ylabel("nombre d'images")
    ax.set_title(f"Vue {nom} : séparation des scores"); ax.legend()
    fig.tight_layout()
    return fig
