// AUCTRA hero: Three.js auction gavel built from primitives + particles + parallax.
// Falls back gracefully when WebGL or Three.js is unavailable.
(function () {
  "use strict";
  var container = document.getElementById("hero-3d");
  if (!container) return;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function fallback() { container.classList.add("no-webgl"); }
  if (typeof THREE === "undefined") { fallback(); return; }

  var renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  } catch (e) { fallback(); return; }
  if (!renderer || !renderer.getContext()) { fallback(); return; }

  var width = container.clientWidth || 600;
  var height = container.clientHeight || 460;
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  container.appendChild(renderer.domElement);

  var scene = new THREE.Scene();
  var camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
  camera.position.set(0, 1.6, 9);

  scene.add(new THREE.AmbientLight(0x8fb8ff, 0.75));
  var key = new THREE.PointLight(0x38bdf8, 60, 40); key.position.set(5, 6, 6); scene.add(key);
  var rim = new THREE.PointLight(0x2563eb, 45, 40); rim.position.set(-6, 2, -3); scene.add(rim);
  var warm = new THREE.PointLight(0xfbbf24, 18, 30); warm.position.set(0, -3, 5); scene.add(warm);

  var gold = new THREE.MeshStandardMaterial({ color: 0xd9a441, metalness: 0.85, roughness: 0.28 });
  var darkWood = new THREE.MeshStandardMaterial({ color: 0x4a2c17, metalness: 0.15, roughness: 0.55 });
  var navyMetal = new THREE.MeshStandardMaterial({ color: 0x1d4ed8, metalness: 0.8, roughness: 0.25 });

  var gavel = new THREE.Group();
  // Head: cylinder along X with gold bands and end caps
  var head = new THREE.Mesh(new THREE.CylinderGeometry(0.85, 0.85, 2.5, 40), darkWood);
  head.rotation.z = Math.PI / 2;
  gavel.add(head);
  [-0.95, 0.95].forEach(function (x) {
    var band = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 0.9, 0.28, 40), gold);
    band.rotation.z = Math.PI / 2; band.position.x = x; gavel.add(band);
    var cap = new THREE.Mesh(new THREE.SphereGeometry(0.62, 32, 24), gold);
    cap.position.x = x * 1.38; cap.scale.x = 0.55; gavel.add(cap);
  });
  var collar = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.42, 0.5, 28), gold);
  collar.position.y = -0.95; gavel.add(collar);
  var handle = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.23, 3.1, 24), darkWood);
  handle.position.y = -2.65; gavel.add(handle);
  var knob = new THREE.Mesh(new THREE.SphereGeometry(0.34, 28, 20), gold);
  knob.position.y = -4.25; gavel.add(knob);
  gavel.rotation.z = -0.62;
  gavel.position.y = 1.15;
  scene.add(gavel);

  // Sound block (base disc) with glowing ring
  var block = new THREE.Mesh(new THREE.CylinderGeometry(1.65, 1.85, 0.42, 48), navyMetal);
  block.position.y = -2.55; scene.add(block);
  var ring = new THREE.Mesh(
    new THREE.TorusGeometry(2.15, 0.045, 16, 90),
    new THREE.MeshBasicMaterial({ color: 0x38bdf8 })
  );
  ring.rotation.x = Math.PI / 2; ring.position.y = -2.3; scene.add(ring);
  var ring2 = ring.clone();
  ring2.scale.setScalar(1.35); ring2.position.y = -2.75;
  ring2.material = new THREE.MeshBasicMaterial({ color: 0x2563eb, transparent: true, opacity: 0.55 });
  scene.add(ring2);

  // Floating coins
  var coins = [];
  for (var i = 0; i < 9; i++) {
    var coin = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.07, 28), gold);
    var angle = (i / 9) * Math.PI * 2;
    coin.position.set(Math.cos(angle) * 3.1, Math.sin(i * 1.7) * 1.5, Math.sin(angle) * 1.4 - 0.6);
    coin.rotation.set(Math.random() * 3, Math.random() * 3, 0);
    coin.userData = { baseY: coin.position.y, speed: 0.6 + Math.random() * 0.9, phase: Math.random() * 6 };
    scene.add(coin); coins.push(coin);
  }

  // Particles
  var count = 420;
  var positions = new Float32Array(count * 3);
  for (var p = 0; p < count; p++) {
    positions[p * 3] = (Math.random() - 0.5) * 14;
    positions[p * 3 + 1] = (Math.random() - 0.5) * 9;
    positions[p * 3 + 2] = (Math.random() - 0.5) * 6 - 1;
  }
  var geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  var particles = new THREE.Points(geo, new THREE.PointsMaterial({
    color: 0x7dd3fc, size: 0.045, transparent: true, opacity: 0.8
  }));
  scene.add(particles);

  var mouseX = 0, mouseY = 0;
  // Scroll progress through the hero (0 = top, 1 = hero scrolled past).
  // The gavel swings down and the camera pulls back as you scroll away,
  // like the hammer falling at the end of a lot.
  var scrollP = 0, scrollTarget = 0;
  function measureScroll() {
    var rect = container.getBoundingClientRect();
    var span = rect.height + window.innerHeight * 0.4;
    scrollTarget = Math.min(1, Math.max(0, -rect.top / span));
  }
  measureScroll();
  window.addEventListener("scroll", measureScroll, { passive: true });
  container.addEventListener("mousemove", function (e) {
    var r = container.getBoundingClientRect();
    mouseX = (e.clientX - r.left) / r.width - 0.5;
    mouseY = (e.clientY - r.top) / r.height - 0.5;
  });

  var clock = new THREE.Clock();
  var running = true;
  document.addEventListener("visibilitychange", function () { running = !document.hidden; });

  function renderFrame() {
    var t = clock.getElapsedTime();
    if (!reduced) {
      scrollP += (scrollTarget - scrollP) * 0.06;
      gavel.rotation.y = Math.sin(t * 0.55) * 0.42 + scrollP * 1.15;
      gavel.rotation.z = -0.62 + Math.sin(t * 0.9) * 0.07 - scrollP * 0.55;
      gavel.position.y = 1.15 + Math.sin(t * 1.15) * 0.22 - scrollP * 1.5;
      gavel.position.x = -scrollP * 1.6;
      particles.rotation.x = scrollP * 0.7;
      ring.position.y = -2.3 - scrollP * 0.9;
      ring2.position.y = -2.75 - scrollP * 0.9;
      ring.rotation.z = t * 0.35;
      ring2.rotation.z = -t * 0.22;
      particles.rotation.y = t * 0.035;
      coins.forEach(function (coin) {
        coin.position.y = coin.userData.baseY + Math.sin(t * coin.userData.speed + coin.userData.phase) * 0.32;
        coin.rotation.y += 0.02;
        coin.rotation.x += 0.008;
      });
      camera.position.x += (mouseX * 1.7 - camera.position.x) * 0.045;
      camera.position.y += (1.6 - mouseY * 1.1 + scrollP * 1.4 - camera.position.y) * 0.045;
      camera.position.z += (9 + scrollP * 3.2 - camera.position.z) * 0.05;
    }
    camera.lookAt(0, -0.2, 0);
    renderer.render(scene, camera);
  }

  if (reduced) {
    renderFrame();
  } else {
    (function animate() {
      requestAnimationFrame(animate);
      if (running) renderFrame();
    })();
  }

  window.addEventListener("resize", function () {
    var w = container.clientWidth, h = container.clientHeight;
    if (!w || !h) return;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  });
})();
