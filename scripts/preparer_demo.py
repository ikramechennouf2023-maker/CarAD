"""Copie un PETIT échantillon du dataset dans demo_data/ pour le site en ligne.

Usage (depuis le dossier carad) :  python scripts/preparer_demo.py
"""
import random
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
CANDIDATS = [RACINE / "data" / "blender", RACINE / "blender", RACINE / "blender" / "blender"]
SOURCE = next((d for d in CANDIDATS if (d / "voiture_avant" / "test").exists()), CANDIDATS[0])
SORTIE = RACINE / "demo_data" / "voitures"
NB_GOOD, NB_DEFAUT = 8, 3          # par vue : 8 voitures saines + 3 images par type de défaut
random.seed(0)

if not SOURCE.exists():
    raise SystemExit(f"❌ Dataset introuvable : {SOURCE}")
shutil.rmtree(SORTIE, ignore_errors=True)
total = 0
for vue in sorted(d for d in SOURCE.iterdir() if d.is_dir() and (d / "test").exists()):
    for dossier in sorted(d for d in (vue / "test").iterdir() if d.is_dir()):
        images = sorted(p for p in dossier.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"})
        choix = random.sample(images, min(NB_GOOD if dossier.name == "good" else NB_DEFAUT, len(images)))
        dest = SORTIE / vue.name / "test" / dossier.name
        dest.mkdir(parents=True, exist_ok=True)
        for p in choix:
            shutil.copy2(p, dest / p.name); total += 1
            gt = vue / "ground_truth" / dossier.name
            if gt.exists():
                for m in gt.glob(p.stem + "*"):
                    (SORTIE / vue.name / "ground_truth" / dossier.name).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(m, SORTIE / vue.name / "ground_truth" / dossier.name / m.name); total += 1

tt = RACINE / "data" / "turntable"
if tt.exists():
    shutil.copytree(tt, RACINE / "demo_data" / "turntable", dirs_exist_ok=True)
    print("✅ rendus 360° copiés")
taille = sum(f.stat().st_size for f in (RACINE / "demo_data").rglob("*") if f.is_file()) / 1e6
print(f"✅ {total} fichiers copiés dans demo_data/ ({taille:.0f} Mo)")
