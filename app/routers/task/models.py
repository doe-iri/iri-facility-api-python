""" Task models for the IRI Facility API """
import enum
from pydantic import BaseModel, Field, computed_field

from ...request_context import get_url_prefix


class TaskSubmitResponse(BaseModel):
    """Response model for submitting a task"""
    task_id: str = Field(..., description="Identifier of the submitted task", examples=["task-123"])

    @computed_field(description="The list of past events in this incident")
    @property
    def task_uri(self) -> str:
        """Return the URI for this task."""
        return f"{get_url_prefix()}/task/{self.task_id}"


class TaskStatus(str, enum.Enum):
    """Represents the status of a task."""
    pending = "pending"
    active = "active"
    completed = "completed"
    failed = "failed"
    canceled = "canceled"


class TaskCommand(BaseModel):
    """Represents a command to be executed as part of a task."""
    router: str = Field(..., description="Router name the task comes from", examples=["filesystem"])
    command: str = Field(..., description="Command to execute", examples=["chmod"])
    args: dict = Field(..., description="Command arguments as key-value pairs", examples=[{"path": "/home/user/file", "mode": "755"}])


class Task(BaseModel):
    """Represents a task in the system."""
    id: str = Field(..., description="Unique identifier of the task", examples=["task-123"])
    status: TaskStatus = Field(default=TaskStatus.pending, description="Current status of the task", examples=["pending"])
    result: dict | None = Field(default=None, description="Result of the task execution, if available")
    command: TaskCommand|None = Field(default=None, description="Command associated with this task")
