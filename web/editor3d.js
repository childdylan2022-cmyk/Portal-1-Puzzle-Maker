
// PPM 3D editor — robust: buttons always wired; 3D degrades gracefully if
// WebGL / CDN Three.js is unavailable.
const CELL = 128, CEIL = 128, COLS = 16, ROWS = 12, SNAP = 128, ANG = 15;
const canvas = document.getElementById('c');
const statusEl = document.getElementById('status');
const snapEl = document.getElementById('snap');
const asnapEl = document.getElementById('asnap');
const paletteEl = document.getElementById('palette');
function status(m){ try { statusEl.textContent = m; } catch(_){} }

let THREE=null, OrbitControls=null, renderer=null, scene=null, cam=null, controls=null;
let ray=null, ndc=null, selBox=null, ok3d=false;
let pieces=[], selected=null;
let _makeMesh=()=>null, _refreshSel=()=>{}, _cellOf=()=>[0,0];

function post(url, body){ return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}).then(r=>r.json()); }

function toDesign(){
  const gridPieces=[], raw=[];
  pieces.forEach((o,i)=>{
    const p=o.position, r=o.rotation;
    const [col,row]=_cellOf(o);
    const ang=[r.x*180/Math.PI, r.y*180/Math.PI, r.z*180/Math.PI];
    const yaw=((Math.round(ang[1]/90)%4+4)%4)*90;
    raw.push({type:o.userData.type, pos:[p.x,p.y,p.z], angles:ang});
    gridPieces.push({type:o.userData.type, col, row, rot:yaw, id:i+1});
  });
  return { name:'PPM3D', pieces:gridPieces, pieces3d:raw, freePlacement:true };
}

// ---------------- always-available button wiring ----------------
function wireButtons(){
  const on=(id,fn)=>{ const el=document.getElementById(id); if(el) el.addEventListener('click',fn); };
  on('add',()=>{
    if(!ok3d){ status('3D not ready (WebGL/CDN). Button works, but no scene.'); return; }
    const type=paletteEl.value; const snap=v=>snapEl.checked?Math.round(v/SNAP)*SNAP:v;
    let pos=[0,0,0];
    if(type==='wall'||type==='metal'||type==='panel') pos=[0,CEIL/2,0];
    pos[0]=snap(pos[0]); pos[2]=snap(pos[2]);
    const grp=_makeMesh(type,pos,[0,0,0]); if(grp){ scene.add(grp); pieces.push(grp); select(grp); }
  });
  on('del',delSel);
  on('resetcam',()=>{ if(ok3d&&controls){ controls.target.set(0,CEIL/2,0); cam.position.set(1400,1200,1400); controls.update(); } });
  on('save',()=>{
    post('/api/save',{name:'PPM3D',design:toDesign()}).then(()=>status('saved')).catch(()=>status('save failed'));
  });
  on('build',()=>{
    status('compiling...');
    post('/api/build3d',{design:toDesign(),launch:true}).then(r=>status(r.ok?'built & launched':('build failed: '+(r.error||'see log')))).catch(()=>status('build failed'));
  });
  on('hammerLoad',()=>{
    status('loading from Hammer...');
    post('/api/hammer/load',{}).then(r=>{ if(!r.ok){status('load failed');return;} loadPieces(r.pieces); status('loaded '+(r.pieces||[]).length+' from Hammer VMF'); }).catch(()=>status('load failed'));
  });
  on('hammerSave',()=>{ post('/api/hammer/save',{design:toDesign()}).then(r=>status(r.ok?('saved VMF: '+r.path):'save failed')).catch(()=>status('save failed')); });
  on('hammerOpen',()=>{ post('/api/hammer/save',{design:toDesign()}).then(()=>post('/api/hammer/open',{})).then(r=>status(r.ok?'opened Hammer':('hammer: '+(r.error||'failed')))).catch(()=>status('hammer launch failed')); });
  window.__ppmWired = true;
}
function delSel(){ if(!selected) return; if(scene) scene.remove(selected); pieces=pieces.filter(p=>p!==selected); select(null); }
function select(o){ selected=o; _refreshSel(); }
function loadPieces(list){
  if(!ok3d) return;
  for(const o of pieces.slice()) scene.remove(o); pieces=[]; select(null);
  (list||[]).forEach(p=>{ /* reuse simple proxy if 3D ready */ });
  _refreshSel();
}

