"""
Vérifie le dataset de voitures (format MVTec AD) créé dans Blender.
Usage :  python verifier_donnees.py CHEMIN_DU_DOSSIER
Résultat : un bilan dans le terminal + des images de contrôle dans le dossier "verification/".
"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
SORTIE = Path("verification")
SORTIE.mkdir(exist_ok=True)


def images(dossier):
    if not dossier.exists():
        return []
    return sorted(p for p in dossier.iterdir() if p.suffix.lower() in EXT and not p.name.startswith("."))


def trouver_masque(img, dossier_gt):
    """Cherche le masque d'une image : même nom, ou nom + _mask (comme MVTec)."""
    for nom in [img.stem, img.stem + "_mask", img.stem + "_gt"]:
        for ext in EXT:
            m = dossier_gt / (nom + ext)
            if m.exists():
                return m
    return None


racine = Path(sys.argv[1] if len(sys.argv) > 1 else ".").expanduser()
if not racine.exists():
    sys.exit(f"❌ Dossier introuvable : {racine}")

# Une « vue » = un dossier qui contient train/ et test/
vues = sorted({p.parent for p in racine.rglob("train") if p.is_dir() and (p.parent / "test").is_dir()})
if not vues:
    sys.exit("❌ Aucune vue trouvée (il faut des dossiers avec train/ et test/ dedans).")

total_fichiers = sum(1 for p in racine.rglob("*") if p.is_file() and p.suffix.lower() in EXT)
print(f"\n📂 Dossier : {racine}")
print(f"🖼️  Fichiers image au total : {total_fichiers}   (attendu : 1180)")
print(f"🚗 Vues trouvées : {', '.join(v.name for v in vues)}   (attendu : 4)\n")

problemes_total = 0
for vue in vues:
    print("=" * 70)
    print(f"🚗 VUE : {vue.name}")
    print("=" * 70)
    problemes = []

    train_good = images(vue / "train" / "good")
    test_good = images(vue / "test" / "good")
    defauts = sorted(d.name for d in (vue / "test").iterdir() if d.is_dir() and d.name != "good")
    print(f"  train/good : {len(train_good):4d}   (attendu 120) {'✅' if len(train_good) == 120 else '⚠️'}")
    print(f"  test/good  : {len(test_good):4d}   (attendu 35)  {'✅' if len(test_good) == 35 else '⚠️'}")

    # Tailles et formats de toutes les images de la vue
    tailles, modes = Counter(), Counter()
    for p in train_good + test_good:
        with Image.open(p) as im:
            tailles[im.size] += 1
            modes[im.mode] += 1

    exemples = []   # (image, masque, défaut) pour la figure
    for d in defauts:
        imgs = images(vue / "test" / d)
        gt_dir = vue / "ground_truth" / d
        masques = images(gt_dir)
        sans_masque, mauvaise_taille, non_binaire, vide = [], [], [], []
        couverture = []
        for p in imgs:
            with Image.open(p) as im:
                tailles[im.size] += 1
                modes[im.mode] += 1
                taille_img = im.size
            m = trouver_masque(p, gt_dir)
            if m is None:
                sans_masque.append(p.name)
                continue
            with Image.open(m) as mk:
                a = np.array(mk.convert("L"))
                if mk.size != taille_img:
                    mauvaise_taille.append(f"{p.name} {taille_img} ≠ masque {mk.size}")
            valeurs = np.unique(a)
            if len(valeurs) > 2:
                non_binaire.append(f"{p.name} ({len(valeurs)} valeurs)")
            if (a > 127).sum() == 0:
                vide.append(p.name)
            couverture.append((a > 127).mean() * 100)
            if len([e for e in exemples if e[2] == d]) < 2:
                exemples.append((p, m, d))

        ok = len(imgs) == 14 and len(masques) == 14 and not (sans_masque or mauvaise_taille or vide)
        cov = f"défaut ≈ {np.mean(couverture):.2f} % de l'image" if couverture else ""
        print(f"  test/{d:<10}: {len(imgs):3d} images · {len(masques):3d} masques   {cov}  {'✅' if ok else '⚠️'}")
        for titre, liste in [("sans masque", sans_masque), ("taille différente", mauvaise_taille),
                             ("masque NON binaire (gris)", non_binaire), ("masque VIDE (tout noir)", vide)]:
            if liste:
                problemes.append(f"{d} · {titre} : {len(liste)} → ex. {liste[:3]}")

    print(f"  tailles d'image : {dict(tailles)}")
    print(f"  modes couleur   : {dict(modes)}  (RGB = normal, RGBA = avec transparence)")
    if len(tailles) > 1:
        problemes.append(f"plusieurs tailles d'image : {dict(tailles)}")
    if len(defauts) != 5:
        problemes.append(f"{len(defauts)} types de défauts trouvés au lieu de 5 : {defauts}")

    if problemes:
        print("  ❌ PROBLÈMES :")
        for pb in problemes:
            print("     -", pb)
    else:
        print("  ✅ Aucun problème trouvé pour cette vue")
    problemes_total += len(problemes)

    # Figure de contrôle : image | masque | superposition rouge
    if exemples:
        fig, axes = plt.subplots(len(exemples), 3, figsize=(10, 3.1 * len(exemples)))
        axes = np.atleast_2d(axes)
        for ligne, (p, m, d) in zip(axes, exemples):
            img = np.array(Image.open(p).convert("RGB"))
            msk = np.array(Image.open(m).convert("L").resize(Image.open(p).size)) > 127
            sup = img.copy()
            sup[msk] = (0.45 * sup[msk] + 0.55 * np.array([255, 0, 0])).astype(np.uint8)
            for ax, im, t in zip(ligne, [img, msk, sup], [f"{d} · {p.name}", "masque", "superposition"]):
                ax.imshow(im, cmap="gray" if im is msk else None)
                ax.set_title(t, fontsize=9)
                ax.axis("off")
        plt.suptitle(f"Vue {vue.name} : le rouge doit tomber PILE sur le défaut", fontsize=12)
        plt.tight_layout()
        f = SORTIE / f"controle_{vue.name}.png"
        plt.savefig(f, dpi=90)
        plt.close()
        print(f"  🖼️  image de contrôle : {f}\n")

print("=" * 70)
print("✅ TOUT EST BON" if problemes_total == 0 else f"⚠️ {problemes_total} problème(s) à régler avec Fifi (voir ci-dessus)")
print(f"👀 Ouvre le dossier '{SORTIE}/' pour voir si les masques tombent bien sur les défauts.")
