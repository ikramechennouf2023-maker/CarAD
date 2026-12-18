# 🚗 CarAD : Car Anomaly Detection

Détection et **localisation** de défauts (rayure, tache, peinture, fissure, bosse) sur des voitures,
avec **PatchCore**. Le modèle apprend **uniquement** sur des voitures saines.

*Projet du module Réseaux de neurones convolutifs · Pr. Karim Elmoutaoukil · EIDIA – UEMF*

## Données
Voitures rendues dans **Blender**, au format **MVTec AD**. Pour chaque vue (avant, arrière, gauche, droite) :

| Dossier | Contenu |
|---|---|
| `train/good` | 120 images saines (entraînement) |
| `test/good` | 35 images saines |
| `test/<défaut>` | 14 images par défaut × 5 défauts |
| `ground_truth/<défaut>` | masques binaires des défauts |

Images en 512×512, RGB, fond noir. **1 180 fichiers** au total.
⚠️ Les données ne sont **pas** sur GitHub : `blender.zip` est sur Google Drive.

## Structure
```
src/donnees.py        lecture des vues, découpe de la voiture, réparation des masques
src/patchcore.py      PatchCore (Wide-ResNet-50, couches 2+3, coreset, k-NN)
src/evaluation.py     Image AUROC, Pixel AUROC, figures
scripts/verifier_donnees.py   contrôle du dataset (comptes, masques, superpositions)
notebooks/01_patchcore_voitures.ipynb   tout le pipeline dans Colab
```

## Lancer
1. Mettre `blender.zip` dans **Mon Drive**.
2. Ouvrir `notebooks/01_patchcore_voitures.ipynb` dans **Google Colab** (GPU T4).
3. *Exécution → Tout exécuter*.

Vérifier le dataset en local :
```bash
python3 scripts/verifier_donnees.py chemin/vers/blender
```

## Choix importants
- **Découpe de la voiture** avant de réduire en 320×320 : les défauts font 0,04 à 1 % de l'image.
- **Fermeture morphologique** (5×5) sur les masques pour boucher les lignes noires du rendu Blender.
- **Coreset 10 %** pour garder une banque mémoire rapide.
