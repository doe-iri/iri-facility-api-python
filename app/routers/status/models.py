"""Models for the status API."""
import datetime
import enum

from pydantic import Field, computed_field, field_validator, model_validator

from ...apilogger import get_stream_logger
from ...request_context import get_url_prefix
from ...types.base import NamedObject
from ...types.hal import (
    PROFILE_ACCOUNT_CAPABILITY,
    PROFILE_FACILITY_SITE,
    PROFILE_STATUS_EVENT,
    PROFILE_STATUS_INCIDENT,
    PROFILE_STATUS_RESOURCE,
    RELATION_METADATA,
    SERVICE_DESC_MEDIA_TYPE,
    ComputeOperation,
    build_hal_link,
)

# ResourceType is re-exported: status.py and adapters use status.models.ResourceType.
from ...types.scalars import ResourceType, ResourceTypeValue, urn_has_complete_prefix, validate_doe_iri_urn  # noqa: F401  # pylint: disable=unused-import

LOGGER = get_stream_logger(__name__)

# RFC: Migrating Resource.supported_endpoints to HAL Operation Affordances (Section 3.2).
# (filesystem router path segment, registered relation name) -- see registry/rels/README.md.
# The path segment is the real OpenAPI path/operationId spelling (unchanged); the relation
# name is the registered `iri:*` name, which is not always the same string.
_FILESYSTEM_OPERATIONS = (
    ("chmod", "change-file-mode"),
    ("chown", "change-file-owner"),
    ("file", "identify-file"),
    ("stat", "stat-file"),
    ("mkdir", "create-directory"),
    ("symlink", "create-symlink"),
    ("ls", "list-directory"),
    ("head", "read-file-head"),
    ("view", "view-file"),
    ("tail", "read-file-tail"),
    ("checksum", "checksum-file"),
    ("rm", "remove-path"),
    ("compress", "compress-paths"),
    ("extract", "extract-archive"),
    ("mv", "move-path"),
    ("cp", "copy-path"),
    ("download", "download-file"),
)


class Status(enum.Enum):
    """Represents the status of a resource."""
    up = "up"
    down = "down"
    degraded = "degraded"
    unknown = "unknown"


class Endpoint(str, enum.Enum):
    """Router endpoint a resource supports (used internally to route compute/filesystem requests)."""
    compute = "compute"
    filesystem = "filesystem"


class StorageOperation(str, enum.Enum):
    """Storage-discovery operation an adapter implements for a Resource (internal, never serialized).

    RFC Resource Operation Affordances: these relations have no legacy
    `supported_endpoints` category (section 3.3), and resource_type alone MUST NOT
    imply support (section 4), so adapters declare them explicitly. The declaration is
    not checked against resource_type, so facility-defined types need no core change.
    """
    resolve_storage_locations = "resolve-storage-locations"
    get_storage_access_endpoints = "get-storage-access-endpoints"


# Storage router path segment for each storage-discovery relation.
_STORAGE_OPERATION_PATHS = {
    StorageOperation.resolve_storage_locations: "locations",
    StorageOperation.get_storage_access_endpoints: "access-endpoints",
}


class StreamingOperation(str, enum.Enum):
    """Streaming reservation operation an adapter implements for a Resource (internal, never serialized).

    Declared explicitly for the same reason as StorageOperation (rfc-streaming-data-transport.md section 9).
    Both relations target the same collection URI.
    """
    create_stream_reservation = "create-stream-reservation"
    query_stream_reservations = "query-stream-reservations"

    
# Compute router path segment and job-id templating for each operation relation.
_COMPUTE_OPERATION_PATHS = {
    ComputeOperation.submit_job: ("job", False),
    ComputeOperation.update_job: ("job", True),
    ComputeOperation.get_job: ("status", True),
    ComputeOperation.query_jobs: ("status", False),
    ComputeOperation.cancel_job: ("cancel", True),
}


