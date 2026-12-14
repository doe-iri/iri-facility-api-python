"""Models for account-related API endpoints, including users, projects, and allocations."""
import datetime

from pydantic import Field, computed_field, field_validator, model_validator

from ...request_context import get_url_prefix
from ...types.base import IRIBaseModel
from ...types.hal import (
    IRI_CURIE,
    PROFILE_ACCOUNT_CAPABILITY,
    PROFILE_ACCOUNT_PROJECT,
    PROFILE_ACCOUNT_PROJECT_ALLOCATION,
    PROFILE_ACCOUNT_USER_ALLOCATION,
    build_hal_link,
)

# AllocationUnit is re-exported: adapters import it as account.models.AllocationUnit.
from ...types.scalars import AllocationUnit, AllocationUnitValue  # noqa: F401  # pylint: disable=unused-import


class Project(IRIBaseModel):
    """A project and its users at a facility"""

    id: str = Field(..., description="Unique identifier of the project.", examples=["proj-abc123"])
    name: str = Field(..., description="Human-readable name of the project.", examples=["Climate Simulation"])
    description: str = Field(..., description="Detailed description of the project.", examples=["Research project studying atmospheric dynamics."])
    user_ids: list[str] = Field(..., description="List of user identifiers participating in the project.", examples=[["user-123", "user-456"]])

    @field_validator("last_modified", mode="before")
    @classmethod
    def _norm_dt_field(cls, v):
        return cls.normalize_dt(v)

    last_modified: datetime.datetime = Field(..., description="Timestamp of the last modification of the project.", examples=["2026-02-21T14:30:00Z"])

    @computed_field(description="URI to this project resource")
    @property
    def self_uri(self) -> str:
        """Return the URI for this project resource."""
        return f"{get_url_prefix()}/account/projects/{self.id}"

    @computed_field(description="HAL hypermedia links for this project.")
    @property
    def _links(self) -> dict:
        return {
            "self": build_hal_link(self.self_uri, profile=PROFILE_ACCOUNT_PROJECT),
            "curies": [IRI_CURIE],
        }


class AllocationEntry(IRIBaseModel):
    """Base class for allocations."""

    allocation: float = Field(..., description="Total allocation amount granted.", examples=[100000.0])  # how much this allocation can spend
    usage: float = Field(..., description="Amount of allocation consumed.", examples=[52342.5])  # how much this allocation has spent
    unit: AllocationUnitValue = Field(..., description="DOE IRI URN for the allocation unit.")


class AllocationPeriod(IRIBaseModel):
    """Optional validity window shared by project and user allocations."""

    start: datetime.datetime | None = Field(
        default=None,
        description="Time at which the allocation becomes valid. Omitted when the facility does not report a start time.",
        examples=["2026-01-01T00:00:00Z"],
    )
    end: datetime.datetime | None = Field(
        default=None,
        description="Time at which the allocation stops being valid. Omitted when the facility does not report an end time. When both start and end are present, end is not earlier than start.",
        examples=["2026-12-31T23:59:59Z"],
    )

    @field_validator("start", "end", mode="before")
    @classmethod
    def _norm_period_dt(cls, v):
        return cls.normalize_dt(v)

    @model_validator(mode="after")
    def _check_period_order(self):
        if self.start is not None and self.end is not None and self.end < self.start:
            raise ValueError("allocation end must not be earlier than start")
        return self


class ProjectAllocation(AllocationPeriod):
    """
    A project's allocation for a capability. (aka. repo)
    This allocation is a piece of the total allocation for the capability. (eg. 5% of the total node hours of Perlmutter GPU nodes)
    A project would at least have a storage and job repos, maybe more than 1 of each.
    """

    # how much this allocation can spend
    id: str = Field(..., description="Unique identifier of the project allocation.", examples=["alloc-001"])
    project_id: str = Field(exclude=True, description="Internal identifier of the associated project.")
    capability_id: str = Field(exclude=True, description="Internal identifier of the associated capability.")
    entries: list[AllocationEntry] = Field(..., description="Allocation entries describing usage and limits.")

    @computed_field(description="URI of the associated project resource")
    @property
    def project_uri(self) -> str:
        """Return the URI for the associated project resource."""
        return f"{get_url_prefix()}/account/projects/{self.project_id}"

    @computed_field(description="URI of the associated capability resource")
    @property
    def capability_uri(self) -> str:
        """Return the URI for the associated capability."""
        return f"{get_url_prefix()}/account/capabilities/{self.capability_id}"

    @computed_field(description="HAL hypermedia links for this project allocation.")
    @property
    def _links(self) -> dict:
        self_href = f"{get_url_prefix()}/account/projects/{self.project_id}/project_allocations/{self.id}"
        return {
            "self": build_hal_link(self_href, profile=PROFILE_ACCOUNT_PROJECT_ALLOCATION),
            "curies": [IRI_CURIE],
            "iri:has-project": build_hal_link(self.project_uri, profile=PROFILE_ACCOUNT_PROJECT),
            "iri:has-capability": build_hal_link(self.capability_uri, profile=PROFILE_ACCOUNT_CAPABILITY),
        }


class WhoAmI(IRIBaseModel):
    """The authenticated caller's username"""

    username: str = Field(..., description="Unique identifier of the authenticated user.", examples=["user-123"])


class UserAllocation(AllocationPeriod):
    """
    A user's allcation in a project.
    This allocation is a piece of the project's allocation.
    """

    id: str = Field(..., description="Unique identifier of the user allocation.", examples=["user-alloc-42"])
    project_id: str = Field(exclude=True, description="Internal identifier of the associated project.")
    project_allocation_id: str = Field(exclude=True, description="Internal identifier of the associated project allocation.")
    user_id: str = Field(..., description="Identifier of the user receiving this allocation.", examples=["user-123"])
    entries: list[AllocationEntry] = Field(..., description="Allocation entries describing usage and limits.")

    @computed_field(description="URI of the associated project allocation")
    @property
    def project_allocation_uri(self) -> str:
        """Return the URI for the associated project allocation."""
        return f"{get_url_prefix()}/account/projects/{self.project_id}/project_allocations/{self.project_allocation_id}"

    @computed_field(description="HAL hypermedia links for this user allocation.")
    @property
    def _links(self) -> dict:
        self_href = f"{self.project_allocation_uri}/user_allocations/{self.id}"
        return {
            "self": build_hal_link(self_href, profile=PROFILE_ACCOUNT_USER_ALLOCATION),
            "curies": [IRI_CURIE],
            "iri:has-project-allocation": build_hal_link(
                self.project_allocation_uri,
                profile=PROFILE_ACCOUNT_PROJECT_ALLOCATION,
            ),
        }
