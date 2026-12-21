/*! Three.js and addons, MIT © 2010-2025 three.js authors. See THREE-LICENSE.txt. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Line2 } from 'three/addons/lines/Line2.js';
import { LineGeometry } from 'three/addons/lines/LineGeometry.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';

const el = id => document.getElementById(id);
const stage = el('stage'), canvas = document.querySelector('canvas');
const vec = xyz => new THREE.Vector3(...xyz);
const scene = new THREE.Scene(), overlays = new THREE.Group();
const camera = new THREE.OrthographicCamera(-1,1,1,-1,.1,2400);
const buildings = [], junctions = [], tags = [], pins = [];
let renderer, controls, model, navigation, selected, frame, failed = false;
let width = 1, height = 1, view = 'iso', campusPoints = [];

// Only Streamlit receives selections. It runs the search and returns the updated trace.
function send(type, data = {}) {
    window.parent.postMessage({isStreamlitMessage:true, type:'streamlit:'+type, ...data}, location.origin);
}

function fail(reason, error) {
    failed = true;
    el('status').hidden = false;
    el('status').textContent = reason + ' Choose 2D graph above to continue.';
    if (error) console.error(reason, error);
}

// Scale the orthographic frustum in metres using the projected extent of the subject.
function fit(points, direction, minimum) {
    const centre = new THREE.Box3().setFromPoints(points).getCenter(new THREE.Vector3());
    camera.position.copy(centre).addScaledVector(direction.normalize(), 800);
    camera.lookAt(centre);
    camera.updateMatrixWorld();
    const box = new THREE.Box3().setFromPoints(points.map(p => camera.worldToLocal(p.clone())));
    const size = box.getSize(new THREE.Vector3());
    const shift = box.getCenter(new THREE.Vector3());
    shift.z = 0;
    shift.applyQuaternion(camera.quaternion);
    controls.target.copy(centre).add(shift);
    camera.position.add(shift);
    camera.zoom = Math.min(width/Math.max(minimum,size.x),height/Math.max(minimum,size.y)) * .88;
    camera.updateProjectionMatrix();
    controls.update();
    draw();
}

function preset(mode) {
    if (!model) return;
    view = mode;
    el('iso').setAttribute('aria-pressed',mode==='iso');
    el('plan').setAttribute('aria-pressed',mode==='plan');
    el('fit').setAttribute('aria-pressed',mode==='fit');
    if (mode==='fit') {
        const points = navigation.route.length ? navigation.route : [navigation.startPoint];
        fit(points.map(vec),vec([0,1,.0001]),52);
    } else {
        fit(campusPoints,mode==='plan' ? vec([0,1,.0001]) : vec([.66,1.16,1]),1);
    }
}

function resize() {
    if (!renderer || failed) return;
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    if (model) camera.zoom *= Math.min(w/width,h/height);
    width = w; height = h;
    renderer.setSize(w,h,false);
    Object.assign(camera,{left:-w/2,right:w/2,top:h/2,bottom:-h/2});
    camera.updateProjectionMatrix();
    if (model && view !== 'manual') preset(view);
    draw();
}

function placeLabels() {
    const occupied = [];
    for (const item of [...pins,...(el('names').checked ? tags : [])]) {
        const pos = item.position.clone().project(camera);
        const x = (1+pos.x)*width/2, y = (1-pos.y)*height/2;
        const node = item.node, w = item.width, h = item.height;
        const left = x-w/2, top = y-(item.pin ? h+6 : h/2)-(item.lift || 0);
        node.hidden = Math.abs(pos.z)>1 || (item.pin
            ? x<0 || x>width || y<0 || y>height
            : left<0 || left+w>width || top<0 || top+h>height ||
              occupied.some(r => left<r.x+r.w+5 && left+w>r.x-5 && top<r.y+r.h+4 && top+h>r.y-4));
        if (node.hidden) continue;
        occupied.push({x:left,y:top,w,h});
        node.style.transform = 'translate('+Math.round(left)+'px,'+Math.round(top)+'px)';
    }
}

// No animation loop while the map is idle.
function draw() {
    if (!renderer || frame || failed) return;
    frame = requestAnimationFrame(() => {
        frame = null;
        if (!model || failed) return;
        try {
            renderer.render(scene,camera);
            placeLabels();
            el('status').hidden = true;
        } catch (error) {
            fail('The campus could not be rendered.',error);
        }
    });
}

function tagFor(data) {
    const node = document.createElement('button');
    const major = data.representation==='building';
    node.className = major ? 'tag major' : 'tag';
    node.textContent = data.display_name;
    node.title = data.node_id+' · '+data.display_name;
    node.dataset.node = data.node_id;
    node.onclick = () => {
        selected = data.node_id;
        el('info').querySelector('strong').textContent = node.title;
        el('info').hidden = false;
    };
    el('labels').append(node);
    // The manifest coordinates in GLB extras are local XYZ. Vertices are already Y-up.
    const [x,y,z] = data.visual_anchor_xyz;
    const lift = data.node_id==='N22' ? 19 : data.representation==='futsal' ? 24 : 0;
    tags.push({node,major,lift,position:vec([x,z,-y]),width:node.offsetWidth,height:node.offsetHeight});
}

function pin(point, type, text) {
    const node = document.createElement('span');
    node.className = type==='cross' ? 'cross' : 'pin '+type;
    node.textContent = text;
    el('markers').append(node);
    pins.push({node,position:vec(point),pin:type!=='cross',width:node.offsetWidth,height:node.offsetHeight});
}

function stroke(points, color, pixels, order, dashed=false) {
    const geometry = new LineGeometry().setPositions(points.flatMap(([x,y,z])=>[x,y+.12,z]));
    // Constant screen width and a light casing keep routes visible from campus scale.
    const material = new LineMaterial({color,linewidth:pixels,depthTest:false,depthWrite:false,
        transparent:true, dashed,dashSize:3,gapSize:1.5,toneMapped:false});
    const line = new Line2(geometry,material);
    if (dashed) line.computeLineDistances();
    line.renderOrder = order;
    overlays.add(line);
}

function midpoint(points) {
    const i = Math.floor(points.length/2);
    return points.length%2 ? points[i] : vec(points[i-1]).lerp(vec(points[i]),.5).toArray();
}

function updateRoute() {
    for (const child of overlays.children) {
        child.geometry.dispose();
        child.material.dispose();
    }
    overlays.clear();
    pins.length = 0;
    el('markers').replaceChildren();
    el('info').hidden = true;
    const n = navigation;
    for (const [edge,points] of Object.entries(n.blocked)) {
        stroke(points,0xffffff,7,4);
        stroke(points,0xbd381c,4,5,true);
        pin(midpoint(points),'cross','×');
        pins.at(-1).node.title = 'Blocked '+edge;
    }
    const stairs = Object.entries(n.avoidedStairs);
    for (const [edge,{trace,marker}] of stairs) {
        stroke(trace,0xffffff,7,4);
        stroke(trace,0xa45b00,4,5,true);
        pin(marker || midpoint(trace),'stairs','Stairs '+edge);
    }
    el('stairs-key').hidden = !stairs.length;
    if (n.found && n.route.length>1) {
        stroke(n.route,0xffffff,8,2);
        stroke(n.route,0x1262eb,4.8,3);
    }
    if (n.start===n.goal) pin(n.startPoint,'both','S / G');
    else {
        pin(n.startPoint,'start','S');
        pin(n.goalPoint,'goal','G');
    }
    el('notice').textContent = !n.found ? 'No available route' :
        n.start===n.goal ? 'Start and destination coincide' :
        n.review.length ? 'Possible building overlap · '+n.review.join(', ') : '';
    el('fit').disabled = !n.found;
    canvas.setAttribute('aria-label', n.start+' to '+n.goal+' · '+n.algorithm+' · '+
        (n.found ? n.distance.toFixed(3)+' m' : 'no route'));
    canvas.setAttribute('aria-description','Route: '+(n.edges.join(', ') || 'none')+
        '. Blocked: '+(Object.keys(n.blocked).join(', ') || 'none')+'.'+
        (stairs.length ? ' Avoided stairs: '+stairs.map(([edge])=>edge).join(', ')+'.' : ''));
    if (view==='fit' && n.found) preset('fit');
    draw();
}

function setTransparency() {
    const faded = el('transparent').checked;
    for (const mesh of buildings) {
        const mat = mesh.material;
        mat.transparent = faded;
        mat.opacity = faded ? .22 : 1;
        mat.depthWrite = !faded;
        mat.needsUpdate = true;
    }
    draw();
}

function install(root) {
    model = root;
    const copies = new Map();
    for (const object of root.children) {
        const data = object.userData;
        if (data.category==='destination') tagFor(data);
        if (data.visibility_group==='pin') object.visible = false;
        if (data.category==='junction') {
            junctions.push(object);
            object.visible = el('junctions').checked;
        }
        object.traverse(mesh => {
            if (!mesh.isMesh) return;
            mesh.receiveShadow = true;
            mesh.castShadow = !['ground','junction','path'].includes(data.category);
            if (data.category==='ground') {
                const attr = mesh.geometry.attributes.position;
                for (let i=0;i<attr.count;i++) campusPoints.push(new THREE.Vector3().fromBufferAttribute(attr,i));
            }
            if (data.building_id && data.visibility_group!=='pin') {
                // Reuse one clone per architectural material, leaving shared paving and plants opaque.
                if (!copies.has(mesh.material)) copies.set(mesh.material,mesh.material.clone());
                mesh.material = copies.get(mesh.material);
                buildings.push(mesh);
            }
        });
    }
    if (!campusPoints.length || !tags.length) throw new Error('Missing campus metadata');
    tags.sort((a,b)=>Number(b.major)-Number(a.major));
    scene.add(model,overlays);
    renderer.shadowMap.needsUpdate = true;
    setTransparency();
    preset('iso');
    updateRoute();
}

async function loadCampus(version, modelBytes) {
    // Chromium may skip its HTTP cache for large files. Cache just this public
    // model on localhost/HTTPS, with an ordinary fetch fallback for other origins.
    const url = new URL('e9_campus.glb?v='+version,location.href);
    let cache, response;
    try {
        cache = await window.caches?.open('e9-model-'+url.pathname);
        response = await cache?.match(url);
    } catch { cache = null; }
    const cached = Boolean(response);
    if (!cached) response = await fetch(url);
    if (!response.ok) throw new Error('Campus HTTP '+response.status);
    const progress = el('status').querySelector('progress');
    const bytes = new Uint8Array(modelBytes);
    const reader = response.body.getReader();
    let offset = 0;
    while (true) {
        const {done,value} = await reader.read();
        if (done) break;
        bytes.set(value,offset);
        offset += value.length;
        // Streamlit may compress HTTP responses. Count decoded bytes against the source file.
        if (progress && progress.isConnected) {
            progress.value = offset/modelBytes;
            el('status').firstChild.textContent = 'Loading campus · '+Math.round(progress.value*100)+'%';
        }
    }
    if (offset!==modelBytes) throw new Error('Incomplete campus GLB');
    el('status').firstChild.textContent = 'Preparing textures…';
    const gltf = await new GLTFLoader().parseAsync(bytes.buffer,'');
    install(gltf.scene);
    if (cache && !cached) {
        try {
            const old = await cache.keys();
            await cache.put(url,new Response(bytes));
            for (const entry of old) if (entry.url!==url.href) await cache.delete(entry);
        } catch { /* Quota and privacy settings must never disable navigation. */ }
    }
}

