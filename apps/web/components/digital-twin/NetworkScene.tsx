"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

export type NetworkNode = { id: string; name: string; type: string; x: number; y: number; z: number; status?: string };
export type NetworkLink = { id: string; name: string; fromNodeId: string; toNodeId: string; diameter: number; status?: string; flow: number };

type SceneProps = { nodes: NetworkNode[]; links: NetworkLink[]; selectedId: string | null; editMode?: boolean; onSelect: (id: string) => void; onMoveNode?: (id: string, x: number, z: number) => void };

export function NetworkScene({ nodes, links, selectedId, editMode = false, onSelect, onMoveNode }: SceneProps) {
  const mountRef = useRef<HTMLDivElement>(null);
  const selectedRef = useRef(selectedId);
  selectedRef.current = selectedId;

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x14221f);
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 2000);
    camera.position.set(0, 210, 420);
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mount.replaceChildren(renderer.domElement);
    scene.add(new THREE.HemisphereLight(0xdaf4e9, 0x15241f, 2.2));
    const key = new THREE.DirectionalLight(0xffe7bd, 2);
    key.position.set(100, 250, 120);
    scene.add(key);
    const grid = new THREE.GridHelper(520, 26, 0x36564b, 0x1d342e);
    grid.position.y = -8;
    scene.add(grid);
    const group = new THREE.Group();
    scene.add(group);
    const objects = new Map<string, THREE.Object3D>();
    const flowObjects: { mesh: THREE.Mesh; from: THREE.Vector3; to: THREE.Vector3; speed: number; offset: number }[] = [];
    const sprayObjects: { mesh: THREE.Mesh; origin: THREE.Vector3; direction: THREE.Vector3; offset: number }[] = [];
    const positions = new Map(nodes.map((node) => [node.id, new THREE.Vector3(node.x, node.y, node.z)]));

    nodes.forEach((node) => {
      const selected = node.id === selectedId;
      const color = node.type === "reservoir" ? 0xd8a85b : node.type === "tank" ? 0x6aa7b8 : node.status === "alert" ? 0xd55c4e : 0x8bc7a9;
      const body = node.type === "tank" ? new THREE.CylinderGeometry(18, 18, 42, 24) : node.type === "pump" ? new THREE.BoxGeometry(28, 24, 28) : node.type === "valve" ? new THREE.CylinderGeometry(14, 14, 10, 12) : new THREE.SphereGeometry(node.type === "reservoir" ? 22 : 12, 20, 20);
      const mesh = new THREE.Mesh(body, new THREE.MeshStandardMaterial({ color, emissive: selected ? 0xf3bf62 : 0x000000, emissiveIntensity: selected ? 0.8 : 0.05, roughness: 0.42 }));
      mesh.position.copy(positions.get(node.id)!);
      mesh.userData.id = node.id;
      group.add(mesh);
      objects.set(node.id, mesh);
      if (node.type === "tank") {
        const water = new THREE.Mesh(new THREE.CylinderGeometry(14, 14, 25, 24), new THREE.MeshStandardMaterial({ color: 0x3c9bb0, transparent: true, opacity: 0.8 }));
        water.position.set(node.x, node.y - 4, node.z);
        group.add(water);
      }
    });

    links.forEach((link) => {
      const from = positions.get(link.fromNodeId);
      const to = positions.get(link.toNodeId);
      if (!from || !to) return;
      const direction = new THREE.Vector3().subVectors(to, from);
      const radius = Math.max(2.5, link.diameter / 55);
      const pipe = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, direction.length(), 16), new THREE.MeshStandardMaterial({ color: link.status === "leak" ? 0xd55c4e : 0x76b9ad, emissive: link.id === selectedId ? 0xe8b65c : 0x000000, emissiveIntensity: link.id === selectedId ? 0.75 : 0.15, metalness: 0.25, roughness: 0.3 }));
      pipe.position.copy(from).add(to).multiplyScalar(0.5);
      pipe.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.clone().normalize());
      pipe.userData.id = link.id;
      group.add(pipe);
      objects.set(link.id, pipe);
      for (let index = 0; index < 5; index += 1) {
        const flow = new THREE.Mesh(new THREE.SphereGeometry(Math.max(2, radius * 0.7), 8, 8), new THREE.MeshBasicMaterial({ color: 0xd4f6ef }));
        group.add(flow);
        flowObjects.push({ mesh: flow, from: from.clone(), to: to.clone(), speed: Math.max(0.08, Math.min(0.55, link.flow / 2600)), offset: index / 5 });
      }
      if (link.status === "leak") {
        const midpoint = from.clone().lerp(to, 0.55);
        for (let index = 0; index < 9; index += 1) {
          const spray = new THREE.Mesh(new THREE.SphereGeometry(2.5 + (index % 3), 8, 8), new THREE.MeshBasicMaterial({ color: 0x8dd9ea, transparent: true }));
          group.add(spray);
          sprayObjects.push({ mesh: spray, origin: midpoint.clone(), direction: new THREE.Vector3((index - 4) * 0.22, 0.5 + (index % 3) * 0.2, (index % 2 ? 1 : -1) * 0.25), offset: index / 9 });
        }
      }
    });

    const resize = () => { const width = mount.clientWidth || 700; const height = mount.clientHeight || 500; camera.aspect = width / height; camera.updateProjectionMatrix(); renderer.setSize(width, height); };
    resize();
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const hitId = (event: MouseEvent) => { const rect = renderer.domElement.getBoundingClientRect(); pointer.set(((event.clientX - rect.left) / rect.width) * 2 - 1, -((event.clientY - rect.top) / rect.height) * 2 + 1); raycaster.setFromCamera(pointer, camera); return raycaster.intersectObjects(Array.from(objects.values()))[0]?.object.userData.id as string | undefined; };
    const click = (event: MouseEvent) => { const id = hitId(event); if (id) onSelect(id); };
    let rotating = false; let movingId: string | null = null; let lastX = 0; let lastY = 0;
    const down = (event: MouseEvent) => { const id = hitId(event); movingId = editMode && id && nodes.some((node) => node.id === id) ? id : null; rotating = !movingId; lastX = event.clientX; lastY = event.clientY; };
    const move = (event: MouseEvent) => { const dx = event.clientX - lastX; const dy = event.clientY - lastY; if (movingId) { const mesh = objects.get(movingId); if (mesh) { mesh.position.x += dx * 0.8; mesh.position.z += dy * 0.8; onMoveNode?.(movingId, mesh.position.x, mesh.position.z); } } else if (rotating) { group.rotation.y += dx * 0.006; group.rotation.x = Math.max(-0.45, Math.min(0.45, group.rotation.x + dy * 0.004)); } lastX = event.clientX; lastY = event.clientY; };
    const up = () => { movingId = null; rotating = false; };
    const wheel = (event: WheelEvent) => { camera.position.z = Math.max(220, Math.min(720, camera.position.z + event.deltaY * 0.35)); };
    renderer.domElement.addEventListener("click", click); renderer.domElement.addEventListener("mousedown", down); renderer.domElement.addEventListener("wheel", wheel); window.addEventListener("mousemove", move); window.addEventListener("mouseup", up); window.addEventListener("resize", resize);
    let frame = 0; const started = performance.now(); const animate = (now: number) => { frame = requestAnimationFrame(animate); const elapsed = (now - started) / 1000; flowObjects.forEach((item) => { const progress = (item.offset + elapsed * item.speed) % 1; item.mesh.position.lerpVectors(item.from, item.to, progress); }); sprayObjects.forEach((item) => { const progress = (item.offset + elapsed * 0.7) % 1; item.mesh.position.copy(item.origin).addScaledVector(item.direction, progress * 50); item.mesh.scale.setScalar(1 - progress * 0.65); }); objects.forEach((object, id) => { object.scale.setScalar(id === selectedRef.current ? 1 + Math.sin(now / 180) * 0.08 : 1); }); renderer.render(scene, camera); }; animate(performance.now());
    return () => { cancelAnimationFrame(frame); renderer.domElement.removeEventListener("click", click); renderer.domElement.removeEventListener("mousedown", down); renderer.domElement.removeEventListener("wheel", wheel); window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", up); window.removeEventListener("resize", resize); renderer.dispose(); mount.replaceChildren(); };
  }, [nodes, links, selectedId, editMode, onSelect, onMoveNode]);

  return <div ref={mountRef} className={`h-full min-h-[500px] w-full ${editMode ? "cursor-crosshair" : "cursor-grab"}`} aria-label="Interactive 3D water network" />;
}
