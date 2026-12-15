from pydantic import Field
from ..types.base import IRIBaseModel


class User(IRIBaseModel):
    """A user of the facility"""

    id: str = Field(..., description="Unique identifier of the user.", examples=["user-123"])
    name: str = Field(..., description="Name of the user.", examples=["Jane Doe"])
    username: str | None = Field(default=None, description="Username of the user at the facility.", examples=["jdoe"])
    api_key: str = Field(..., description="API key associated with this user.", examples=["AKIAIOSFODNN7EXAMPLE"])
    client_ip: str|None = Field(default=None, description="IP address from which the user connects.", examples=["192.0.2.10"])
    # we could expose more fields here (eg. email) but it might be against policy