class Resource(NamedObject):
    """Represents a resource in the system."""
    def _self_path(self) -> str:
        """Return the API path for this resource."""
        return f"/status/resources/{self.id}"

    site_id: str = Field(..., description="The site identifier this resource is located at", exclude=True, examples=["site-1"])
    capability_ids: list[str] = Field(default_factory=list, exclude=True)
    group: str|None = Field(default=None, description="Logical grouping of the resource", examples=["frontend"])
    current_status: Status|None = Field(default=None, description="The current status comes from the status of the last event for this resource", examples=["up"])
    resource_type: ResourceTypeValue = Field(..., description="DOE IRI URN for the resource type")
    supported_endpoints: list[Endpoint] = Field(default_factory=list, description="a list of endpoints where this resource can be used")
    compute_operations: list[ComputeOperation] = Field(
        default_factory=list,
        exclude=True,
        description="Compute operations the adapter implements for this Resource and may advertise as iri:* HAL links.",
    )
    storage_operations: list[StorageOperation] = Field(
        default_factory=list,
        exclude=True,
        description="Storage-discovery operations the adapter implements for this Resource; each is advertised as its iri:* HAL link.",
    )
    streaming_operations: list[StreamingOperation] = Field(
        default_factory=list,
        exclude=True,
        description="Streaming reservation operations the adapter implements for this Resource; each is advertised as its iri:* HAL link.",
    )
    related_resource_ids: dict[str, list[str]] = Field(
        default_factory=dict,
        exclude=True,
        description="Resource-to-Resource relation targets, keyed by registered relation name (e.g. 'has-mount', 'mounted-on'). See app.types.hal.RELATION_METADATA for the registered set.",
    )

    @model_validator(mode="after")
    def _validate_related_resource_ids(self):
        for relation, target_ids in self.related_resource_ids.items():
            spec = RELATION_METADATA.get(relation)
            if spec is None:
                raise ValueError(
                    f"related_resource_ids: '{relation}' is not a registered Resource-to-Resource relation "
                    f"(see app.types.hal.RELATION_METADATA)"
                )
            if spec.cardinality == "one" and len(target_ids) > 1:
                raise ValueError(
                    f"related_resource_ids: relation '{relation}' has cardinality 'one' but got "
                    f"{len(target_ids)} targets: {target_ids}"
                )
            if spec.source_type is None:
                continue
            source_types = spec.source_type if isinstance(spec.source_type, tuple) else (spec.source_type,)
            if not any(urn_has_complete_prefix(t, self.resource_type) for t in source_types):
                LOGGER.warning(
                    "Resource %s declares relation 'iri:%s', whose registered source type is %s, "
                    "but resource_type is %s (allowed: a producer MAY report a broader parent type "
                    "per status/resource.md section 5.3)",
                    self.id, relation, source_types, self.resource_type,
                )
        return self

    @computed_field(description="URI of the site where this resource is located")
    @property
    def site_uri(self) -> str:
        """Return the site URI for this resource."""
        return f"{get_url_prefix()}/facility/sites/{self.site_id}"

    @computed_field(description="The list of capabilities in this resource")
    @property
    def capability_uris(self) -> list[str]:
        """Return the list of capability URIs for this resource."""
        return [f"{get_url_prefix()}/account/capabilities/{e}" for e in self.capability_ids]

    def _link_profile(self) -> str | None:
        return PROFILE_STATUS_RESOURCE

    def _extra_links(self) -> dict:
        links: dict = {
            "iri:located-at": build_hal_link(self.site_uri, profile=PROFILE_FACILITY_SITE),
        }
        if self.capability_ids:
            links["iri:has-capability"] = [
                build_hal_link(uri, profile=PROFILE_ACCOUNT_CAPABILITY) for uri in self.capability_uris
            ]
        advertises_operations = False
        if self.resource_type == ResourceType.compute_system and "compute" in self.supported_endpoints:
            compute_base = f"{get_url_prefix()}/compute"
            for operation, (path, job_templated) in _COMPUTE_OPERATION_PATHS.items():
                if operation not in self.compute_operations:
                    continue
                href = f"{compute_base}/{path}/{self.id}"
                if job_templated:
                    href += "/{job_id}"
                links[f"iri:{operation.value}"] = build_hal_link(
                    href,
                    media_type=None,
                    templated=job_templated,
                )
                advertises_operations = True
        if "filesystem" in self.supported_endpoints:
            fs_base = f"{get_url_prefix()}/filesystem"
            for op, relation in _FILESYSTEM_OPERATIONS:
                links[f"iri:{relation}"] = build_hal_link(f"{fs_base}/{op}/{self.id}", media_type=None)
            links["iri:upload-file"] = build_hal_link(f"{fs_base}/upload/{self.id}{{?path}}", media_type=None, templated=True)
            advertises_operations = True
        for operation, path in _STORAGE_OPERATION_PATHS.items():
            if operation in self.storage_operations:
                links[f"iri:{operation.value}"] = build_hal_link(f"{get_url_prefix()}/storage/{path}/{self.id}", media_type=None)
                advertises_operations = True
        for operation in self.streaming_operations:
            links[f"iri:{operation.value}"] = build_hal_link(f"{get_url_prefix()}/streaming/{self.id}/reservations", media_type=None)
            advertises_operations = True
        if advertises_operations:
            links["service-desc"] = build_hal_link(f"{get_url_prefix()}/openapi.json", media_type=SERVICE_DESC_MEDIA_TYPE)
        for relation, target_ids in self.related_resource_ids.items():
            if not target_ids:
                continue
            spec = RELATION_METADATA[relation]  # validated in _validate_related_resource_ids
            targets = [
                build_hal_link(f"{get_url_prefix()}/status/resources/{target_id}", profile=spec.target_profile)
                for target_id in target_ids
            ]
            links[f"iri:{relation}"] = targets[0] if spec.cardinality == "one" else targets
        return links

    @classmethod
    def find(cls, items, name=None, description=None, modified_since=None, group=None, resource_type=None, current_status=None, capability=None, site_id=None) -> list:
        items = super().find(items, name=name, description=description, modified_since=modified_since)
        if group:
            items = [item for item in items if item.group == group]
        if resource_type:
            # resource_type may be a ResourceType enum (which is a str subclass) or a raw URN string.
            # Do not call str() on a str(Enum) — it returns the repr, not the value.
            rt_urn = validate_doe_iri_urn(resource_type.value if hasattr(resource_type, "value") else resource_type)
            items = [item for item in items if urn_has_complete_prefix(rt_urn, item.resource_type)]
        if current_status:
            items = [item for item in items if item.current_status == current_status]
        if capability:
            items = [item for item in items if any(cap_id in item.capability_ids for cap_id in capability)]
        if site_id:
            items = [item for item in items if item.site_id == site_id]
        return items


