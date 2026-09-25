/**
 * Thin API client. Types here are copied from the ACTUAL verified response
 * shapes produced during backend testing, not guessed from the Pydantic
 * schema source alone — e.g. AIPrediction.reasons mixes numeric feature
 * values with one string field (contamination_mode), hence the union type.
 */
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function liveWebSocketUrl(zoneId: string, token: string): string {
  const base = API_BASE.startsWith("http")
    ? API_BASE.replace(/^http/, "ws")
    : `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}${API_BASE}`;
  const params = new URLSearchParams({ zone_id: zoneId, token });
  return `${base}/ws/live?${params.toString()}`;
}

// Hardware/IoT endpoints (routes_devices.py, routes_hardware.py) are
// registered on the FastAPI side WITH a literal /api/v1 prefix baked into
// the route path itself — deliberately, so a future breaking v2 doesn't
// break already-deployed device firmware (see routes_devices.py's module
// docstring). Every other route in this app has NO /api prefix in its
// Python registration and relies on nginx's generic /api/ location
// (infrastructure/nginx/nginx.conf) to add one and then strip it back off.
//
// Naively reusing API_BASE and also hardcoding "/api/v1/..." at each call
// site (the actual V8.0 bug, found and fixed here) double-counts the /api
// segment in production, where API_BASE is already "/api" — the browser
// would request "/api/api/v1/devices". That happened to still reach the
// right backend route by an accident of how nginx's generic location
// strips exactly one "/api/" prefix, which is fragile, non-obvious, and
// breaks the moment nginx's config changes shape. In dev, API_BASE is a
// bare host ("http://localhost:8000") with no /api segment in it at all,
// so the same hardcoded "/api/v1/..." path happened to be correct there
// for an entirely different, coincidental reason.
//
// HARDWARE_API_BASE is computed once, correctly, for both cases, and
// every hardware call below uses a path relative to it (e.g. "/devices",
// never "/api/v1/devices") — deterministic in both environments, and it
// actually exercises nginx's dedicated `location /api/v1/` block in
// production rather than relying on the old accidental double-strip.
// The dev/prod branch is a startsWith("http") check because that's the
// actual convention this project uses for the two cases (an absolute URL
// for talking directly to FastAPI in dev, a same-origin relative path for
// talking through nginx in prod) — a genuinely different production setup
// (e.g. a different reverse proxy with its own convention) would need its
// own NEXT_PUBLIC_API_URL value and might need this logic revisited.
const HARDWARE_API_BASE = API_BASE.startsWith("http") ? `${API_BASE}/api/v1` : `${API_BASE}/v1`;

export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  organization?: string | null;
  role: "admin" | "engineer" | "operator" | "viewer";
  status: "pending" | "active" | "suspended";
  is_active: boolean;
  assigned_zone_id?: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: UserOut;
}

export interface WaterZone {
  id: string;
  name: string;
  code: string;
  description: string | null;
}

export interface NRWRecord {
  id: string;
  zone_id: string;
  period_start: string;
  period_end: string;
  input_volume_liters: number;
  billed_consumption_liters: number;
  nrw_volume_liters: number;
  nrw_percentage: number;
  data_quality_flag: boolean;
  created_at: string;
}

export interface AIPrediction {
  id: string;
  zone_id: string;
  nrw_record_id: string | null;
  anomaly: boolean;
  risk_score: number;
  severity: "low" | "medium" | "high" | "critical";
  reasons: Record<string, number | string> | null;
  model_version: string;
  created_at: string;
}

export interface Alert {
  id: string;
  zone_id: string;
  prediction_id: string | null;
  severity: "low" | "medium" | "high" | "critical";
  message: string;
  status: "open" | "acknowledged" | "resolved";
  created_at: string;
  resolved_at: string | null;
}

