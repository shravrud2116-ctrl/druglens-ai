"""The Home hero: DNA, a stylised receptor, and molecules binding and leaving.

What is real here:
  * the molecule shapes are the seven PubChem reference molecules in
    assets/data/examples.json, with 2D coordinates from RDKit
    (utils/molecule_shapes.py). Nothing is hand-drawn.

What is NOT real, and says so on screen:
  * the receptor is a stylised drawing, not a protein structure;
  * the docking is an illustration, not a simulation;
  * the scene shows no predictions and no result numbers.

Rules kept here:
  * no CDN, no external library;
  * pointer-events: none, so it never blocks a click;
  * about 30 fps, paused when the tab is hidden;
  * fewer elements on a phone;
  * one calm frame when the visitor asks for reduced motion;
  * the component content does not depend on the theme, so a theme switch and a
    Streamlit rerun keep the same iframe and the animation does not restart.
"""

from __future__ import annotations

import json

from utils import branding


def _payload(stats: dict) -> str:
    return json.dumps({
        "molecules": int(stats["molecules"]),
        "endpoints": int(stats["endpoints"]),
        "auc": str(stats["auc"]),
        "best": str(stats["best"]),
        "shapes": stats.get("shapes", []),
        "team": branding.team_line(),
        "teamName": branding.TEAM_NAME,
    })