function init(version, modelBytes) {
    const context = canvas.getContext('webgl2',{antialias:true,alpha:false});
    if (!context) return fail('WebGL 2 is unavailable. Enable hardware acceleration or try another browser.');
    canvas.addEventListener('webglcontextlost',()=>fail('Graphics context lost. Refresh to reload the map.'));
    renderer = new THREE.WebGLRenderer({canvas,context,antialias:true});
    renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    scene.background = new THREE.Color(0xe7edef);
    const pmrem = new THREE.PMREMGenerator(renderer);
    const room = new RoomEnvironment();
    const environment = pmrem.fromScene(room,.04);
    scene.environment = environment.texture;
    scene.environmentIntensity = .48;
    room.dispose();
    pmrem.dispose();
    const sun = new THREE.DirectionalLight(0xfff3dc,2.45);
    sun.target.position.set(-163,0,34);
    sun.position.copy(sun.target.position).add(vec([-165,310,100]));
    Object.assign(sun.shadow.camera,{left:-215,right:215,top:195,bottom:-195,near:5,far:640});
    sun.shadow.camera.updateProjectionMatrix();
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048,2048);
    sun.shadow.normalBias = .12;
    sun.shadow.bias = -.00018;
    scene.add(sun,sun.target,new THREE.HemisphereLight(0xe5f3ff,0xb9ab95,1.15));
    controls = new OrbitControls(camera,canvas);
    controls.maxPolarAngle = Math.PI*.485;
    controls.minZoom = .35;
    controls.maxZoom = 42;
    controls.addEventListener('change',draw);
    controls.addEventListener('start',()=>{
        view='manual';
        for (const id of ['iso','plan','fit']) el(id).setAttribute('aria-pressed','false');
    });
    resize();
    loadCampus(version,modelBytes).catch(error=>fail('Campus model failed to load.',error));
    window.addEventListener('pagehide',()=>{
        controls.dispose();
        environment.dispose();
        renderer.dispose();
    },{once:true});
}