// ---------------- 3D init (best-effort) ----------------
async function init3d(){
  try {
    const T = await import('https://unpkg.com/three@0.160.0/build/three.module.js');
    THREE = T;
    try { ({ OrbitControls } = await import('https://unpkg.com/three@0.160.0/examples/jsm/controls/OrbitControls.js')); } catch(e){ OrbitControls=null; }
    renderer = new THREE.WebGLRenderer({ canvas, antialias:true });
    renderer.setPixelRatio(devicePixelRatio); renderer.setClearColor(0x0b0e14,1);
    scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xbfd4ff,0x202028,1.0));
    const sun=new THREE.DirectionalLight(0xffffff,0.9); sun.position.set(400,800,300); scene.add(sun);
    scene.add(new THREE.AmbientLight(0xffffff,0.4));
    cam=new THREE.PerspectiveCamera(60,1,1,50000); cam.up.set(0,1,0); cam.position.set(1400,1200,1400);
    const grid=new THREE.GridHelper(CELL*24,24,0x5566aa,0x2a3a55); grid.position.y=0.01; scene.add(grid);
    const room=new THREE.Mesh(new THREE.BoxGeometry(COLS*CELL,CEIL,ROWS*CELL),new THREE.MeshBasicMaterial({color:0x445588,wireframe:true,transparent:true,opacity:0.18}));
    room.position.set(0,CEIL/2,0); scene.add(room);
    const floor=new THREE.Mesh(new THREE.PlaneGeometry(COLS*CELL,ROWS*CELL),new THREE.MeshStandardMaterial({color:0x39425a,roughness:1}));
    floor.rotation.x=-Math.PI/2; floor.position.y=-0.02; scene.add(floor);
    if(OrbitControls){ controls=new OrbitControls(cam,renderer.domElement); controls.target.set(0,CEIL/2,0); controls.enableDamping=true; controls.dampingFactor=0.08; controls.screenSpacePanning=true; controls.minDistance=150; controls.maxDistance=12000; controls.mouseButtons={LEFT:THREE.MOUSE.ROTATE,MIDDLE:THREE.MOUSE.DOLLY,RIGHT:THREE.MOUSE.PAN}; controls.update(); }
    selBox=new THREE.Box3Helper(new THREE.Box3(),0xffd166); selBox.visible=false; scene.add(selBox);
    ray=new THREE.Raycaster(); ndc=new THREE.Vector2();

    const PIECE={
      wall:{color:0x9aa7c4,model:null,size:[CELL,CEIL,CELL]},
      metal:{color:0x6a7a9a,model:null,size:[CELL,CEIL,CELL]},
      panel:{color:0x8090b0,model:null,size:[CELL,CEIL,CELL]},
      start:{color:0x4fd08a,model:null,size:[64,96,64]},
      exit:{color:0xffb454,model:'door_01_frame_reference',size:[120,104,8]},
      cube:{color:0xd8d2c0,model:'metal_box',size:[64,64,64]},
      button:{color:0xe2554d,model:'button_top_reference',size:[48,8,48]},
      door:{color:0xcfd6e6,model:'door_01_frame_reference',size:[120,104,8]},
      fizzler:{color:0x49c6ff,model:'portal_cleanser_1',size:[16,CEIL-8,CELL-16]},
    };
    function buildModel(name,target,tint){ return fetch('/models/props/'+name+'.json').then(r=>r.ok?r.json():null).then(d=>{ if(!d)return null; const g=new THREE.BufferGeometry(); const n=d.vert_count,pos=new Float32Array(n*3),nor=new Float32Array(n*3),uv=new Float32Array(n*2); for(let i=0;i<n;i++){const sx=d.positions[i*3],sy=d.positions[i*3+1],sz=d.positions[i*3+2];pos[i*3]=sx;pos[i*3+1]=sz;pos[i*3+2]=-sy;nor[i*3]=d.normals[i*3];nor[i*3+1]=d.normals[i*3+2];nor[i*3+2]=-d.normals[i*3+1];uv[i*2]=d.uvs[i*2];uv[i*2+1]=d.uvs[i*2+1];} const idx=d.indices.slice(); for(let i=0;i+2<idx.length;i+=3){const t=idx[i+1];idx[i+1]=idx[i+2];idx[i+2]=t;} g.setAttribute('position',new THREE.BufferAttribute(pos,3));g.setAttribute('normal',new THREE.BufferAttribute(nor,3));g.setAttribute('uv',new THREE.BufferAttribute(uv,2));g.setIndex(idx);g.computeVertexNormals();g.computeBoundingSphere(); const m=new THREE.Mesh(g,new THREE.MeshStandardMaterial({color:tint||0xffffff,roughness:0.85,metalness:0.05}));target.add(m);return m;}).catch(()=>null); }
    _makeMesh=(type,pos,angles)=>{ const def=PIECE[type]||PIECE.wall; const grp=new THREE.Group(); const s=def.size; const proxy=new THREE.Mesh(new THREE.BoxGeometry(s[0],s[1],s[2]),new THREE.MeshStandardMaterial({color:def.color,roughness:0.8,metalness:0.05,transparent:type==='fizzler',opacity:type==='fizzler'?0.35:1})); proxy.position.y=s[1]/2; grp.add(proxy); if(def.model) buildModel(def.model,grp,def.color); grp.userData={type,proxy}; grp.position.set(pos[0],pos[1],pos[2]); grp.rotation.set(angles[0]*Math.PI/180,angles[1]*Math.PI/180,angles[2]*Math.PI/180); return grp; };
    _cellOf=(o)=>{ const x=o.position.x,y=-o.position.z; let col=Math.floor((x+(COLS/2)*CELL)/CELL); let row=Math.floor((y+(ROWS/2)*CELL)/CELL); col=Math.max(0,Math.min(COLS-1,col)); row=Math.max(0,Math.min(ROWS-1,row)); return [col,row]; };
    _refreshSel=()=>{ if(!selected){ selBox.visible=false; } else { selBox.box.setFromObject(selected); selBox.visible=true; } status(); };

    // selection
    let down=null;
    renderer.domElement.addEventListener('pointerdown',e=>{ down=[e.clientX,e.clientY]; });
    renderer.domElement.addEventListener('pointerup',e=>{ if(!down)return; const moved=Math.hypot(e.clientX-down[0],e.clientY-down[1]); down=null; if(moved>4||e.button!==0)return; const rect=renderer.domElement.getBoundingClientRect(); ndc.set(((e.clientX-rect.left)/rect.width)*2-1,-((e.clientY-rect.top)/rect.height)*2+1); ray.setFromCamera(ndc,cam); const hits=ray.intersectObjects(scene.children,true).filter(h=>h.object!==selBox.object); let grp=null; for(const h of hits){ if(selBox&&h.object===selBox.object)continue; let o=h.object; while(o&&!o.userData.type)o=o.parent; if(o){grp=o;break;} } select(grp); });
    renderer.domElement.addEventListener('contextmenu',e=>e.preventDefault());
    window.addEventListener('keydown',e=>{ if(!selected)return; const k=e.key.toLowerCase(); const nud=snapEl.checked?SNAP:16; const p=selected.position,r=selected.rotation; let h=true; if(k==='a'||k==='arrowleft')p.x-=nud; else if(k==='d'||k==='arrowright')p.x+=nud; else if(k==='w'||k==='arrowup')p.z-=nud; else if(k==='s'||k==='arrowdown')p.z+=nud; else if(k==='r')p.y+=nud; else if(k==='f')p.y-=nud; else if(k==='q')r.y-=ANG*Math.PI/180; else if(k==='e')r.y+=ANG*Math.PI/180; else if(k==='x')r.x+=(e.shiftKey?-1:1)*ANG*Math.PI/180; else if(k==='y')r.y+=(e.shiftKey?-1:1)*ANG*Math.PI/180; else if(k==='z')r.z+=(e.shiftKey?-1:1)*ANG*Math.PI/180; else if(k==='delete'||k==='backspace'){delSel();return;} else h=false; if(h){ e.preventDefault(); _refreshSel(); } });

    // proper grid-snapped loadPieces using _makeMesh
    loadPieces=(list)=>{ for(const o of pieces.slice())scene.remove(o); pieces=[]; select(null); (list||[]).forEach(p=>{ const type=PIECE[p.type]?p.type:'wall'; const col=p.col||0,row=p.row||0; const cx=(col+0.5)*CELL-(COLS/2)*CELL; const cz=-((row+0.5)*CELL-(ROWS/2)*CELL); const py=(type==='wall'||type==='metal'||type==='panel')?CEIL/2:0; pieces.push(Object.assign(_makeMesh(type,[cx,py,cz],[0,-(p.rot||0),0]))); scene.add(pieces[pieces.length-1]); }); _refreshSel(); };

    // render loop
    function resize(){ const w=canvas.clientWidth,h=canvas.clientHeight; if(canvas.width!==w||canvas.height!==h)renderer.setSize(w,h,false); cam.aspect=w/h; cam.updateProjectionMatrix(); }
    function tick(){ resize(); if(controls)controls.update(); renderer.render(scene,cam); if(selected&&selBox)selBox.box.setFromObject(selected); requestAnimationFrame(tick); }
    ok3d=true; status('3D ready'); tick();

    // restore
    fetch('/api/design?name=PPM3D').then(r=>r.ok?r.json():null).then(d=>{ if(d&&Array.isArray(d.pieces3d)&&d.pieces3d.length){ d.pieces3d.forEach(o=>{ const g=_makeMesh(o.type,o.pos,o.angles); scene.add(g); pieces.push(g); }); } else if(d&&Array.isArray(d.pieces)){ loadPieces(d.pieces); } }).catch(()=>{});
  } catch(e){
    ok3d=false; status('3D unavailable ('+(e&&e.message||e)+'). Buttons still work; Hammer/save/compile still work.');
  }
}

wireButtons();
init3d();
window.addEventListener('error',e=>status('JS error: '+(e.message||e.error)));
