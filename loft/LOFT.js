import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.outputColorSpace = THREE.SRGBColorSpace;

renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setClearColor(0x000000);
renderer.setPixelRatio(window.devicePixelRatio);

renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();

const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 1, 1000);
camera.position.set(0, 50, 150); // Add this line

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.enablePan = false;
controls.minDistance = 30;
controls.maxDistance = 100;
controls.minPolarAngle = 0;
controls.maxPolarAngle = 1.5;
controls.autoRotate = false;
controls.target = new THREE.Vector3(0, 1, 0);
controls.update();

const groundGeometry = new THREE.PlaneGeometry(20, 0, 32, 32);
groundGeometry.rotateX(-Math.PI / 2);
const groundMaterial = new THREE.MeshStandardMaterial({
  color: 0x555555,
  side: THREE.DoubleSide
});
const groundMesh = new THREE.Mesh(groundGeometry, groundMaterial);
groundMesh.castShadow = false;
groundMesh.receiveShadow = true;
scene.add(groundMesh);

// const spotLight = new THREE.SpotLight(0xffffff, 100000, 500, 1, 1);
// spotLight.position.set(20, 120, 50);
// spotLight.castShadow = true;
// spotLight.shadow.bias = -0.0001;
// scene.add(spotLight);

const spotLightFront = new THREE.SpotLight(0xffffff, 500, 500, Math.PI / 4, 1, 1);
spotLightFront.position.set(0, 150, 150);
spotLightFront.castShadow = true;
scene.add(spotLightFront);

// SpotLight ด้านหลัง
const spotLightBack = new THREE.SpotLight(0xffffff, 500, 500, Math.PI / 4, 1, 1);
spotLightBack.position.set(0, 150, -150);
spotLightBack.castShadow = true;
scene.add(spotLightBack);

// SpotLight ด้านซ้าย
const spotLightLeft = new THREE.SpotLight(0xffffff, 500, 500, Math.PI / 4, 1, 1);
spotLightLeft.position.set(-150, 150, 0);
spotLightLeft.castShadow = true;
scene.add(spotLightLeft);

// SpotLight ด้านขวา
const spotLightRight = new THREE.SpotLight(0xffffff, 500, 500, Math.PI / 4, 1, 1);
spotLightRight.position.set(150, 150, 0);
spotLightRight.castShadow = true;
scene.add(spotLightRight);

const loader = new GLTFLoader().setPath('loft_final/');
loader.load('loft_room_sun.glb', (gltf) => {
  const mesh = gltf.scene;
  mesh.position.set(-12, 0, 20);
  mesh.scale.set(1, 1, 1);

  // คำนวณศูนย์กลางของโมเดล
  const boundingBox = new THREE.Box3().setFromObject(mesh);
  const center = new THREE.Vector3();
  boundingBox.getCenter(center);

  // ตั้งกล้องให้มองไปยังศูนย์กลางของโมเดล
  camera.lookAt(center);
  controls.target.copy(center); // ปรับ OrbitControls ให้หมุนรอบศูนย์กลาง
  controls.update();

  // เพิ่มโมเดลเข้าไปใน scene
  scene.add(mesh);
}, (xhr) => {
  console.log(`Loading ${xhr.loaded / xhr.total * 100}%`);
}, (error) => {
  console.error('Error loading model:', error);
});

// ทำการ resize เมื่อขนาดหน้าต่างเปลี่ยนแปลง
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ฟังก์ชัน render
function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}

animate();