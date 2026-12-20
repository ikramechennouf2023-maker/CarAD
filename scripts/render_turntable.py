"""
CarAD · rendu 360° (« turntable ») de la voiture dans Blender.

À LANCER DANS BLENDER : onglet « Scripting » → Ouvrir ce fichier → ▶ Run Script.

La caméra de la scène tourne autour de la voiture et rend NB_ANGLES images 512×512 :
    turntable/depart/angle_000.png … angle_350.png   (voiture saine)
    turntable/retour/angle_000.png … angle_350.png   (même voiture, avec les dommages)

AVANT DE LANCER :
  1. Placer la caméra de la scène comme pour la vue « avant » du dataset
     (même distance, même hauteur, même éclairage) : angle 0° = AVANT.
  2. Mettre le nom de l'objet voiture dans VOITURE (pour tourner autour de son centre).
  3. Choisir ETAT = "depart" (voiture saine) → lancer ;
     puis ajouter les dommages, ETAT = "retour" → relancer.
Les images sont écrites à côté du fichier .blend, dans le dossier turntable/.
"""
import math
import os

import bpy
from mathutils import Vector

# ---------------- RÉGLAGES ----------------
ETAT = "depart"          # "depart" (voiture saine) ou "retour" (voiture abîmée)
NB_ANGLES = 36           # 36 = une image tous les 10° · 72 = tous les 5° (plus fluide, 2 fois plus long)
VOITURE = None           # nom de l'objet voiture, ex. "Car" ; None = tourner autour du point (0, 0, 0)
RESOLUTION = 512         # même taille que le dataset
SENS = 1                 # 1 ou -1 : inverser si l'angle 90° montre le mauvais côté
# ------------------------------------------

scene = bpy.context.scene
camera = scene.camera
if camera is None:
    raise RuntimeError("Aucune caméra active dans la scène.")

scene.render.resolution_x = RESOLUTION
scene.render.resolution_y = RESOLUTION
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

if VOITURE:
    obj = bpy.data.objects[VOITURE]
    coins = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    centre = sum(coins, Vector()) / 8
    centre.z = 0
else:
    centre = Vector((0, 0, 0))

# un « pivot » vide au centre de la voiture ; la caméra lui est attachée et il tourne
pivot = bpy.data.objects.new("pivot_turntable", None)
scene.collection.objects.link(pivot)
pivot.location = centre
bpy.context.view_layer.update()

matrice_origine = camera.matrix_world.copy()
parent_origine = camera.parent
camera.parent = pivot
camera.matrix_parent_inverse = pivot.matrix_world.inverted()

dossier = os.path.join(bpy.path.abspath("//"), "turntable", ETAT)
os.makedirs(dossier, exist_ok=True)

try:
    for i in range(NB_ANGLES):
        angle = 360.0 * i / NB_ANGLES
        pivot.rotation_euler = (0.0, 0.0, math.radians(SENS * angle))
        bpy.context.view_layer.update()
        scene.render.filepath = os.path.join(dossier, f"angle_{int(round(angle)):03d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"[CarAD] {ETAT} · angle {angle:5.1f}° → {scene.render.filepath}")
finally:
    # on remet la caméra exactement comme avant
    camera.parent = parent_origine
    camera.matrix_world = matrice_origine
    bpy.data.objects.remove(pivot, do_unlink=True)

print(f"[CarAD] ✅ {NB_ANGLES} images rendues dans {dossier}")