for (const id of ['iso','plan','fit','reset']) el(id).onclick = ()=>preset(id==='reset'?'iso':id);
el('names').onchange = () => {
    el('labels').hidden = !el('names').checked;
    el('info').hidden = true;
    draw();
};
el('junctions').onchange = () => {
    junctions.forEach(obj=>obj.visible=el('junctions').checked);
    draw();
};
el('transparent').onchange = setTransparency;
el('close').onclick = ()=>el('info').hidden=true;
canvas.addEventListener('pointerdown',()=>el('info').hidden=true);
for (const [id,field] of [['useStart','start'],['useGoal','goal']]) {
    el(id).onclick = ()=>{
        send('setComponentValue',{dataType:'json',value:{field,node:selected,nonce:Date.now()}});
        el('info').hidden = true;
    };
}
el('full').onclick = async ()=>{
    try {
        if (document.fullscreenElement) await document.exitFullscreen();
        else await el('viewer').requestFullscreen();
    } catch {
        el('notice').textContent = 'Fullscreen is disabled in this browser.';
    }
};
document.addEventListener('fullscreenchange',()=>{
    el('full').textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen';
});
new ResizeObserver(()=>{
    if (!document.fullscreenElement) send('setFrameHeight',{height:el('viewer').offsetHeight});
    resize();
}).observe(stage);
window.addEventListener('message',event=>{
    if (event.source!==window.parent || event.origin!==location.origin || event.data.type!=='streamlit:render') return;
    navigation = event.data.args.navigation;
    if (failed) return;
    try {
        if (!renderer) init(event.data.args.version,event.data.args.modelBytes);
        else if (model) updateRoute();
    } catch(error) { fail('Could not initialize the 3D map.',error); }
});
send('componentReady',{apiVersion:1});
send('setFrameHeight',{height:el('viewer').offsetHeight});