def hero(st, stats: dict, theme: str, height: int = 428) -> None:
    """Draw the Home hero and start its local animation."""
    import streamlit.components.v1 as components

    payload = _payload(stats)
    markup = r"""
<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link href="/app/static/fonts/fonts.css" rel="stylesheet">
<style>
  html,body{margin:0;padding:0;height:100%;font-family:'Inter',system-ui,sans-serif;color:#F4F8FA;background:#0B1F2A;overflow:hidden}
  .hero{position:relative;height:100%;box-sizing:border-box;padding:30px 36px 40px;display:flex;flex-direction:column;justify-content:center;
        background:linear-gradient(135deg,#071722 0%,#0B2C38 52%,#0A4E56 100%);
        border-radius:16px;overflow:hidden;isolation:isolate}
  canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:0}
  .veil{position:absolute;inset:0;pointer-events:none;z-index:1;
        background:linear-gradient(90deg,rgba(7,23,34,.92) 0%,rgba(7,23,34,.74) 44%,rgba(7,23,34,.06) 72%)}
  .content{position:relative;z-index:2;max-width:600px}
  .eyebrow{display:inline-flex;align-items:center;gap:8px;font-family:'Sora',sans-serif;font-size:10.5px;letter-spacing:.16em;
           text-transform:uppercase;color:#7FE3D9;font-weight:600;padding:6px 12px;border:1px solid rgba(46,196,182,.42);
           border-radius:999px;background:rgba(46,196,182,.10)}
  h1{font-family:'Sora',sans-serif;font-size:clamp(24px,3.2vw,38px);line-height:1.13;margin:13px 0 9px;letter-spacing:-.02em;
     font-weight:700;max-width:19ch;text-shadow:0 2px 18px rgba(0,0,0,.35)}
  h1 em{font-style:normal;color:#5FE3D4}
  p.tag{font-size:clamp(12.5px,1.35vw,14.5px);line-height:1.58;color:rgba(244,248,250,.86);margin:0 0 14px;max-width:48ch}
  .chips{display:flex;gap:8px;flex-wrap:wrap}
  .chip{font-size:11.5px;padding:6px 11px;border-radius:999px;background:rgba(255,255,255,.10);
        border:1px solid rgba(255,255,255,.20);color:rgba(244,248,250,.94);white-space:nowrap}
  .chip b{color:#fff;font-weight:600}
  .team{margin:13px 0 0;font-size:11.5px;color:rgba(244,248,250,.82)}
  .team b{color:#BFF4EE;font-weight:600}
  .caption{position:absolute;right:22px;bottom:14px;z-index:3;max-width:250px;text-align:right;
           font-size:9.5px;line-height:1.4;color:rgba(220,240,245,.62)}
  @media (max-width:640px){
    .hero{padding:20px 16px 50px;justify-content:flex-end}
    h1{max-width:100%;font-size:24px;margin:9px 0 7px}
    p.tag{font-size:12.5px;line-height:1.5;margin-bottom:10px;max-width:100%}
    .chips{gap:6px}
    .chip{font-size:10.5px;padding:5px 9px}
    .team{font-size:10.5px;margin-top:9px}
    .caption{left:14px;right:14px;bottom:9px;max-width:none;text-align:left;font-size:9px;
             color:rgba(220,240,245,.70)}
    .veil{background:linear-gradient(180deg,rgba(7,23,34,.45) 0%,rgba(7,23,34,.82) 58%,rgba(7,23,34,.92) 100%)}
  }
  @media (prefers-reduced-motion: reduce){ .caption{color:rgba(220,240,245,.75)} }
</style></head><body>
<div class="hero">
  <canvas id="net" aria-hidden="true"></canvas><div class="veil"></div>
  <div class="content">
    <span class="eyebrow">Science Beyond Boundaries · AI in drug discovery</span>
    <h1>See a molecule the way a <em>scientist</em> does.</h1>
    <p class="tag">Real chemistry, real Tox21 data, twelve trained models. Draw a structure, read its
    drug-likeness, and screen it against lab assays in seconds.</p>
    <div class="chips" id="chips"></div>
    <p class="team" id="team"></p>
  </div>
  <p class="caption" id="caption">Illustration: how a molecule can bind to and release from a receptor.
  A simplified picture, not a simulation, and it does not show real results.</p>
</div>
<script>
"use strict";
const DATA = __PAYLOAD__;
const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const narrow = window.matchMedia('(max-width: 640px)').matches;
const ATOM = {C:'#C6D3D9', H:'#E8F0F4', O:'#F07A6E', N:'#6FA8F5', S:'#E9C46A', F:'#8FE3B0',
              Cl:'#8FCFA8', Br:'#C99A6E', P:'#E9A85C', I:'#B79BF0'};
const BASE_PAIR = ['#5FE3D4', '#E9B48A'];   // calm teal and warm sand

document.getElementById('chips').innerHTML =
  '<span class="chip"><b>' + DATA.molecules.toLocaleString() + '</b> molecules learned from</span>' +
  '<span class="chip"><b>' + DATA.endpoints + '</b> Tox21 assays</span>' +
  '<span class="chip">mean test ROC-AUC <b>' + DATA.auc + '</b></span>' +
  '<span class="chip">best endpoint <b>' + DATA.best + '</b></span>';
document.getElementById('team').innerHTML = '<b>' + DATA.teamName + '</b> · ' +
  DATA.team.replace('Built by ' + DATA.teamName + ': ', '');

const canvas = document.getElementById('net');
const ctx = canvas.getContext('2d');
let W = 0, H = 0, DPR = 1, phase = 0, glow = null;
let sprites = [], rings = [], dust = [];
let running = false, last = 0, t0 = 0;
window.__dlHeroFrames = 0;
window.__dlHeroSprites = 0;
window.__dlHeroState = 'approach';

// ---------------------------------------------------------------- geometry
function normShapes(){
  return (DATA.shapes || []).map(function(mol){
    let minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9;
    mol.atoms.forEach(function(a){ minX = Math.min(minX,a.x); maxX = Math.max(maxX,a.x);
                                   minY = Math.min(minY,a.y); maxY = Math.max(maxY,a.y); });
    const spanX = Math.max(1, maxX - minX), spanY = Math.max(1, maxY - minY);
    const scale = 62 / Math.max(spanX, spanY);
    return {name: mol.name,
      atoms: mol.atoms.map(function(a){ return {e:a.e, x:(a.x-(minX+maxX)/2)*scale, y:(a.y-(minY+maxY)/2)*scale}; }),
      bonds: mol.bonds};
  });
}

function makeSprite(mol){
  const size = 124;
  const c = document.createElement('canvas');
  const d = Math.min(window.devicePixelRatio || 1, 2);
  c.width = size * d; c.height = size * d;
  const g = c.getContext('2d');
  g.scale(d, d); g.translate(size/2, size/2); g.lineCap = 'round';
  mol.bonds.forEach(function(b){
    const a1 = mol.atoms[b.a], a2 = mol.atoms[b.b];
    if (!a1 || !a2) return;
    const dx = a2.x-a1.x, dy = a2.y-a1.y, len = Math.hypot(dx,dy) || 1;
    const nx = -dy/len*1.6, ny = dx/len*1.6;
    g.strokeStyle = 'rgba(205,225,232,.55)'; g.lineWidth = b.o === 2 ? 2.8 : 2.2;
    if (b.o === 2){ g.beginPath(); g.moveTo(a1.x+nx,a1.y+ny); g.lineTo(a2.x+nx,a2.y+ny); g.stroke(); }
    g.beginPath(); g.moveTo(a1.x-nx,a1.y-ny); g.lineTo(a2.x-nx,a2.y-ny); g.stroke();
  });
  mol.atoms.forEach(function(a){
    const r = a.e === 'H' ? 1.4 : (a.e === 'C' ? 2.8 : 3.3);
    g.beginPath(); g.arc(a.x, a.y, r, 0, Math.PI*2);
    g.fillStyle = ATOM[a.e] || '#C6D3D9'; g.fill();
  });
  return {img: c, atoms: mol.atoms, scale: 1};
}

function seed(){
  sprites = normShapes().map(makeSprite);
  window.__dlHeroSprites = sprites.length;
  rings = [];
  const ringCount = narrow ? 2 : 4;
  for (let i=0;i<ringCount;i++){
    rings.push({x: W*(.42 + Math.random()*.55), y: H*(.1 + Math.random()*.82),
                r: (narrow?18:26) + Math.random()*(narrow?24:46), rot: Math.random()*Math.PI,
                spin: (Math.random()-.5)*.10, alpha: .10 + Math.random()*.08});
  }
  dust = [];
  const dustCount = narrow ? 10 : 20;
  for (let i=0;i<dustCount;i++){
    dust.push({x: Math.random()*W, y: Math.random()*H, r: .6 + Math.random()*1.3,
               vx: (Math.random()-.5)*.05, vy: (Math.random()-.5)*.05, tw: Math.random()*Math.PI*2});
  }
}

function resize(){
  const rect = canvas.getBoundingClientRect();
  W = Math.max(1, rect.width); H = Math.max(1, rect.height);
  DPR = Math.min(window.devicePixelRatio || 1, 1.5);
  canvas.width = Math.round(W*DPR); canvas.height = Math.round(H*DPR);
  ctx.setTransform(DPR,0,0,DPR,0,0);
  buildGlow();
  if (!sprites.length) seed(); else {
    rings.forEach(function(g){ g.x = Math.min(g.x, W*.96); g.y = Math.min(g.y, H*.9); });
  }
  if (reduce) draw(0, true);
}

function buildGlow(){
  glow = document.createElement('canvas');
  glow.width = Math.round(W*DPR); glow.height = Math.round(H*DPR);
  const g = glow.getContext('2d'); g.setTransform(DPR,0,0,DPR,0,0);
  const blobs = [{x:.74,y:.34,c:'46,196,182',r:.36},{x:.92,y:.70,c:'14,124,134',r:.26},{x:.56,y:.10,c:'95,227,212',r:.20}];
  blobs.forEach(function(b){
    const r = Math.max(W,H) * b.r;
    const grad = g.createRadialGradient(W*b.x, H*b.y, 0, W*b.x, H*b.y, r);
    grad.addColorStop(0, 'rgba(' + b.c + ',.15)');
    grad.addColorStop(.55, 'rgba(' + b.c + ',.05)');
    grad.addColorStop(1, 'rgba(' + b.c + ',0)');
    g.fillStyle = grad; g.beginPath(); g.arc(W*b.x, H*b.y, r, 0, Math.PI*2); g.fill();
  });
}

// ---------------------------------------------------------------- DNA
function drawHelix(){
  const amp = narrow ? 10 : 33, pitch = narrow ? 42 : 66;
  const x0 = narrow ? W*.34 : W*.46, span = W - x0 + 24;
  const midY = narrow ? H*.15 : H*.34;
  const step = 12;
  const phaseNow = phase * 1.0;

  function strandPoint(x, offset){
    return {
      x: x0 + x,
      y: midY + Math.sin((x/pitch)*Math.PI*2 + phaseNow + offset) * amp,
      depth: Math.cos((x/pitch)*Math.PI*2 + phaseNow + offset)
    };
  }

  // Two continuous strands: one calm and bright, one dimmer behind it.
  for (let strand=0; strand<2; strand++){
    const offset = strand*Math.PI;
    ctx.beginPath();
    for (let x=0; x<=span; x+=step){
      const p = strandPoint(x, offset);
      if (x===0) ctx.moveTo(p.x,p.y); else ctx.lineTo(p.x,p.y);
    }
    ctx.strokeStyle = strand ? 'rgba(190,230,238,.30)' : 'rgba(190,230,238,.52)';
    ctx.lineWidth = strand ? 1.3 : 1.9;
    ctx.stroke();
  }

  // Base pairs: two calm colours, brighter in front.
  let index = 0;
  for (let x=0; x<=span; x+=pitch/2){
    const a = strandPoint(x, 0), b = strandPoint(x, Math.PI);
    const front = (a.depth + b.depth) / 2 > 0;
    if (Math.abs(a.y-b.y) < 4) { index++; continue; }
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
    ctx.strokeStyle = BASE_PAIR[index % 2];
    ctx.globalAlpha = front ? .62 : .22;
    ctx.lineWidth = front ? 2.2 : 1.3;
    ctx.stroke();
    ctx.globalAlpha = 1;
    index++;
  }

  // Small backbone nodes make the rotation easier to see.
  for (let strand=0; strand<2; strand++){
    for (let x=0; x<=span; x+=pitch/2){
      const p = strandPoint(x, strand*Math.PI);
      const front = p.depth > 0;
      ctx.beginPath(); ctx.arc(p.x, p.y, front ? 2.1 : 1.5, 0, Math.PI*2);
      ctx.fillStyle = front ? 'rgba(200,240,245,.75)' : 'rgba(200,240,245,.22)';
      ctx.fill();
    }
  }
}

// ---------------------------------------------------------------- receptor
function receptorCentre(){
  return narrow ? {x: W*.76, y: H*.14, s: .62} : {x: W*.84, y: H*.50, s: 1.15};
}

function drawReceptor(boundGlow){
  const c = receptorCentre();
  ctx.save();
  ctx.translate(c.x, c.y);
  ctx.scale(c.s, c.s);

  if (boundGlow > 0){
    const g = ctx.createRadialGradient(-2, 4, 4, -2, 4, 78);
    g.addColorStop(0, 'rgba(95,227,212,' + (0.24*boundGlow).toFixed(3) + ')');
    g.addColorStop(1, 'rgba(95,227,212,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(-2, 4, 78, 0, Math.PI*2); ctx.fill();
  }

  const lobes = [[-46,2,40,31],[-22,-24,38,28],[14,-27,38,28],[45,0,38,30],
                 [16,25,38,26],[-20,26,36,24],[-56,26,26,20],[56,25,26,20]];
  ctx.fillStyle = 'rgba(138,198,210,.22)';
  ctx.strokeStyle = 'rgba(127,227,217,.48)';
  ctx.lineWidth = 1.2;
  lobes.forEach(function(l){
    ctx.beginPath(); ctx.ellipse(l[0], l[1], l[2], l[3], 0, 0, Math.PI*2);
    ctx.fill(); ctx.stroke();
  });
  // The pocket: a darker notch on the left side, facing the incoming molecule.
  ctx.beginPath(); ctx.ellipse(-46, 0, 27, 30, 0, 0, Math.PI*2);
  ctx.fillStyle = 'rgba(7,23,34,.55)'; ctx.fill();
  ctx.strokeStyle = 'rgba(127,227,217,' + (0.28 + 0.42*boundGlow).toFixed(3) + ')';
  ctx.lineWidth = 2; ctx.stroke();
  ctx.restore();
}

function pocketPoint(){
  const c = receptorCentre();
  return {x: c.x - 46*c.s, y: c.y, s: c.s};
}

// ---------------------------------------------------------------- molecule
function transformAtoms(mol, x, y, rot, scale){
  const cos = Math.cos(rot), sin = Math.sin(rot);
  return mol.atoms.map(function(a){
    return {e: a.e, x: x + (a.x*cos - a.y*sin)*scale, y: y + (a.x*sin + a.y*cos)*scale};
  });
}

function drawMolecule(mol, x, y, rot, scale, alpha){
  const size = 124 * scale;
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rot);
  ctx.globalAlpha = alpha;
  ctx.drawImage(mol.img, -size/2, -size/2, size, size);
  ctx.restore();
  ctx.globalAlpha = 1;
}

function easeInOut(p){ return p < .5 ? 2*p*p : 1 - Math.pow(-2*p + 2, 2)/2; }

const CYCLE = 9500;   // approach 3s, dock 1s, bound 3s, release 2s, pause 0.5s
function sceneState(now){
  const elapsed = (now - t0) % CYCLE;
  const cycle = Math.floor((now - t0) / CYCLE);
  const mol = sprites.length ? sprites[cycle % sprites.length] : null;
  if (!mol) return null;
  const pocket = pocketPoint();

  // The path starts away from the pocket and curves in.
  const start = narrow ? {x: W*1.06, y: H*.02} : {x: W*1.02, y: H*.06};
  const ctrl = {x: pocket.x + (narrow ? 70 : 120), y: pocket.y - (narrow ? 60 : 96)};
  let x = start.x, y = start.y, rot = -0.6, scale = 0.55, alpha = 1, state = 'approach';
  let glow = 0, bonds = 0;

  if (elapsed < 3000){
    const p = easeInOut(elapsed / 3000);
    x = (1-p)*(1-p)*start.x + 2*(1-p)*p*ctrl.x + p*p*pocket.x;
    y = (1-p)*(1-p)*start.y + 2*(1-p)*p*ctrl.y + p*p*pocket.y;
    rot = (-0.6) * (1-p);
    scale = 0.55 + 0.35*p;
    bonds = Math.max(0, (elapsed - 2400) / 600) * 0.7;
    glow = Math.max(0, (elapsed - 2400) / 600) * 0.7;
  } else if (elapsed < 4000){
    const p = (elapsed - 3000) / 1000;
    x = pocket.x; y = pocket.y;
    rot = -0.25 * (1-p);
    scale = 1.0;
    bonds = 1; glow = 1;
    state = 'dock';
  } else if (elapsed < 7000){
    const p = (elapsed - 4000) / 3000;
    x = pocket.x + Math.sin(p*Math.PI*2)*1.2;
    y = pocket.y + Math.cos(p*Math.PI*2)*1.2;
    rot = 0; scale = 1.0;
    bonds = 1; glow = 1 - 0.15*Math.sin(p*Math.PI);
    state = 'bound';
  } else if (elapsed < 9000){
    const p = easeInOut((elapsed - 7000) / 2000);
    const exit = narrow ? {x: W*1.08, y: H*.02} : {x: W*1.05, y: H*.02};
    const c2 = {x: pocket.x + 80, y: pocket.y - 70};
    x = (1-p)*(1-p)*pocket.x + 2*(1-p)*p*c2.x + p*p*exit.x;
    y = (1-p)*(1-p)*pocket.y + 2*(1-p)*p*c2.y + p*p*exit.y;
    rot = 0.5*p; scale = 1.0 - 0.33*p;
    bonds = Math.max(0, 1 - p*1.8); glow = Math.max(0, 1 - p*2);
    state = 'release';
  } else {
    x = start.x; y = start.y; alpha = 0;
    state = 'pause';
  }
  window.__dlHeroState = state;
  return {mol: mol, x: x, y: y, rot: rot, scale: scale, alpha: alpha,
          bonds: Math.max(0, Math.min(1, bonds)), glow: Math.max(0, Math.min(1, glow)),
          pocket: pocket, state: state};
}

function drawBonds(scene){
  if (scene.bonds <= 0.02) return;
  const atoms = transformAtoms(scene.mol, scene.x, scene.y, scene.rot, scene.scale)
    .filter(function(a){ return a.e === 'O' || a.e === 'N'; });
  const pocket = scene.pocket;
  const targets = [
    {x: pocket.x - 10, y: pocket.y - 16},
    {x: pocket.x - 8, y: pocket.y + 18},
    {x: pocket.x - 4, y: pocket.y + 2},
  ];
  for (let i=0; i<Math.min(atoms.length, 3); i++){
    const a = atoms[i], t = targets[i];
    ctx.save();
    ctx.setLineDash([3, 4]);
    ctx.lineDashOffset = -phase*6;
    ctx.strokeStyle = 'rgba(150,245,232,' + (0.85*scene.bonds*(0.75+0.25*Math.sin(phase*2))) + ')';
    ctx.lineWidth = 1.7;
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(t.x, t.y); ctx.stroke();
    ctx.restore();
  }
}

// ---------------------------------------------------------------- frame
function draw(now, still){
  ctx.clearRect(0,0,W,H);
  if (glow){
    ctx.globalAlpha = still ? 1 : 0.92 + 0.08*Math.sin(phase*.5);
    ctx.drawImage(glow, 0, 0, W, H);
    ctx.globalAlpha = 1;
  }
  drawHelix();

  rings.forEach(function(g){
    if (!still) g.rot += g.spin * .016;
    ctx.beginPath();
    for (let k=0;k<6;k++){
      const a = g.rot + k*Math.PI/3;
      const px = g.x + Math.cos(a)*g.r, py = g.y + Math.sin(a)*g.r;
      if (k===0) ctx.moveTo(px,py); else ctx.lineTo(px,py);
    }
    ctx.closePath();
    ctx.strokeStyle = 'rgba(127,227,217,' + g.alpha.toFixed(3) + ')';
    ctx.lineWidth = 1; ctx.stroke();
  });

  dust.forEach(function(p){
    if (!still){ p.x += p.vx; p.y += p.vy; p.tw += .02; }
    if (p.x < 0) p.x = W; if (p.x > W) p.x = 0;
    if (p.y < 0) p.y = H; if (p.y > H) p.y = 0;
    ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI*2);
    ctx.fillStyle = 'rgba(220,240,245,' + (0.18 + 0.14*Math.sin(p.tw)).toFixed(3) + ')';
    ctx.fill();
  });

  const scene = still ? stillScene() : sceneState(now);
  if (scene){
    drawReceptor(scene.glow);
    drawBonds(scene);
    drawMolecule(scene.mol, scene.x, scene.y, scene.rot, scene.scale, scene.alpha);
  }
  window.__dlHeroFrames++;
}

function stillScene(){
  const mol = sprites.length ? sprites[0] : null;
  if (!mol) return null;
  const pocket = pocketPoint();
  return {mol: mol, x: pocket.x, y: pocket.y, rot: 0, scale: 0.9, alpha: 1,
          bonds: 1, glow: 1, pocket: pocket, state: 'bound'};
}

function loop(now){
  if (!running) return;
  requestAnimationFrame(loop);
  if (document.hidden) return;
  if (now - last < 33) return;   // about 30 fps
  last = now;
  phase += .010;
  draw(now, false);
}

function start(){
  if (running || reduce) return;
  running = true;
  if (!t0) t0 = performance.now() - 1200;
  last = 0;
  requestAnimationFrame(loop);
}
function stop(){ running = false; }

resize();
window.addEventListener('resize', resize);
document.addEventListener('visibilitychange', function(){
  if (document.hidden) stop();
  else if (!reduce) { running = false; start(); }
});
if (reduce) draw(0, true); else start();
</script></body></html>
""".replace("__PAYLOAD__", payload)
    components.html(markup, height=height, scrolling=False)
