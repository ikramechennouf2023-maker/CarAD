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
app/app.py            application Streamlit « DEEP-INSPECT AI »
app/ia_app.py         chargement des modèles exportés, analyse d'une photo, nouveaux dommages
app/vues.py           pages : Inspection Hub, départ, retour, historique, analytics, opérateurs
app/base.py           base SQLite (utilisateurs, locations, contrôles, dommages)
app/style.py          thème sombre (noir carbone + orange)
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

## Application (Streamlit)
1. Dans le notebook, la partie **7** exporte `carad_avant.pt`, `carad_arriere.pt`, `carad_gauche.pt` et `carad_droite.pt`
   dans Drive (`carad-resultats/modeles/`). Copie-les dans **`models/`**.
2. *(optionnel)* Copie `resultats_auroc.csv` dans `models/` pour la page Analyse du modèle.
3. *(optionnel, mode démo)* Copie le dossier `blender` de Fifi dans **`data/blender/`**.
4. Lance :
```bash
pip install -r requirements.txt
streamlit run app/app.py
```
Au premier lancement, l'app demande de créer le compte **administrateur**.

| Page | Rôle |
|---|---|
| Inspection | analyser 1 à 4 vues : carte de chaleur, défauts numérotés, jauge, triage, rapport HTML |
| Départ | photos des 4 vues au départ d'une location |
| Retour | photos au retour → seulement les **nouveaux** dommages |
| Historique | historique des locations et contrôles |
| Analyse du modèle | AUROC et seuils de chaque vue |
| Opérateurs (admin) | comptes agents / admins |

## Rotation 360° (rendus de Fifi)
1. Dans Blender : onglet **Scripting** → ouvrir `scripts/render_turntable.py` → régler `ETAT = "depart"` → ▶ Run Script.
2. Ajouter les dommages sur la voiture → `ETAT = "retour"` → ▶ Run Script.
3. Copier le dossier `turntable/` (à côté du fichier .blend) dans **`data/turntable/`** du projet.
4. Vérifier `ANGLES_VUES` en haut de `app/vues.py` (angle de la caméra pour chaque vue).

Démo : onglet **Départ** (photos de démo) → onglet **Inspection** → source « Démo · retour par immatriculation » → taper la plaque.
Sans rendus 360°, le visualiseur tourne entre les 4 vues.
