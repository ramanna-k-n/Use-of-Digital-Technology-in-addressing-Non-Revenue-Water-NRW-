import uuid
from pydantic import BaseModel, ConfigDict, Field, model_validator


class NetworkCreate(BaseModel):
    zone_id: uuid.UUID
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None


class NetworkOut(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    name: str
    description: str | None
    version: int
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class NodeCreate(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    node_type: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=255)
    x: float = 0
    y: float = 0
    z: float = 0
    elevation_m: float | None = None
    configuration: dict | None = None


class NodePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    x: float | None = None
    y: float | None = None
    z: float | None = None
    elevation_m: float | None = None
    configuration: dict | None = None
    state: dict | None = None


class NodeOut(NodeCreate):
    state: dict | None = None
    model_config = ConfigDict(from_attributes=True)


class LinkCreate(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    link_type: str = Field(default="pipe", min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=255)
    from_node_id: str
    to_node_id: str
    length_m: float | None = Field(default=None, ge=0)
    diameter_mm: float | None = Field(default=None, gt=0)
    material: str | None = Field(default=None, max_length=80)
    configuration: dict | None = None

    @model_validator(mode="after")
    def nodes_must_differ(self):
        if self.from_node_id == self.to_node_id:
            raise ValueError("A network link must connect two different nodes")
        return self


class LinkOut(LinkCreate):
    state: dict | None = None
    model_config = ConfigDict(from_attributes=True)


class SensorMappingCreate(BaseModel):
    sensor_id: uuid.UUID
    component_id: str | None = None
    node_id: str | None = None
    link_id: str | None = None
    device_id: uuid.UUID | None = None
    hardware_pin: str | None = Field(default=None, max_length=30)
    measurement_type: str = Field(min_length=1, max_length=40)
    unit: str = Field(min_length=1, max_length=20)


class SensorMappingOut(SensorMappingCreate):
    id: uuid.UUID
    network_id: uuid.UUID
    model_config = ConfigDict(from_attributes=True)


class NetworkGraphOut(BaseModel):
    network: NetworkOut
    nodes: list[NodeOut]
    links: list[LinkOut]
    sensor_mappings: list[SensorMappingOut]


class SimulationStateOut(BaseModel):
    network_id: uuid.UUID
    status: str
    scenario: str
    simulation_time: str | None
    speed: float
    started_at: str | None
    last_step_at: str | None
    leak_link_id: str | None


class SimulationStartIn(BaseModel):
    scenario: str = Field(default="NORMAL", min_length=1, max_length=40)
    speed: float = Field(default=1.0, gt=0, le=10)
    leak_link_id: str | None = None