class Event(NamedObject):
    """Represents an event that occurred to a resource, which may be part of an incident."""
    def _self_path(self) -> str:
        """Return the API path for this event."""
        return f"/status/events/{self.id}"

    @field_validator("occurred_at", mode="before")
    @classmethod
    def _norm_dt_field(cls, v):
        return cls.normalize_dt(v)

    occurred_at: datetime.datetime = Field(..., description="Timestamp when the event occurred", examples=["2026-02-21T12:00:00Z"])
    status: Status = Field(..., description="Status of the resource at the time of the event", examples=["down"])
    resource_id: str = Field(..., exclude=True, description="Identifier of the affected resource", examples=["res-1"])
    incident_id: str|None = Field(default=None, exclude=True, description="Identifier of the related incident", examples=["inc-1"])

    @computed_field(description="The resource belonging to this event")
    @property
    def resource_uri(self) -> str:
        """Return the resource URI for this event."""
        return f"{get_url_prefix()}/status/resources/{self.resource_id}"

    @computed_field(description="The event's incident")
    @property
    def incident_uri(self) -> str | None:
        """Return the incident URI for this event."""
        return f"{get_url_prefix()}/status/incidents/{self.incident_id}" if self.incident_id else None

    def _link_profile(self) -> str | None:
        return PROFILE_STATUS_EVENT

    def _extra_links(self) -> dict:
        links: dict = {"iri:impacts": build_hal_link(self.resource_uri, profile=PROFILE_STATUS_RESOURCE)}
        if self.incident_uri:
            links["iri:generated-by"] = build_hal_link(self.incident_uri, profile=PROFILE_STATUS_INCIDENT)
        return links

    @classmethod
    def find(cls, items, incident_id=None, name=None, description=None, modified_since=None, resource_id=None, status=None, from_=None, to=None, time_=None) -> list:
        items = super().find(items, name=name, description=description, modified_since=modified_since)

        if incident_id:
            items = [e for e in items if e.incident_id == incident_id]
        if resource_id:
            items = [e for e in items if e.resource_id == resource_id]
        if status:
            if isinstance(status, str):
                status = Status(status)
            items = [e for e in items if e.status == status]

        from_ = cls.normalize_dt(from_) if from_ else None
        to = cls.normalize_dt(to) if to else None
        time_ = cls.normalize_dt(time_) if time_ else None

        if from_:
            items = [e for e in items if e.occurred_at >= from_]
        if to:
            items = [e for e in items if e.occurred_at < to]
        if time_:
            items = [e for e in items if e.occurred_at == time_]
        return items


