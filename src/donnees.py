"""
Chargement du dataset de voitures (format MVTec AD, rendu dans Blender).

Pour chaque vue (avant, arrière, gauche, droite) :
    train/good/            images normales (entraînement)
    test/good/             images normales (test)
    test/<défaut>/         images endommagées
    ground_truth/<défaut>/ masques binaires des défauts

Deux préparations importantes :
  1. On DÉCOUPE la voiture (on enlève le fond noir) avant de réduire l'image,
     sinon les petits défauts (rayures ≈ 0,05 % de l'image) disparaissent.
  2. On RÉPARE les masques qui ont de fines lignes noires (défaut de rendu Blender).
"""
from pathlib import Path

import cv2
import numpy as np

EXT = {".png", ".jpg", ".jpeg", ".bmp"}


def lister_images(dossier):
    dossier = Path(dossier)
    if not dossier.exists():
        return []
    return sorted(p for p in dossier.iterdir() if p.suffix.lower() in EXT and not p.name.startswith("."))


def trouver_vues(racine):
    """Une vue = un dossier qui contient train/ et test/."""
    racine = Path(racine)
    return sorted({p.parent for p in racine.rglob("train") if p.is_dir() and (p.parent / "test").is_dir()})


def trouver_masque(image, dossier_gt):
    """Le masque a le même nom que l'image, ou le nom + _mask (comme MVTec)."""
    for nom in [image.stem, image.stem + "_mask", image.stem + "_gt"]:
        for ext in EXT:
            m = Path(dossier_gt) / (nom + ext)
            if m.exists():
                return m
    return None


def lire_rgb(chemin):
    return cv2.cvtColor(cv2.imread(str(chemin)), cv2.COLOR_BGR2RGB)


def lire_masque(chemin, forme, reparer=True):
    """Masque binaire (True = défaut). Les fines lignes noires sont bouchées par une fermeture."""
    if chemin is None:
        return np.zeros(forme, dtype=bool)
    m = (cv2.imread(str(chemin), cv2.IMREAD_GRAYSCALE) > 127).astype(np.uint8)
    if reparer:
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    return m > 0


def boite_voiture(chemins, seuil=15, marge=0.05):
    """Plus petit rectangle qui contient la voiture sur TOUTES les images de la vue (+ une marge)."""
    x0 = y0 = 10**9
    x1 = y1 = -1
    h = w = 0
    for p in chemins:
        g = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        h, w = g.shape
        ys, xs = np.where(g > seuil)
        if len(xs):
            x0, x1 = min(x0, xs.min()), max(x1, xs.max())
            y0, y1 = min(y0, ys.min()), max(y1, ys.max())
    if x1 < 0:
        return 0, 0, w, h
    mx, my = int((x1 - x0) * marge), int((y1 - y0) * marge)
    return int(max(0, x0 - mx)), int(max(0, y0 - my)), int(min(w, x1 + mx + 1)), int(min(h, y1 + my + 1))


class Vue:
    """Une vue de la voiture : listes d'images, boîte de découpe, préparation des images."""

    def __init__(self, dossier, taille=320, reparer_masques=True):
        self.dossier = Path(dossier)
        self.nom = self.dossier.name.replace("voiture_", "")
        self.taille = taille
        self.reparer = reparer_masques

        self.train = lister_images(self.dossier / "train" / "good")
        self.test = []   # (chemin, type, chemin_masque)
        for d in sorted(x for x in (self.dossier / "test").iterdir() if x.is_dir()):
            for p in lister_images(d):
                m = None if d.name == "good" else trouver_masque(p, self.dossier / "ground_truth" / d.name)
                self.test.append((p, d.name, m))
        self.types = sorted({t for _, t, _ in self.test if t != "good"})
        self.boite = boite_voiture(self.train + [p for p, _, _ in self.test])

    def __repr__(self):
        return f"Vue({self.nom}: {len(self.train)} train, {len(self.test)} test, défauts={self.types}, boîte={self.boite})"

    def preparer_image(self, chemin):
        x0, y0, x1, y1 = self.boite
        img = lire_rgb(chemin)[y0:y1, x0:x1]
        return cv2.resize(img, (self.taille, self.taille), interpolation=cv2.INTER_AREA)

    def preparer_masque(self, chemin_masque, forme_originale=(512, 512)):
        x0, y0, x1, y1 = self.boite
        m = lire_masque(chemin_masque, forme_originale, self.reparer)[y0:y1, x0:x1].astype(np.uint8)
        return cv2.resize(m, (self.taille, self.taille), interpolation=cv2.INTER_NEAREST) > 0

    def charger_train(self):
        return np.stack([self.preparer_image(p) for p in self.train])

    def charger_test(self):
        imgs = np.stack([self.preparer_image(p) for p, _, _ in self.test])
        forme = cv2.imread(str(self.test[0][0]), cv2.IMREAD_GRAYSCALE).shape
        masques = np.stack([self.preparer_masque(m, forme) for _, _, m in self.test])
        types = np.array([t for _, t, _ in self.test])
        noms = [p.name for p, _, _ in self.test]
        return imgs, masques, types, noms
