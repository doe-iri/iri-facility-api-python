"""Facility-related models."""
from pydantic import Field, HttpUrl, computed_field

from ...request_context import get_url_prefix
from ...types.base import NamedObject
from ...types.hal import PROFILE_FACILITY, PROFILE_FACILITY_SITE, PROFILE_STATUS_RESOURCE, build_hal_link


class Site(NamedObject):
    """A physical site that hosts resources and is part of a facility."""
    def _self_path(self) -> str:
        return f"/facility/sites/{self.id}"

    short_name: str|None = Field(default=None, description="Common or short name of the Site.", examples=["DOE Site"])
    operating_organization: str|None = Field(..., description="Organization operating the Site.", examples=["Department of Energy Facility"])
    country_name: str|None = Field(default=None, description="Country name of the Location.", examples=["United States"])
    locality_name: str|None = Field(default=None, description="City or locality name of the Location.", examples=["Science City"])
    state_or_province_name: str|None = Field(default=None, description="State or province name of the Location.", examples=["US State"])
    street_address: str|None = Field(default=None, description="Street address of the Location.", examples=["1 Science Pkwy"])
    unlocode: str|None = Field(default=None, description="United Nations trade and transport location code.", examples=["US000"])
    altitude: float|None = Field(default=None, description="Altitude of the Location.", examples=[1.0])
    latitude: float|None = Field(default=None, description="Latitude of the Location.", examples=[10.0])
    longitude: float|None = Field(default=None, description="Longitude of the Location.", examples=[-100.0])
    resource_ids: list[str] = Field(default_factory=list, exclude=True)

    @computed_field(description="URIs of Resources hosted at this Site.")
    @property
    def resource_uris(self) -> list[str]:
        """Return the list of resource URIs for this site."""
        return [f"{get_url_prefix()}/status/resources/{resource_id}" for resource_id in self.resource_ids]

    def _link_profile(self) -> str | None:
        return PROFILE_FACILITY_SITE

    def _extra_links(self) -> dict:
        if not self.resource_ids:
            return {}
        return {"iri:has-resource": [build_hal_link(uri, profile=PROFILE_STATUS_RESOURCE) for uri in self.resource_uris]}

    @classmethod
    def find(cls, items, name=None, description=None, modified_since=None, short_name=None, country_name=None):
        """Find Locations matching the given criteria."""
        items = super().find(items, name=name, description=description, modified_since=modified_since)
        if short_name:
            items = [item for item in items if item.short_name == short_name]
        if country_name:
            items = [item for item in items if item.country_name == country_name]
        return items


class Facility(NamedObject):
    """ Facility representation, including associated Sites."""
    def _self_path(self) -> str:
        return "/facility"

    short_name: str|None = Field(default=None, description="Common or short name of the Facility.", examples=["DOE Facility"])
    organization_name: str|None = Field(default=None, description="Operating organization's name.", examples=["Department of Energy Facility"])
    support_uri: HttpUrl|None = Field(default=None, description="Link to facility support portal.", examples=["https://support.example-facility.org"])
    site_ids: list[str] = Field(default_factory=list, exclude=True)

    @computed_field(description="URIs of associated Sites.")
    @property
    def site_uris(self) -> list[str]:
        """Return the list of site URIs for this facility."""
        return [f"{get_url_prefix()}/facility/sites/{site_id}" for site_id in self.site_ids]

    def _link_profile(self) -> str | None:
        return PROFILE_FACILITY

    def _extra_links(self) -> dict:
        links: dict = {}
        if self.site_ids:
            links["iri:has-site"] = [build_hal_link(uri, profile=PROFILE_FACILITY_SITE) for uri in self.site_uris]
        if self.support_uri:
            # rfc-hal-links.md: support_uri maps to the standard `help` relation; the
            # target is a support portal, not a HAL document, so no media type is claimed.
            links["help"] = build_hal_link(str(self.support_uri), media_type=None)
        return links