class IncidentType(enum.Enum):
    """Represents the type of an incident."""
    planned = "planned"
    unplanned = "unplanned"
    reservation = "reservation"


class Resolution(enum.Enum):
    """Represents the resolution status of an incident."""
    unresolved = "unresolved"
    cancelled = "cancelled"
    completed = "completed"
    extended = "extended"
    pending = "pending"


class Incident(NamedObject):
    """Represents an incident that may impact one or more resources."""
    def _self_path(self) -> str:
        """Return the API path for this incident."""
        return f"/status/incidents/{self.id}"

    @field_validator("start", "end", mode="before")
    @classmethod
    def _norm_dt_field(cls, v):
        return cls.normalize_dt(v)

    status: Status = Field(..., description="Current status of the incident", examples=["degraded"])
    resource_ids: list[str] = Field(default_factory=list, exclude=True)
    event_ids: list[str] = Field(default_factory=list, exclude=True)
    start: datetime.datetime = Field(..., description="Incident start time", examples=["2026-02-21T12:00:00Z"])
    end: datetime.datetime|None = Field(default=None, description="Incident end time", examples=["2026-02-21T14:00:00Z"])
    type: IncidentType = Field(..., description="Type of incident", examples=["planned"])
    resolution: Resolution = Field(..., description="Resolution status of the incident", examples=["pending"])

    @computed_field(description="The list of past events in this incident")
    @property
    def event_uris(self) -> list[str]:
        """Return the list of event URIs for this incident."""
        return [f"{get_url_prefix()}/status/events/{e}" for e in self.event_ids]

    @computed_field(description="The list of resources that may be impacted by this incident")
    @property
    def resource_uris(self) -> list[str]:
        """Return the list of resource URIs for this incident."""
        return [f"{get_url_prefix()}/status/resources/{r}" for r in self.resource_ids]

    def _link_profile(self) -> str | None:
        return PROFILE_STATUS_INCIDENT

    def _extra_links(self) -> dict:
        links: dict = {}
        if self.event_ids:
            links["iri:has-event"] = [build_hal_link(uri, profile=PROFILE_STATUS_EVENT) for uri in self.event_uris]
        if self.resource_ids:
            links["iri:may-impact"] = [build_hal_link(uri, profile=PROFILE_STATUS_RESOURCE) for uri in self.resource_uris]
        return links

    @classmethod
    def find(cls, items, name=None, description=None, modified_since=None, status=None, type_=None, from_=None, to=None, time_=None, resource_id=None, resolution=None) -> list:
        items = super().find(items, name=name, description=description, modified_since=modified_since)

        if resource_id:
            items = [e for e in items if resource_id in e.resource_ids]
        if status:
            items = [e for e in items if e.status == status]
        if type_:
            items = [e for e in items if e.type == type_]
        if resolution:
            items = [e for e in items if e.resolution == resolution]

        from_ = cls.normalize_dt(from_) if from_ else None
        to = cls.normalize_dt(to) if to else None
        time_ = cls.normalize_dt(time_) if time_ else None

        if from_:
            items = [e for e in items if e.start >= from_]
        if to:
            items = [e for e in items if e.end and e.end < to]

        if time_:
            items = [e for e in items if e.start <= time_ and (e.end is None or e.end > time_)]
        return items
