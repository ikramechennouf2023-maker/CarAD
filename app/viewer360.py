"""
Visualiseur 360° : on fait tourner la voiture comme une caméra autour d'elle.
- glisser la souris (ou le doigt) à gauche / à droite
- flèches ◀ ▶ ou touches du clavier
- bouton ▶ pour la rotation automatique
- boussole : où est la caméra autour de la voiture
Tout se passe dans le navigateur (pas de rechargement de la page) : la rotation est fluide.
"""
import base64
import json

import cv2
import streamlit.components.v1 as components


def _jpeg(img_rgb, qualite=85):
    _, buf = cv2.imencode(".jpg", cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, qualite])
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()


def afficher(images, hauteur=560, titre="Faire tourner la voiture"):
    """images : liste de dicts {angle, image (RGB), nom, info, alerte (bool)} triée par angle."""
    vues = [{"a": float(i["angle"]), "src": _jpeg(i["image"]), "nom": i.get("nom", ""),
             "info": i.get("info", ""), "alerte": bool(i.get("alerte", False))} for i in images]
    html = """
<div id="v360">
  <div class="tete"><span class="titre">%TITRE%</span><span id="lbl"></span></div>
  <div id="scene">
    <img id="img" draggable="false">
    <button class="fl g" id="prev">&#9664;</button><button class="fl d" id="next">&#9654;</button>
    <div id="info"></div>
    <svg id="boussole" viewBox="-60 -60 120 120" width="118" height="118">
      <circle r="52" fill="rgba(10,12,16,.75)" stroke="#232834" stroke-width="2"/>
      <circle r="40" fill="none" stroke="#2E3545" stroke-dasharray="3 4"/>
      <rect x="-11" y="-22" width="22" height="44" rx="7" fill="#2A3242" stroke="#8B949E"/>
      <rect x="-8" y="-17" width="16" height="9" rx="2" fill="#38BDF8" opacity=".6"/>
      <text y="-27" text-anchor="middle" font-size="8" fill="#8B949E">AVANT</text>
      <g id="cam"><line x1="0" y1="0" x2="0" y2="-40" stroke="#FF5F00" stroke-width="1" stroke-dasharray="2 3"/>
        <circle cy="-40" r="7" fill="#FF5F00"/><path d="M -4 -36 L 0 -28 L 4 -36 Z" fill="#FF5F00"/></g>
    </svg>
  </div>
  <div class="bas">
    <button id="auto">&#9654; Rotation auto</button>
    <input type="range" id="curseur" min="0" max="0" value="0">
    <span id="deg"></span>
  </div>
  <div id="pistes"></div>
</div>
<style>
  body { margin: 0; background: transparent; font-family: Inter, -apple-system, sans-serif; }
  #v360 { background: #12151C; border: 1px solid #232834; border-radius: 12px; padding: 12px 14px; color: #E6EDF3; }
  .tete { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .titre { font-size: .74rem; font-weight: 700; letter-spacing: .08em; color: #9DA7B3; text-transform: uppercase; }
  #lbl { font-size: .8rem; font-weight: 700; }
  #scene { position: relative; background: #0A0C10; border-radius: 10px; overflow: hidden; height: %H%px;
           cursor: grab; user-select: none; touch-action: pan-y; }
  #scene:active { cursor: grabbing; }
  #img { width: 100%; height: 100%; object-fit: contain; display: block; pointer-events: none; }
  .fl { z-index: 3; position: absolute; top: 50%; transform: translateY(-50%); background: rgba(18,21,28,.8); color: #E6EDF3;
        border: 1px solid #2E3545; border-radius: 50%; width: 40px; height: 40px; font-size: 15px; cursor: pointer; }
  .fl:hover { border-color: #FF5F00; color: #FF5F00; }
  .g { left: 10px; } .d { right: 10px; }
  #info { position: absolute; left: 12px; bottom: 12px; font-size: .78rem; background: rgba(10,12,16,.8);
          border: 1px solid #232834; border-radius: 8px; padding: 6px 10px; max-width: 60%; }
  #boussole { position: absolute; right: 10px; bottom: 10px; }
  .bas { display: flex; gap: 12px; align-items: center; margin-top: 10px; }
  #auto { background: linear-gradient(135deg,#FF5F00,#E04F00); color: #fff; border: none; border-radius: 8px;
          padding: 7px 12px; font-weight: 700; font-size: .78rem; cursor: pointer; white-space: nowrap; }
  #curseur { flex: 1; accent-color: #FF5F00; }
  #deg { font-size: .8rem; color: #8B949E; min-width: 44px; text-align: right; }
  #pistes { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
  .piste { font-size: .68rem; padding: 3px 8px; border-radius: 6px; background: #171B24; border: 1px solid #262C3A;
           color: #9DA7B3; cursor: pointer; }
  .piste.al { border-color: rgba(239,68,68,.6); color: #F87171; }
  .piste.on { border-color: #FF5F00; color: #fff; }
</style>
<script>
const V = %VUES%;
let i = 0, auto = null;
const img = document.getElementById('img'), lbl = document.getElementById('lbl'), info = document.getElementById('info'),
      cam = document.getElementById('cam'), cur = document.getElementById('curseur'), deg = document.getElementById('deg'),
      pistes = document.getElementById('pistes');
cur.max = V.length - 1;
V.forEach(v => { const im = new Image(); im.src = v.src; });          // précharge toutes les images
V.forEach((v, k) => { if (!v.nom) return; const b = document.createElement('span');
  b.className = 'piste' + (v.alerte ? ' al' : ''); b.textContent = v.nom + (v.alerte ? ' ⚠' : ' ✓'); b.dataset.k = k;
  b.onclick = () => { stop(); montrer(k); }; pistes.appendChild(b); });
function montrer(k) {
  i = (k + V.length) % V.length; const v = V[i];
  img.src = v.src; cur.value = i; deg.textContent = Math.round(v.a) + '°';
  cam.setAttribute('transform', 'rotate(' + v.a + ')');
  lbl.textContent = v.nom || ''; lbl.style.color = v.alerte ? '#F87171' : '#4ADE80';
  info.style.display = v.info ? 'block' : 'none'; info.innerHTML = v.info;
  document.querySelectorAll('.piste').forEach(p => p.classList.toggle('on', +p.dataset.k === i));
}
function stop() { if (auto) { clearInterval(auto); auto = null; document.getElementById('auto').innerHTML = '&#9654; Rotation auto'; } }
document.getElementById('prev').onclick = () => { stop(); montrer(i - 1); };
document.getElementById('next').onclick = () => { stop(); montrer(i + 1); };
cur.oninput = () => { stop(); montrer(+cur.value); };
document.getElementById('auto').onclick = (e) => {
  if (auto) return stop();
  e.target.innerHTML = '&#10074;&#10074; Pause';
  auto = setInterval(() => montrer(i + 1), V.length > 8 ? 120 : 1400);
};
// glisser pour tourner (1 image tous les ~ 12 px avec beaucoup d'angles, ~ 70 px avec 4 vues)
const scene = document.getElementById('scene'); let x0 = null, k0 = 0;
const pas = V.length > 8 ? 12 : 70;
scene.addEventListener('pointerdown', e => { if (e.target.closest('button')) return; stop(); x0 = e.clientX; k0 = i; scene.setPointerCapture(e.pointerId); });
scene.addEventListener('pointermove', e => { if (x0 === null) return; montrer(k0 - Math.round((e.clientX - x0) / pas)); });
scene.addEventListener('pointerup', () => { x0 = null; });
document.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') { stop(); montrer(i - 1); } if (e.key === 'ArrowRight') { stop(); montrer(i + 1); } });
montrer(0);
</script>
"""
    html = html.replace("%VUES%", json.dumps(vues)).replace("%H%", str(hauteur)).replace("%TITRE%", titre)
    components.html(html, height=hauteur + 150, scrolling=False)
