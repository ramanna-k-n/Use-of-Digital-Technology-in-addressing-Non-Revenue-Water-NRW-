"use client";

import React, { useEffect, useRef } from "react";
import * as THREE from "three";
import { HydraulicLink, HydraulicNode } from "@/lib/api";

interface Twin3DProps {
  nodes: HydraulicNode[];
  links: HydraulicLink[];
  currentStepIndex: number;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
}

export function Twin3D({
  nodes,
  links,
  currentStepIndex,
  selectedNodeId,
  onSelectNode,
}: Twin3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const meshMapRef = useRef<Map<string, THREE.Mesh>>(new Map());
  const linkMeshMapRef = useRef<Map<string, THREE.Line | THREE.Mesh>>(new Map());

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const width = container.clientWidth || 800;
    const height = container.clientHeight || 500;

    // Scene
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0b1120); // industrial slate-950
    sceneRef.current = scene;

    // Camera
    const camera = new THREE.PerspectiveCamera(45, width / height, 1, 2000);
    camera.position.set(350, 450, 650);
    camera.lookAt(350, 0, 180);
    cameraRef.current = camera;

    // Renderer
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    rendererRef.current = renderer;
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    // Lights
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.7);
    scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0x38bdf8, 1.2);
    dirLight.position.set(400, 600, 300);
    scene.add(dirLight);

    // Grid Floor
    const gridHelper = new THREE.GridHelper(900, 30, 0x1e293b, 0x0f172a);
    gridHelper.position.set(350, -5, 180);
    scene.add(gridHelper);

    // Node & Link Object Containers
    const nodeGroup = new THREE.Group();
    const linkGroup = new THREE.Group();
    scene.add(nodeGroup);
    scene.add(linkGroup);

    // Mouse Controls (pan / rotate / zoom)
    let isDragging = false;
    let previousMousePosition = { x: 0, y: 0 };
    const cameraAngle = { theta: 0.9, phi: 0.7, radius: 800 };
    const centerTarget = new THREE.Vector3(350, 0, 180);

    const updateCameraPos = () => {
      camera.position.x = centerTarget.x + cameraAngle.radius * Math.sin(cameraAngle.phi) * Math.sin(cameraAngle.theta);
      camera.position.y = centerTarget.y + cameraAngle.radius * Math.cos(cameraAngle.phi);
      camera.position.z = centerTarget.z + cameraAngle.radius * Math.sin(cameraAngle.phi) * Math.cos(cameraAngle.theta);
      camera.lookAt(centerTarget);
    };
    updateCameraPos();

    const onMouseDown = (e: MouseEvent) => {
      isDragging = true;
      previousMousePosition = { x: e.clientX, y: e.clientY };
    };

    const onMouseMove = (e: MouseEvent) => {
      if (!isDragging) return;
      const deltaX = e.clientX - previousMousePosition.x;
      const deltaY = e.clientY - previousMousePosition.y;

      cameraAngle.theta -= deltaX * 0.005;
      cameraAngle.phi = Math.max(0.1, Math.min(Math.PI / 2 - 0.05, cameraAngle.phi - deltaY * 0.005));

      updateCameraPos();
      previousMousePosition = { x: e.clientX, y: e.clientY };
    };

    const onMouseUp = () => {
      isDragging = false;
    };

    const onWheel = (e: WheelEvent) => {
      cameraAngle.radius = Math.max(200, Math.min(1500, cameraAngle.radius + e.deltaY * 0.5));
      updateCameraPos();
      e.preventDefault();
    };

    const dom = renderer.domElement;
    dom.addEventListener("mousedown", onMouseDown);
    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
    dom.addEventListener("wheel", onWheel, { passive: false });

    // Click Raycaster for Node Selection
    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();

    const onClick = (e: MouseEvent) => {
      const rect = dom.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      raycaster.setFromCamera(mouse, camera);
      const meshes = Array.from(meshMapRef.current.values());
      const intersects = raycaster.intersectObjects(meshes, false);

      if (intersects.length > 0) {
        const hit = intersects[0].object as THREE.Mesh;
        const nodeId = hit.userData.nodeId;
        if (nodeId) {
          onSelectNode(nodeId);
        }
      }
    };
    dom.addEventListener("click", onClick);

    // Animation Loop
    let animId: number;
    const clock = new THREE.Clock();

    const animate = () => {
      animId = requestAnimationFrame(animate);
      const elapsedTime = clock.getElapsedTime();

      // Pulse leaking node if present
      meshMapRef.current.forEach((mesh) => {
        if (mesh.userData.hasLeak) {
          const s = 1 + Math.sin(elapsedTime * 6) * 0.25;
          mesh.scale.set(s, s, s);
        } else if (mesh.userData.isSelected) {
          const s = 1 + Math.sin(elapsedTime * 4) * 0.15;
          mesh.scale.set(s, s, s);
        } else {
          mesh.scale.set(1, 1, 1);
        }
      });

      renderer.render(scene, camera);
    };
    animate();

    const handleResize = () => {
      if (!container || !renderer || !camera) return;
      const nw = container.clientWidth;
      const nh = container.clientHeight;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener("resize", handleResize);

    return () => {
      cancelAnimationFrame(animId);
      dom.removeEventListener("mousedown", onMouseDown);
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
      dom.removeEventListener("wheel", onWheel);
      dom.removeEventListener("click", onClick);
      window.removeEventListener("resize", handleResize);
      renderer.dispose();
      if (container.contains(dom)) {
        container.removeChild(dom);
      }
    };
  }, [onSelectNode]);

  // Update Meshes and Topology when nodes/links or currentStepIndex change
  useEffect(() => {
    const scene = sceneRef.current;
    if (!scene) return;

    // Clear previous geometries
    meshMapRef.current.forEach((mesh) => scene.remove(mesh));
    meshMapRef.current.clear();
    linkMeshMapRef.current.forEach((m) => scene.remove(m));
    linkMeshMapRef.current.clear();

    const nodeCoords = new Map<string, THREE.Vector3>();

    // 1. Build Nodes
    nodes.forEach((n) => {
      const pos = new THREE.Vector3(n.x, n.z * 1.5, n.y);
      nodeCoords.set(n.id, pos);

      const pressure = n.pressures_bar?.[currentStepIndex] ?? n.avg_pressure_bar ?? 2.5;

      let color = 0x10b981; // emerald (safe pressure > 2.5 bar)
      if (n.has_leak) {
        color = 0xef4444; // red / rupture
      } else if (n.type === "reservoir") {
        color = 0x06b6d4; // cyan reservoir
      } else if (pressure < 1.5) {
        color = 0xf59e0b; // amber / warning pressure drop
      }

      const radius = n.type === "reservoir" ? 18 : 10;
      const geo = new THREE.SphereGeometry(radius, 24, 24);
      const mat = new THREE.MeshStandardMaterial({
        color,
        roughness: 0.3,
        metalness: 0.2,
        emissive: n.has_leak ? 0x991b1b : (n.id === selectedNodeId ? 0x0284c7 : 0x000000),
        emissiveIntensity: n.has_leak ? 0.8 : 0.4,
      });

      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.copy(pos);
      mesh.userData = {
        nodeId: n.id,
        hasLeak: n.has_leak,
        isSelected: n.id === selectedNodeId,
      };

      scene.add(mesh);
      meshMapRef.current.set(n.id, mesh);
    });

    // 2. Build Links (Pipes)
    links.forEach((p) => {
      const p1 = nodeCoords.get(p.start);
      const p2 = nodeCoords.get(p.end);
      if (!p1 || !p2) return;

      const flow = p.flow_rates_lpm?.[currentStepIndex] ?? p.avg_flow_lpm ?? 50.0;
      const velocity = p.velocities_mps?.[currentStepIndex] ?? p.avg_velocity_mps ?? 0.8;

      // Pipe geometry as 3D cylinder
      const distance = p1.distanceTo(p2);
      const direction = new THREE.Vector3().subVectors(p2, p1).normalize();
      const midpoint = new THREE.Vector3().addVectors(p1, p2).multiplyScalar(0.5);

      // Pipe radius proportional to diameter
      const pipeRadius = Math.max(2.5, (p.diameter_mm / 300.0) * 5.0);
      const cylinderGeo = new THREE.CylinderGeometry(pipeRadius, pipeRadius, distance, 12);

      // Color pipe based on velocity
      let pipeColor = 0x38bdf8; // sky-400
      if (velocity > 1.8) {
        pipeColor = 0xf43f5e; // high flow rose
      } else if (velocity < 0.2) {
        pipeColor = 0x64748b; // stagnant slate
      }

      const cylinderMat = new THREE.MeshStandardMaterial({
        color: pipeColor,
        roughness: 0.4,
        metalness: 0.1,
        transparent: true,
        opacity: 0.85,
      });

      const pipeMesh = new THREE.Mesh(cylinderGeo, cylinderMat);
      pipeMesh.position.copy(midpoint);

      // Align cylinder orientation with link direction
      const orientation = new THREE.Matrix4();
      const defaultAxis = new THREE.Vector3(0, 1, 0);
      const axis = new THREE.Vector3().crossVectors(defaultAxis, direction).normalize();
      const angle = Math.acos(defaultAxis.dot(direction));
      if (axis.lengthSq() > 0.0001) {
        orientation.makeRotationAxis(axis, angle);
        pipeMesh.quaternion.setFromRotationMatrix(orientation);
      }

      pipeMesh.userData = { linkId: p.id, flow, velocity };
      scene.add(pipeMesh);
      linkMeshMapRef.current.set(p.id, pipeMesh);
    });
  }, [nodes, links, currentStepIndex, selectedNodeId]);

  return (
    <div className="relative w-full h-[520px] rounded-lg overflow-hidden border border-slate-800 bg-slate-950 shadow-2xl">
      <div ref={mountRef} className="w-full h-full cursor-grab active:cursor-grabbing" />

      {/* 3D Legend & Controls Overlay */}
      <div className="absolute top-4 left-4 bg-slate-900/90 backdrop-blur-md border border-slate-700/60 rounded px-3 py-2 text-xs font-mono text-slate-300 space-y-1 shadow-lg pointer-events-none">
        <div className="text-slate-400 uppercase tracking-widest font-semibold text-[10px]">
          DMA-01 Digital Twin
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-cyan-400" />
          <span>R1 Reservoir (55m Head)</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-emerald-500" />
          <span>Nominal Pressure (&gt;2.5 bar)</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-amber-500" />
          <span>Low Pressure (&lt;1.5 bar)</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-block w-2.5 h-2.5 rounded-full bg-rose-500 animate-ping" />
          <span>Physical Leak / Rupture</span>
        </div>
      </div>

      <div className="absolute bottom-4 right-4 bg-slate-900/80 backdrop-blur border border-slate-800 rounded px-3 py-1.5 text-[11px] font-mono text-slate-400 pointer-events-none">
        Rotate: Left-Click Drag | Pan: Drag | Zoom: Scroll
      </div>
    </div>
  );
}