export interface MaintenanceRecord {
  id: string;
  zone_id: string;
  alert_id: string | null;
  description: string;
  status: "pending" | "in_progress" | "completed" | "cancelled";
  assigned_to: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface Sensor {
  id: string;
  zone_id: string;
  sensor_type: string;
  serial_number: string;
  is_active: boolean;
  is_simulated: boolean;
  is_faulted: boolean;
  last_fault_reason: string | null;
  last_fault_at: string | null;
  created_at: string;
}

export interface Device {
  id: string;
  device_id: string;
  name: string;
  zone_id: string;
  manufacturer: string | null;
  model: string | null;
  firmware_version: string | null;
  protocol: string;
  status: "active" | "revoked";
  last_heartbeat_at: string | null;
  is_online: boolean;
  created_at: string;
}

export interface DeviceRegisterResult {
  id: string;
  device_id: string;
  name: string;
  zone_id: string;
  protocol: string;
  api_key: string;
}

export interface ConnectionTestResult {
  device_id: string;
  overall: "PASSED" | "FAILED";
  checks: { name: string; passed: boolean; detail?: string }[];
}

export interface HealthComponent {
  status: "ok" | "degraded" | "down";
  detail?: string;
  [key: string]: unknown;
}

export interface HealthReport {
  status: "ok" | "degraded";
  checked_at: string;
  components: Record<string, HealthComponent>;
}

export interface DemoRunResult {
  simulation: {
    zone_id: string;
    scenario: string;
    hours: number;
    interval_minutes: number;
    readings_created: number;
    consumption_readings_created: number;
    target_nrw_percentage: number;
    period_start: string;
    period_end: string;
  };
  nrw_record: NRWRecord;
  ai_prediction: AIPrediction | null;
  ai_error: string | null;
}

class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(
  path: string,
  token: string | null,
  options: RequestInit = {},
  base: string = API_BASE
): Promise<T> {
  const res = await fetch(`${base}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // response wasn't JSON — fall back to statusText, don't crash on it
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204 || (res.headers.get("content-length") ?? "0") === "0") {
    return undefined as T;
  }

  const contentType = res.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    return undefined as T;
  }

  return res.json();
}

export const api = {
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", null, {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  me: (token: string) => request<UserOut>("/auth/me", token),

  listZones: (token: string) => request<WaterZone[]>("/zones", token),

  listNrwRecords: (token: string, zoneId: string) =>
    request<NRWRecord[]>(`/nrw/${zoneId}`, token),

  listPredictions: (token: string, zoneId: string) =>
    request<AIPrediction[]>(`/ai/predictions/${zoneId}`, token),

  calculateNRW: (
    token: string,
    payload: { zone_id: string; period_start: string; period_end: string }
  ) =>
    request<NRWRecord>("/nrw/calculate", token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  predictNRW: (token: string, nrwRecordId: string) =>
    request<AIPrediction>(`/ai/predict/${nrwRecordId}`, token, {
      method: "POST",
    }),

  runDemo: (token: string, zoneId: string, scenario: "normal" | "leak", hours = 24) =>
    request<DemoRunResult>(
      `/data-sources/demo/${zoneId}?hours=${hours}&scenario=${scenario}`,
      token,
      { method: "POST" }
    ),

  // --- V8 additions ---

  listAlerts: (token: string, zoneId: string) =>
    request<Alert[]>(`/alerts/${zoneId}`, token),

  transitionAlert: (token: string, alertId: string, newStatus: Alert["status"]) =>
    request<Alert>(`/alerts/${alertId}/transition?new_status=${newStatus}`, token, { method: "POST" }),

  listMaintenance: (token: string, zoneId: string) =>
    request<MaintenanceRecord[]>(`/maintenance/${zoneId}`, token),

  createMaintenance: (
    token: string,
    payload: { zone_id: string; alert_id?: string | null; description: string; assigned_to?: string | null }
  ) => request<MaintenanceRecord>("/maintenance", token, { method: "POST", body: JSON.stringify(payload) }),

  transitionMaintenance: (token: string, taskId: string, newStatus: MaintenanceRecord["status"]) =>
    request<MaintenanceRecord>(`/maintenance/${taskId}/transition?new_status=${newStatus}`, token, { method: "POST" }),

  listSensors: (token: string, zoneId: string) =>
    request<Sensor[]>(`/zones/${zoneId}/sensors`, token),

  listDevices: (token: string) => request<Device[]>("/devices", token, {}, HARDWARE_API_BASE),

  getDevice: (token: string, deviceId: string) => request<Device>(`/devices/${deviceId}`, token, {}, HARDWARE_API_BASE),

  listNetworks: (token: string) => request<NetworkSummary[]>("/networks", token),

  createNetwork: (token: string, payload: { zone_id: string; name: string; description?: string | null }) =>
    request<NetworkSummary>("/networks", token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  createNode: (token: string, networkId: string, payload: { id: string; node_type: string; name: string; x?: number; y?: number; z?: number; elevation_m?: number | null; configuration?: Record<string, unknown> | null }) =>
    request<NetworkGraphNode>(`/networks/${networkId}/nodes`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  patchNode: (token: string, networkId: string, nodeId: string, payload: { name?: string; x?: number; y?: number; z?: number; elevation_m?: number | null; configuration?: Record<string, unknown> | null; state?: Record<string, unknown> | null }) =>
    request<NetworkGraphNode>(`/networks/${networkId}/nodes/${nodeId}`, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteNode: (token: string, networkId: string, nodeId: string) =>
    request<void>(`/networks/${networkId}/nodes/${nodeId}`, token, { method: "DELETE" }),

  createLink: (token: string, networkId: string, payload: { id: string; link_type?: string; name: string; from_node_id: string; to_node_id: string; length_m?: number | null; diameter_mm?: number | null; material?: string | null; configuration?: Record<string, unknown> | null }) =>
    request<NetworkGraphLink>(`/networks/${networkId}/links`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteLink: (token: string, networkId: string, linkId: string) =>
    request<void>(`/networks/${networkId}/links/${linkId}`, token, { method: "DELETE" }),

  createSensorMapping: (token: string, networkId: string, payload: { sensor_id: string; component_id?: string | null; node_id?: string | null; link_id?: string | null; device_id?: string | null; hardware_pin?: string | null; measurement_type: string; unit: string }) =>
    request<SensorMapping>(`/networks/${networkId}/sensor-mappings`, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getNetworkGraph: (token: string, networkId: string) =>
    request<NetworkGraph>(`/networks/${networkId}/graph`, token),

  getSimulationState: (token: string, networkId: string) =>
    request<SimulationState>(`/networks/${networkId}/simulation/state`, token),

  startSimulation: (token: string, networkId: string, payload: { scenario?: string; speed?: number; leak_link_id?: string | null }) =>
    request<SimulationState>(`/networks/${networkId}/simulation/start`, token, { method: "POST", body: JSON.stringify(payload) }),

  pauseSimulation: (token: string, networkId: string) =>
    request<SimulationState>(`/networks/${networkId}/simulation/pause`, token, { method: "POST" }),

  resumeSimulation: (token: string, networkId: string) =>
    request<SimulationState>(`/networks/${networkId}/simulation/resume`, token, { method: "POST" }),

  stopSimulation: (token: string, networkId: string) =>
    request<SimulationState>(`/networks/${networkId}/simulation/stop`, token, { method: "POST" }),

  resetSimulation: (token: string, networkId: string) =>
    request<SimulationState>(`/networks/${networkId}/simulation/reset`, token, { method: "POST" }),

  stepSimulation: (token: string, networkId: string) =>
    request<SimulationStepResponse>(`/networks/${networkId}/simulation/step`, token, { method: "POST" }),

  registerDevice: (
    token: string,
    payload: { device_id: string; name: string; zone_id: string; manufacturer?: string; model?: string; firmware_version?: string }
  ) => request<DeviceRegisterResult>("/devices/register", token, { method: "POST", body: JSON.stringify(payload) }, HARDWARE_API_BASE),

  revokeDevice: (token: string, deviceId: string) =>
    request<Device>(`/devices/${deviceId}/revoke`, token, { method: "POST" }, HARDWARE_API_BASE),

  testDeviceConnection: (token: string, deviceId: string) =>
    request<ConnectionTestResult>(`/devices/${deviceId}/test-connection`, token, { method: "POST" }, HARDWARE_API_BASE),

  health: (token: string) => request<HealthReport>("/health/full", token),

  // --- Phase 2 Auth & RBAC additions ---
  signup: (payload: {
    email: string;
    password: string;
    full_name: string;
    organization?: string;
    requested_role?: string;
    assigned_zone_id?: string;
  }) => request<UserOut>("/auth/signup", null, { method: "POST", body: JSON.stringify(payload) }),

  forgotPassword: (email: string) =>
    request<{ message: string; reset_token?: string }>("/auth/forgot-password", null, {
      method: "POST",
      body: JSON.stringify({ email }),
    }),

  resetPassword: (token: string, newPassword: string) =>
    request<{ detail: string }>("/auth/reset-password", null, {
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    }),

  logout: (token?: string) =>
    request<{ detail: string }>("/auth/logout", token ?? null, { method: "POST" }),

  listAdminUsers: (
    token: string,
    params?: { role?: string; status?: string; zone_id?: string }
  ) => {
    const q = new URLSearchParams();
    if (params?.role) q.append("role", params.role);
    if (params?.status) q.append("status", params.status);
    if (params?.zone_id) q.append("zone_id", params.zone_id);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return request<UserOut[]>(`/admin/users${qs}`, token);
  },

  updateUserStatus: (token: string, userId: string, status: "pending" | "active" | "suspended") =>
    request<UserOut>(`/admin/users/${userId}/status`, token, {
      method: "PUT",
      body: JSON.stringify({ status }),
    }),

  updateUserRole: (token: string, userId: string, role: string) =>
    request<UserOut>(`/admin/users/${userId}/role`, token, {
      method: "PUT",
      body: JSON.stringify({ role }),
    }),

  assignUserZone: (token: string, userId: string, assignedZoneId: string | null) =>
    request<UserOut>(`/admin/users/${userId}/assign-zone`, token, {
      method: "PUT",
      body: JSON.stringify({ assigned_zone_id: assignedZoneId }),
    }),

  // --- Phase 3 & 6 Hydraulic Digital Twin & Simulation ---
  listHydraulicNetworks: (token: string) =>
    request<HydraulicNetworkSummary[]>("/hydraulics/networks", token),

  getNetworkTopology: (token: string, networkId: string = "DMA-01") =>
    request<{ network_id: string; nodes: HydraulicNode[]; links: HydraulicLink[] }>(
      `/hydraulics/network/${networkId}`,
      token
    ),

  runHydraulicSimulation: (
    token: string,
    payload: {
      network_id?: string;
      leak_node?: string | null;
      leak_area?: number;
      duration_hours?: number;
      scenario?: "NORMAL" | "LEAK" | "PRESSURE_DROP" | "VALVE_CLOSED" | "PUMP_FAILURE";
    }
  ) =>
    request<HydraulicSimulationResult>("/hydraulics/simulate", token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  syncHydraulicTelemetry: (
    token: string,
    payload: {
      zone_id: string;
      leak_node?: string | null;
      leak_area?: number;
      duration_hours?: number;
      scenario?: "NORMAL" | "LEAK" | "PRESSURE_DROP" | "VALVE_CLOSED" | "PUMP_FAILURE";
    }
  ) =>
    request<{
      status: string;
      records_created: {
        water_readings_created: number;
        consumption_readings_created: number;
      };
      summary: Record<string, unknown>;
    }>("/hydraulics/sync-telemetry", token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // /hydraulics/export-inp requires an authenticated user. The previous
  // caller used window.open(url, "_blank") for this, which opens a bare
  // new tab with no Authorization header attached — that request hits
  // the backend unauthenticated and gets a 401, so the download silently
  // never worked. request<T>() can't be reused as-is here because it
  // always parses the response as JSON; an .INP file is plain text, and
  // res.json() would throw on it. This builds the same authenticated
  // fetch manually and hands the caller a Blob it can save.
  exportInp: async (
    token: string,
    params: { leak_node?: string | null; leak_area?: number }
  ): Promise<Blob> => {
    const qNode = params.leak_node ? `leak_node=${params.leak_node}&` : "";
    const res = await fetch(
      `${API_BASE}/hydraulics/export-inp?${qNode}leak_area=${params.leak_area ?? 0.0005}`,
      { headers: { Authorization: `Bearer ${token}` } }
    );
    if (!res.ok) {
      let detail = res.statusText;
      try {
        detail = (await res.json()).detail || detail;
      } catch {
        // non-JSON error body — fall back to statusText
      }
      throw new ApiError(res.status, detail);
    }
    return res.blob();
  },
};

export interface HydraulicNode {
  id: string;
  type: "reservoir" | "junction";
  x: number;
  y: number;
  z: number;
  elevation: number;
  base_demand_lpm: number;
  pressures_bar: number[];
  avg_pressure_bar: number;
  has_leak: boolean;
}

export interface NetworkSummary {
  id: string;
  zone_id: string;
  name: string;
  description: string | null;
  version: number;
  is_active: boolean;
}

export interface NetworkGraphNode {
  id: string;
  node_type: string;
  name: string;
  x: number;
  y: number;
  z: number;
  elevation_m: number | null;
  configuration: Record<string, unknown> | null;
  state: Record<string, unknown> | null;
}

export interface NetworkGraphLink {
  id: string;
  link_type: string;
  name: string;
  from_node_id: string;
  to_node_id: string;
  length_m: number | null;
  diameter_mm: number | null;
  material: string | null;
  configuration: Record<string, unknown> | null;
  state: Record<string, unknown> | null;
}

export interface SensorMapping {
  id: string;
  network_id: string;
  sensor_id: string;
  component_id: string | null;
  node_id: string | null;
  link_id: string | null;
  device_id: string | null;
  hardware_pin: string | null;
  measurement_type: string;
  unit: string;
}

export interface NetworkGraph {
  network: NetworkSummary;
  nodes: NetworkGraphNode[];
  links: NetworkGraphLink[];
  sensor_mappings: SensorMapping[];
}

export interface SimulationState {
  network_id: string;
  status: "STOPPED" | "RUNNING" | "PAUSED" | "COMPLETED";
  scenario: string;
  simulation_time: string | null;
  speed: number;
  started_at: string | null;
  last_step_at: string | null;
  leak_link_id: string | null;
}

export interface SimulationStepResponse {
  state: SimulationState;
  simulation: { scenario: string; links: { id: string; from_node_id: string; to_node_id: string; flow_lpm: number[]; status: string }[]; nodes: { id: string; pressure_bar: number[] }[] };
  telemetry: { water_readings: number; consumption_readings: number };
  nrw: { id?: string; nrw_percentage?: number; status?: string } | null;
  prediction: { id?: string; anomaly?: boolean; risk_score?: number; severity?: string; status?: string } | null;
  alert: { id: string; severity: string; message: string; status: string } | null;
}

export interface HydraulicLink {
  id: string;
  start: string;
  end: string;
  diameter_mm: number;
  length_m: number;
  flow_rates_lpm: number[];
  velocities_mps: number[];
  avg_flow_lpm: number;
  avg_velocity_mps: number;
}

export interface HydraulicSimulationResult {
  network_id: string;
  scenario: "NORMAL" | "LEAK" | "PRESSURE_DROP" | "VALVE_CLOSED" | "PUMP_FAILURE";
  duration_hours: number;
  timesteps_seconds: number[];
  leak_node: string | null;
  leak_area_m2: number;
  summary: {
    inflow_total_m3: number;
    authorized_consumption_m3: number;
    physical_loss_m3: number;
    nrw_percentage: number;
    min_system_pressure_bar: number;
    max_system_pressure_bar: number;
  };
  nodes: HydraulicNode[];
  links: HydraulicLink[];
}

export interface HydraulicNetworkSummary {
  id: string;
  name: string;
  reservoir: string;
  nodes_count: number;
  pipes_count: number;
  friction_model: string;
  diurnal_pattern: string;
}

export { ApiError };

