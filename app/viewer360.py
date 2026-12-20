"""
Visualiseur 360° façon HUD : on fait tourner la voiture comme une caméra autour d'elle.
- glisser la souris (ou le doigt) à gauche / à droite
- flèches ◀ ▶ ou touches du clavier, curseur 0° → 360°, rotation automatique
- radar cyan : où est la caméra autour de la voiture
- réticules de visée sur les nouveaux dommages (vues analysées par l'IA)
Tout se passe dans le navigateur (pas de rechargement de la page) : la rotation est fluide.
"""
import base64
import json

import cv2
import streamlit.components.v1 as components


def _jpeg(img_rgb, qualite=85):
    _, buf = cv2.imencode(".jpg", cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, qualite])
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()


def afficher(images, hauteur=520, titre="Faire tourner la voiture", depart=None):
    """images : liste de dicts {angle, image (RGB), nom, info, alerte (bool), cibles [{x, y, texte, sous}]} triée par angle.
    depart : nom de la vue à montrer en premier (sinon la 1re image)."""
    vues = [{"a": float(i["angle"]), "src": _jpeg(i["image"]), "nom": i.get("nom", ""), "info": i.get("info", ""),
             "alerte": bool(i.get("alerte", False)), "cibles": i.get("cibles", [])} for i in images]
    k0 = next((k for k, v in enumerate(vues) if depart and v["nom"] == depart), 0)
    html = """
<div id="v360">
  <div class="tete"><span class="titre">%TITRE% <span class="sep">//</span> VUE : <b id="lbl"></b></span><span id="etat"></span></div>
  <div id="scene">
    <i class="coin hg"></i><i class="coin hd"></i><i class="coin bg"></i><i class="coin bd"></i>
    <i class="croix" style="left:25%;top:22%"></i><i class="croix" style="left:75%;top:22%"></i>
    <i class="croix" style="left:25%;top:70%"></i><i class="croix" style="left:75%;top:70%"></i>
    <div id="cadre"><img id="img" draggable="false"><div id="cibles"></div></div>
    <button class="fl g" id="prev">&#9664;</button><button class="fl d" id="next">&#9654;</button>
    <svg id="radar" viewBox="-60 -60 120 120" width="112" height="112">
      <circle r="54" fill="rgba(7,10,15,.78)" stroke="#22D3EE" stroke-opacity=".55" stroke-width="1.5"/>
      <circle r="38" fill="none" stroke="#22D3EE" stroke-opacity=".25" stroke-dasharray="2 4"/>
      <circle r="20" fill="none" stroke="#22D3EE" stroke-opacity=".18"/>
      <line x1="-54" y1="0" x2="54" y2="0" stroke="#22D3EE" stroke-opacity=".15"/>
      <line x1="0" y1="-54" x2="0" y2="54" stroke="#22D3EE" stroke-opacity=".15"/>
      <rect x="-7" y="-14" width="14" height="28" rx="4" fill="#1E293B" stroke="#22D3EE" stroke-opacity=".6"/>
      <g id="cam"><path d="M 0 0 L -14 -40 A 42 42 0 0 1 14 -40 Z" fill="#22D3EE" opacity=".18"/>
        <circle cy="-42" r="5" fill="#22D3EE"/></g>
      <text id="rlbl" y="5" text-anchor="middle" font-size="11" font-weight="800" fill="#FFFFFF"
            font-family="'JetBrains Mono', monospace" paint-order="stroke" stroke="#070A0F" stroke-width="3">AVANT</text>
    </svg>
    <div id="info"></div>
    <div id="barre">
      <button id="auto">&#10227; Rotation auto</button>
      <span class="mono">0°</span><input type="range" id="curseur" min="0" max="0" value="0"><span class="mono">360°</span>
      <span id="deg" class="mono"></span>
    </div>
  </div>
  <div id="pistes"></div>
</div>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');
  body { margin: 0; background: transparent; font-family: Inter, -apple-system, sans-serif; }
  .mono, #deg { font-family: 'JetBrains Mono', ui-monospace, monospace; }
  #v360 { background: #0D1117; border: 1px solid #1E293B; border-radius: 12px; padding: 12px 14px; color: #E6EDF3; }
  .tete { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; gap: 8px; }
  .titre { font-size: .72rem; font-weight: 700; letter-spacing: .08em; color: #94A3B8; text-transform: uppercase; }
  .titre .sep { color: #FF5F00; } #lbl { color: #22D3EE; }
  #etat { font-size: .7rem; font-weight: 800; letter-spacing: .05em; padding: 3px 8px; border-radius: 6px; white-space: nowrap; }
  #scene { position: relative; border-radius: 10px; overflow: hidden; height: %H%px; cursor: grab; user-select: none; touch-action: pan-y;
           background: radial-gradient(ellipse at 50% 42%, #1C2433 0%, #111827 45%, #080B11 100%);
           border: 1px solid #1E293B; }
  #scene::after { content: ""; position: absolute; inset: 0; pointer-events: none;
           background-image: linear-gradient(rgba(34,211,238,.035) 1px, transparent 1px), linear-gradient(90deg, rgba(34,211,238,.035) 1px, transparent 1px);
           background-size: 32px 32px; }
  #scene:active { cursor: grabbing; }
  #cadre { position: absolute; inset: 0; margin: auto; aspect-ratio: 1 / 1; height: 100%; max-width: 100%; }
  #img { width: 100%; height: 100%; object-fit: contain; display: block; pointer-events: none; mix-blend-mode: screen; }
  .coin { position: absolute; width: 22px; height: 22px; border-color: #22D3EE; border-style: solid; opacity: .7; z-index: 2; }
  .hg { top: 10px; left: 10px; border-width: 2px 0 0 2px; } .hd { top: 10px; right: 10px; border-width: 2px 2px 0 0; }
  .bg { bottom: 10px; left: 10px; border-width: 0 0 2px 2px; } .bd { bottom: 10px; right: 10px; border-width: 0 2px 2px 0; }
  .croix { position: absolute; width: 10px; height: 10px; z-index: 1; opacity: .35;
           background: linear-gradient(#22D3EE,#22D3EE) center/1px 100% no-repeat, linear-gradient(#22D3EE,#22D3EE) center/100% 1px no-repeat; }
  .cible { position: absolute; transform: translate(-50%, -50%); z-index: 3; pointer-events: none; }
  .cible .rond { width: 46px; height: 46px; border: 2px solid #EF4444; border-radius: 50%; box-shadow: 0 0 14px rgba(239,68,68,.55);
                 background: radial-gradient(circle, rgba(239,68,68,.25) 0 4px, transparent 5px); position: relative; }
  .cible .rond::before, .cible .rond::after { content: ""; position: absolute; background: #EF4444; }
  .cible .rond::before { left: 50%; top: -9px; bottom: -9px; width: 1.5px; transform: translateX(-50%); }
  .cible .rond::after { top: 50%; left: -9px; right: -9px; height: 1.5px; transform: translateY(-50%); }
  .cible .etiq { position: absolute; left: 40px; bottom: 34px; white-space: nowrap; background: rgba(7,10,15,.88);
                 border: 1px solid rgba(239,68,68,.7); border-left: 3px solid #EF4444; border-radius: 4px; padding: 4px 8px;
                 font-family: 'JetBrains Mono', monospace; font-size: 11px; font-weight: 700; color: #FCA5A5; }
  .cible .etiq small { display: block; font-weight: 500; color: #94A3B8; font-size: 10px; }
  .cible.gauche .etiq { left: auto; right: 40px; }
  .fl { z-index: 4; position: absolute; top: 50%; transform: translateY(-50%); background: rgba(13,17,23,.8); color: #E6EDF3;
        border: 1px solid #1E293B; border-radius: 50%; width: 38px; height: 38px; font-size: 14px; cursor: pointer; }
  .fl:hover { border-color: #FF5F00; color: #FF5F00; }
  .g { left: 14px; } .d { right: 14px; }
  #radar { position: absolute; right: 14px; top: 14px; z-index: 4; }
  #info { position: absolute; left: 14px; top: 14px; z-index: 4; font-size: .74rem; background: rgba(7,10,15,.82);
          border: 1px solid #1E293B; border-radius: 8px; padding: 6px 10px; max-width: 46%; line-height: 1.5; }
  #barre { position: absolute; left: 50%; bottom: 12px; transform: translateX(-50%); z-index: 4; display: flex; gap: 10px; align-items: center;
           background: rgba(7,10,15,.86); border: 1px solid #1E293B; border-radius: 10px; padding: 6px 10px; width: min(620px, 86%);
           font-size: .72rem; color: #94A3B8; box-sizing: border-box; }
  #auto { background: transparent; color: #E6EDF3; border: 1px solid #334155; border-radius: 7px;
          padding: 5px 10px; font-weight: 700; font-size: .74rem; cursor: pointer; white-space: nowrap; font-family: Inter, sans-serif; }
  #auto.on { border-color: #FF5F00; color: #FF5F00; }
  #curseur { flex: 1; accent-color: #FF5F00; min-width: 60px; }
  #deg { color: #FF5F00; font-weight: 700; min-width: 40px; text-align: right; }
  #pistes { display: flex; gap: 6px; margin-top: 10px; flex-wrap: wrap; }
  .piste { font-size: .72rem; padding: 4px 10px; border-radius: 7px; background: #121722; border: 1px solid #1E293B;
           color: #CBD5E1; cursor: pointer; font-weight: 600; }
  .piste .ok { color: #22C55E; } .piste .ko { color: #EF4444; }
  .piste.on { border-color: #FF5F00; color: #FFFFFF; background: rgba(255,95,0,.12); }
  @media (max-width: 640px) { #radar { width: 78px; height: 78px; } #info { display: none; } #barre span.mono:not(#deg) { display: none; } }
</style>
<script>
const V = %VUES%;
let i = 0, auto = null;
const $ = id => document.getElementById(id);
const img = $('img'), lbl = $('lbl'), info = $('info'), cam = $('cam'), cur = $('curseur'), deg = $('deg'),
      pistes = $('pistes'), cibles = $('cibles'), etat = $('etat'), rlbl = $('rlbl');
cur.max = V.length - 1;
V.forEach(v => { const im = new Image(); im.src = v.src; });          // précharge toutes les images
V.forEach((v, k) => { if (!v.nom) return; const b = document.createElement('span');
  b.className = 'piste'; b.innerHTML = v.nom + (v.alerte ? ' <span class="ko">⚠</span>' : ' <span class="ok">✓</span>');
  b.dataset.k = k; b.onclick = () => { stop(); montrer(k); }; pistes.appendChild(b); });
function nomAngle(a) { a = ((a % 360) + 360) % 360;
  return a < 45 || a >= 315 ? 'AVANT' : a < 135 ? 'CÔTÉ D.' : a < 225 ? 'ARRIÈRE' : 'CÔTÉ G.'; }
function montrer(k) {
  i = (k + V.length) % V.length; const v = V[i];
  img.src = v.src; cur.value = i; deg.textContent = Math.round(v.a) + '°';
  cam.setAttribute('transform', 'rotate(' + v.a + ')'); rlbl.textContent = nomAngle(v.a);
  lbl.textContent = (v.nom || nomAngle(v.a)).toUpperCase();
  if (v.nom) { etat.textContent = v.alerte ? 'NOUVEAU DOMMAGE' : 'OK ✓';
    etat.style.cssText = v.alerte ? 'color:#FCA5A5;background:rgba(239,68,68,.15);border:1px solid rgba(239,68,68,.5)'
                                  : 'color:#4ADE80;background:rgba(34,197,94,.12);border:1px solid rgba(34,197,94,.4)'; }
  else { etat.textContent = 'VUE INTERMÉDIAIRE'; etat.style.cssText = 'color:#94A3B8;border:1px solid #1E293B'; }
  info.style.display = v.info ? 'block' : 'none'; info.innerHTML = v.info;
  cibles.innerHTML = (v.cibles || []).map(c => `<div class="cible ${c.x > .55 ? 'gauche' : ''}" style="left:${c.x * 100}%;top:${c.y * 100}%">
      <div class="rond"></div><div class="etiq">${c.texte}<small>${c.sous || ''}</small></div></div>`).join('');
  document.querySelectorAll('.piste').forEach(p => p.classList.toggle('on', +p.dataset.k === i));
}
function stop() { if (auto) { clearInterval(auto); auto = null; $('auto').classList.remove('on'); $('auto').innerHTML = '&#10227; Rotation auto'; } }
$('prev').onclick = () => { stop(); montrer(i - 1); };
$('next').onclick = () => { stop(); montrer(i + 1); };
cur.oninput = () => { stop(); montrer(+cur.value); };
$('auto').onclick = (e) => {
  if (auto) return stop();
  e.currentTarget.innerHTML = '&#10074;&#10074; Pause'; e.currentTarget.classList.add('on');
  auto = setInterval(() => montrer(i + 1), V.length > 8 ? 120 : 1400);
};
// glisser pour tourner (1 image tous les ~ 12 px avec beaucoup d'angles, ~ 70 px avec 4 vues)
const scene = $('scene'); let x0 = null, k0 = 0;
const pas = V.length > 8 ? 12 : 70;
scene.addEventListener('pointerdown', e => { if (e.target.closest('button, input')) return; stop(); x0 = e.clientX; k0 = i; scene.setPointerCapture(e.pointerId); });
scene.addEventListener('pointermove', e => { if (x0 === null) return; montrer(k0 - Math.round((e.clientX - x0) / pas)); });
scene.addEventListener('pointerup', () => { x0 = null; });
document.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') { stop(); montrer(i - 1); } if (e.key === 'ArrowRight') { stop(); montrer(i + 1); } });
montrer(%K0%);
</script>
"""
    html = (html.replace("%VUES%", json.dumps(vues)).replace("%H%", str(hauteur))
            .replace("%TITRE%", titre).replace("%K0%", str(k0)))
    components.html(html, height=hauteur + 100, scrolling=False)
