import * as T from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'

export default function mount({parentElement: root, data: scene}) {
  // A v2 data update may reuse the shadow root without an unmount.
  root.disposeCamera?.()
  const get = selector => root.querySelector(selector)
  const canvas = get('canvas'), auto = get('input'), status = get('output')
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  get('strong').textContent = scene
  const panel = root.host.closest('.st-key-camera_panel')
  let unknown = false, target = 0, failed = false, available = true
  let previousState
  function sync() {
    const marker = panel.querySelector('#camera-status')
    if (!marker) return
    const {state, fill} = marker.dataset
    // The submit button is below the model, especially on narrow screens.
    if ((state === 'busy' || state === 'failed') && state !== previousState) {
      const rect = panel.getBoundingClientRect()
      if (rect.top < 60 || rect.bottom > innerHeight) {
        panel.scrollIntoView({block:'center', behavior:reduced.matches ? 'instant' : 'smooth'})
      }
    }
    previousState = state
    failed = state === 'failed'
    if (fill) target = Number(fill)
    if (state === 'idle') target = 0
    unknown = state === 'busy' && !fill
    status.className = unknown ? 'busy' : ''
    status.textContent = marker.textContent || (available ? 'Drag to rotate · Scroll or pinch to zoom' : 'WebGL 2 unavailable')
  }
  const observer = new MutationObserver(sync)
  observer.observe(panel, {childList:true, subtree:true, attributes:true, attributeFilter:['data-state','data-fill']})
  sync()
  if (!canvas.getContext('webgl2', {alpha:true, antialias:true})) {
    available = false
    get('.stage').hidden = true
    get('footer').style.display = 'none'
    sync()
    return () => observer.disconnect()
  }

  const renderer = new T.WebGLRenderer({canvas, alpha:true, antialias:true})
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
  renderer.toneMapping = T.ACESFilmicToneMapping
  const world = new T.Scene()
  const room = new RoomEnvironment(), pmrem = new T.PMREMGenerator(renderer)
  const env = pmrem.fromScene(room, .035)
  world.environment = env.texture
  room.dispose()
  pmrem.dispose()
  const key = new T.DirectionalLight(0xffffff, 2)
  key.position.set(4,6,3)
  world.add(key)
  const cube = scene === 'Rotating Cube'
  const geometry = cube ? new RoundedBoxGeometry(1.5,1.5,1.5,5,.065) : new T.SphereGeometry(.92,96,64)
  const material = new T.MeshStandardMaterial({color:0xcad1dc, metalness:.87, roughness:.27})
  const fill = {value:0}
  // Local height is independent of the orbit camera and illustrative motion.
  material.onBeforeCompile = shader => {
    shader.uniforms.fill = fill
    shader.vertexShader = 'varying float localHeight;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>', `#include <begin_vertex>
      localHeight = .5 + position.y / ${cube ? '1.5' : '1.84'};`)
    shader.fragmentShader = 'uniform float fill; varying float localHeight;\n' + shader.fragmentShader.replace(
      '#include <color_fragment>', `#include <color_fragment>
      float red = fill <= 0. ? 0. : fill >= 1. ? 1. : 1.-smoothstep(fill-.004,fill+.004,localHeight);
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.96,.009,.024), red);`)
  }
  const subject = new T.Mesh(geometry,material)
  world.add(subject)
  const camera = new T.PerspectiveCamera(35,1,.1,40)
  camera.position.set(3,2,4.3)
  const controls = new OrbitControls(camera,canvas)
  controls.enablePan = false
  controls.minDistance = 2.5
  controls.maxDistance = 11
  let interacting = false, resume = 0, phase = 0
  const saveView = () => { sessionStorage.cameraView = JSON.stringify(camera.position.toArray()) }
  const pause = () => {
    interacting = false
    resume = performance.now()+2000
    saveView()
  }
  controls.addEventListener('start', () => interacting = true)
  controls.addEventListener('end', pause)
  auto.checked = !reduced.matches && sessionStorage.cameraAuto !== 'false'
  auto.onchange = () => { sessionStorage.cameraAuto = auto.checked }
  const motionChanged = () => { if (reduced.matches) auto.checked = false }
  reduced.addEventListener('change', motionChanged)
  get('button').onclick = () => { controls.reset(); phase = 0; pause() }
  if (sessionStorage.cameraView) {
    camera.position.fromArray(JSON.parse(sessionStorage.cameraView))
    controls.update()
  }
  let dirty = true
  const resize = new ResizeObserver(() => {
    const w = canvas.clientWidth, h = canvas.clientHeight
    if (!w || !h) return
    renderer.setSize(w,h,false)
    camera.aspect = w/h
    camera.fov = 35 / Math.min(1,camera.aspect)
    camera.updateProjectionMatrix()
    dirty = true
  })
  resize.observe(canvas)
  let last = performance.now(), saved = 0
  controls.addEventListener('change', () => dirty = true)
  const invalidate = () => dirty = true
  canvas.addEventListener('webglcontextrestored', invalidate)
  renderer.setAnimationLoop(now => {
    const dt = Math.min(.08,(now-last)/1000)
    last = now
    if (failed) return
    const speed = auto.checked && !interacting ? T.MathUtils.smoothstep(now,resume,resume+700) : 0
    if (speed) {
      controls.autoRotate = true
      controls.autoRotateSpeed = 1.65*speed
      controls.update(dt)
      controls.autoRotate = false
      phase += dt*speed
    }
    if (fill.value !== target) {
      fill.value = reduced.matches ? target : T.MathUtils.damp(fill.value,target,12,dt)
      if (Math.abs(fill.value-target)<.001) fill.value = target
      dirty = true
    }
    const intensity = unknown && !reduced.matches ? 1 + .2*Math.sin(now/350) : 1
    if (material.envMapIntensity !== intensity) {
      material.envMapIntensity = intensity
      dirty = true
    }
    if (!dirty) return
    if (!cube) {
      const bounce = scene === 'Bouncing Ball'
      subject.position.x = .18*Math.sin(phase)
      subject.position.y = bounce ? .22*Math.abs(Math.sin(phase*1.6)) : 0
      subject.position.z = bounce ? 0 : .12*Math.cos(phase)
    }
    if (now - saved > 500) {
      saveView()
      saved = now
    }
    renderer.render(world,camera)
    dirty = false
  })
  const dispose = () => {
    if (root.disposeCamera !== dispose) return
    delete root.disposeCamera
    saveView()
    reduced.removeEventListener('change',motionChanged)
    observer.disconnect()
    resize.disconnect()
    canvas.removeEventListener('webglcontextrestored', invalidate)
    renderer.setAnimationLoop(null)
    controls.dispose()
    geometry.dispose()
    material.dispose()
    env.dispose()
    renderer.dispose()
    // Streamlit can reuse the same canvas during an update.
    if (!canvas.isConnected) renderer.forceContextLoss()
  }
  root.disposeCamera = dispose
  return dispose
}
