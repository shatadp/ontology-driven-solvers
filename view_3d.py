"""
Generate a standalone, interactive 3D viewer (single .html file) for the
bracket use case. Reuses the exact geometry from bracket_3d.py.

Run:  python view_3d.py
Then open bracket_view.html in any browser (no server needed).
"""

import base64
import tempfile
import os

import cadquery as cq

from bracket_3d import make_bracket, make_hydraulic_line, min_distance, REQ_CLEARANCE


def export_stl_b64(shape, tol=0.05):
    """Export a shape to a (binary) STL and return it base64-encoded."""
    fd, path = tempfile.mkstemp(suffix=".stl")
    os.close(fd)
    try:
        cq.exporters.export(shape, path, tolerance=tol)
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("ascii")
    finally:
        os.remove(path)


def main():
    bracket = make_bracket()
    line_nom = make_hydraulic_line(y_offset=15.0)
    line_ecn = make_hydraulic_line(y_offset=15.0 - 1.2)

    clr_nom = min_distance(bracket, line_nom)
    clr_ecn = min_distance(bracket, line_ecn)

    parts = {
        "bracket": export_stl_b64(bracket),
        "line_nom": export_stl_b64(line_nom),
        "line_ecn": export_stl_b64(line_ecn),
    }

    html = HTML_TEMPLATE
    for key, data in parts.items():
        html = html.replace(f"@@{key}@@", data)
    html = html.replace("@@clr_nom@@", f"{clr_nom:.3f}")
    html = html.replace("@@clr_ecn@@", f"{clr_ecn:.3f}")
    html = html.replace("@@req@@", f"{REQ_CLEARANCE:.1f}")

    out = "bracket_view.html"
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[view] wrote {out}  --  open it in any browser")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Bracket 3D viewer</title>
<style>
  html,body{margin:0;height:100%;background:#1e1e28;font-family:system-ui,sans-serif;color:#ddd;overflow:hidden}
  #ui{position:absolute;top:12px;left:12px;background:rgba(0,0,0,.55);
      padding:12px 14px;border-radius:8px;font-size:13px;line-height:1.7}
  #ui b{color:#fff}
  .sw{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:6px;vertical-align:middle}
  label{display:block;cursor:pointer;user-select:none}
  .pass{color:#5fd35f}.fail{color:#ff6b6b}
  #hint{position:absolute;bottom:10px;left:12px;font-size:11px;color:#888}
</style>
</head>
<body>
<div id="ui">
  <div style="margin-bottom:8px"><b>Bracket clearance study</b></div>
  <label><input type="checkbox" id="cb-bracket" checked>
    <span class="sw" style="background:#9aa3b2"></span>Bracket</label>
  <label><input type="checkbox" id="cb-nom" checked>
    <span class="sw" style="background:#5fd35f"></span>Hydraulic line — nominal</label>
  <label><input type="checkbox" id="cb-ecn">
    <span class="sw" style="background:#ff6b6b"></span>Hydraulic line — post-ECN</label>
  <div style="margin-top:8px;border-top:1px solid #444;padding-top:8px">
    nominal clearance: <b class="pass">@@clr_nom@@ mm</b><br>
    post-ECN clearance: <b class="fail">@@clr_ecn@@ mm</b><br>
    requirement: &ge; @@req@@ mm
  </div>
</div>
<div id="hint">drag = rotate &nbsp;|&nbsp; scroll = zoom &nbsp;|&nbsp; right-drag = pan</div>

<script type="importmap">
{ "imports": {
  "three": "https://unpkg.com/three@0.160.0/build/three.module.js",
  "three/addons/": "https://unpkg.com/three@0.160.0/examples/jsm/"
}}
</script>
<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';

const DATA = {
  bracket: "@@bracket@@",
  line_nom: "@@line_nom@@",
  line_ecn: "@@line_ecn@@"
};

function b64ToArrayBuffer(b64){
  const bin = atob(b64);
  const buf = new Uint8Array(bin.length);
  for(let i=0;i<bin.length;i++) buf[i]=bin.charCodeAt(i);
  return buf.buffer;
}

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x1e1e28);

const camera = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 0.1, 5000);
camera.position.set(120, 90, 140);

const renderer = new THREE.WebGLRenderer({antialias:true});
renderer.setPixelRatio(devicePixelRatio);
renderer.setSize(innerWidth, innerHeight);
document.body.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;

scene.add(new THREE.AmbientLight(0xffffff, 0.6));
const d1 = new THREE.DirectionalLight(0xffffff, 0.9); d1.position.set(1,1,1); scene.add(d1);
const d2 = new THREE.DirectionalLight(0xffffff, 0.5); d2.position.set(-1,0.5,-1); scene.add(d2);

const grid = new THREE.GridHelper(200, 20, 0x444455, 0x33333f);
scene.add(grid);
scene.add(new THREE.AxesHelper(40));

const loader = new STLLoader();
function addPart(b64, color, opacity){
  const geo = loader.parse(b64ToArrayBuffer(b64));
  geo.computeVertexNormals();
  const mat = new THREE.MeshPhongMaterial({
    color, opacity, transparent: opacity<1, shininess:40,
    side: THREE.DoubleSide
  });
  const mesh = new THREE.Mesh(geo, mat);
  scene.add(mesh);
  return mesh;
}

const bracket = addPart(DATA.bracket, 0x9aa3b2, 1.0);
const lineNom = addPart(DATA.line_nom, 0x5fd35f, 0.85);
const lineEcn = addPart(DATA.line_ecn, 0xff6b6b, 0.85);
lineEcn.visible = false;

// center the camera on the whole assembly
const box = new THREE.Box3().setFromObject(bracket).union(new THREE.Box3().setFromObject(lineNom));
const ctr = box.getCenter(new THREE.Vector3());
controls.target.copy(ctr);
camera.lookAt(ctr);

document.getElementById('cb-bracket').onchange = e => bracket.visible = e.target.checked;
document.getElementById('cb-nom').onchange = e => lineNom.visible = e.target.checked;
document.getElementById('cb-ecn').onchange = e => lineEcn.visible = e.target.checked;

addEventListener('resize', ()=>{
  camera.aspect = innerWidth/innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

(function animate(){
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
