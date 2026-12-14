"""Models for compute router, including job specifications, job status, and related data structures."""
from enum import Enum

from pydantic import ConfigDict, Field, StrictBool, computed_field

from ...request_context import get_url_prefix
from ...types.base import IRIBaseModel
from ...types.hal import IRI_CURIE, PROFILE_COMPUTE_JOB, SERVICE_DESC_MEDIA_TYPE, ComputeOperation, build_hal_link


class ResourceSpec(IRIBaseModel):
    """
    Specification of computational resources required for a job.
    """

    node_count: int|None = Field(default=None, ge=1, description="Number of compute nodes to allocate", examples=[2])
    process_count: int|None = Field(default=None, ge=1, description="Total number of processes to launch", examples=[64])
    processes_per_node: int|None = Field(default=None, ge=1, description="Number of processes to launch per node", examples=[32])
    cpu_cores_per_process: int|None = Field(default=None, ge=1, description="Number of CPU cores to allocate per process", examples=[2])
    gpu_cores_per_process: int|None = Field(default=None, ge=1, description="Number of GPU cores to allocate per process", examples=[1])
    exclusive_node_use: StrictBool = Field(default=True, description="Whether to request exclusive use of allocated nodes", examples=[True])
    memory: int|None = Field(default=None, ge=1, description="Amount of memory to allocate in bytes", examples=[17179869184])


class JobAttributes(IRIBaseModel):
    """
    Additional attributes and scheduling parameters for a job.
    """

    duration: int|None = Field(default=None, description="Duration in seconds", ge=1, examples=[30, 60, 120])
    queue_name: str|None = Field(default=None, min_length=1, description="Name of the queue or partition to submit the job to", examples=["debug"])
    account: str|None = Field(
        default=None,
        min_length=1,
        description="Account or project to charge for resource usage.",
        examples=["proj123"],
    )
    reservation_id: str|None = Field(default=None, min_length=1, description="ID of a reservation to use for the job", examples=["resv-42"])
    custom_attributes: dict[str, str] = Field(default_factory=dict, description="Custom scheduler-specific attributes as key-value pairs", examples=[{"constraint": "gpu"}])


class VolumeMount(IRIBaseModel):
    """
    Represents a volume mount for a container.
    """

    source: str = Field(min_length=1, description="The source path on the host system to mount", examples=["/data/project"])
    target: str = Field(min_length=1, description="The target path inside the container where the volume will be mounted", examples=["/mnt/data"])
    read_only: StrictBool = Field(default=True, description="Whether the mount should be read-only", examples=[True])


class Container(IRIBaseModel):
    """
    Represents a container specification for job execution.

    Implementation notes: The value of gpu_cores_per_process in ResourceSpec should be used to determine
    if the container should be run with GPU support. Likewise, the value of launcher in JobSpec should be used
    to determine if the container should be run with MPI support. The container should by default. be run with
    host networking.
    """

    image: str = Field(min_length=1, description="The container image to use (e.g., 'docker.io/library/ubuntu:latest')", examples=["docker.io/library/ubuntu:latest"])
    volume_mounts: list[VolumeMount] = Field(default_factory=list, description="List of volume mounts for the container")


class JobSpec(IRIBaseModel):
    """
    Specification for a job.
    """

    model_config = ConfigDict(extra="forbid")
    executable: str|None = Field(default=None,
                                 min_length=1,
                                 description="Path to the executable to run. If container is specified, this will be used as the entrypoint to the container.",
                                 examples=["/usr/bin/python"])
    container: Container|None = Field(default=None, description="Container specification for containerized execution")
    arguments: list[str] = Field(default_factory=list, description="Command-line arguments to pass to the executable or container", examples=[["-n", "100"]])
    directory: str|None = Field(default=None, min_length=1, description="Working directory for the job", examples=["/home/user/work"])
    name: str|None = Field(default=None, min_length=1, description="Name of the job", examples=["my-job"])
    inherit_environment: StrictBool = Field(default=True, description="Whether to inherit the environment variables from the submission environment", examples=[True])
    environment: dict[str, str] = Field(default_factory=dict,
                                        description="Environment variables to set for the job. If container is specified, these will be set inside the container.",
                                        examples=[{"OMP_NUM_THREADS": "4"}])
    stdin_path: str|None = Field(default=None, min_length=1, description="Path to file to use as standard input", examples=["/home/user/input.txt"])
    stdout_path: str|None = Field(default=None, min_length=1, description="Path to file to write standard output", examples=["/home/user/output.txt"])
    stderr_path: str|None = Field(default=None, min_length=1, description="Path to file to write standard error", examples=["/home/user/error.txt"])
    resources: ResourceSpec|None = Field(default=None, description="Resource requirements for the job")
    attributes: JobAttributes|None = Field(
        default=None,
        description="Additional job attributes such as duration, queue, and account.",
    )
    pre_launch: str|None = Field(default=None, min_length=1, description="Script or commands to run before launching the job", examples=["module load cuda"])
    post_launch: str|None = Field(default=None, min_length=1, description="Script or commands to run after the job completes", examples=["echo done"])
    launcher: str|None = Field(default=None, min_length=1, description="Job launcher to use (e.g., 'mpirun', 'srun')", examples=["srun"])


class JobState(str, Enum):
    """
    from: https://exaworks.org/psij-python/docs/v/0.9.11/_modules/psij/job_state.html#JobState

    An enumeration holding the possible job states.

    The possible states are: `NEW`, `QUEUED`, `ACTIVE`, `COMPLETED`, `FAILED`, and `CANCELED`.
    """

    NEW = "new"
    """
    This is the state of a job immediately after the :class:`~psij.Job` object is created and
    before being submitted to a :class:`~psij.JobExecutor`.
    """
    QUEUED = "queued"
    """
    This is the state of the job after being accepted by a backend for execution, but before the
    execution of the job begins.
    """
    HELD = "held"
    """
    This is the state of a job that is queued but ineligible to run.
    """
    ACTIVE = "active"
    """This state represents an actively running job."""
    COMPLETED = "completed"
    """
    This state represents a job that has completed *successfully* (i.e., with a zero exit code).
    In other words, a job with the executable set to `/bin/false` cannot enter this state.
    """
    FAILED = "failed"
    """
    Represents a job that has either completed unsuccessfully (with a non-zero exit code) or a job
    whose handling and/or execution by the backend has failed in some way.
    """
    CANCELED = "canceled"
    """Represents a job that was canceled by a call to :func:`~psij.Job.cancel()`."""


class JobStatus(IRIBaseModel):
    """Represents the status of a job."""
    state: JobState = Field(..., description="Current state of the job", examples=["queued"])
    time: float|None = Field(default=None, description="Timestamp associated with the status (seconds since epoch)", examples=[1708531200.0])
    message: str|None = Field(default=None, description="Human-readable status message", examples=["Job is waiting in queue"])
    exit_code: int|None = Field(default=None, description="Process exit code if the job has finished", examples=[0])
    meta_data: dict[str, object]|None = Field(default=None, description="Backend-specific metadata associated with the job status")


class Job(IRIBaseModel):
    """Represents a job in the system."""
    id: str = Field(..., description="Unique identifier of the job", examples=["job-12345"])
    resource_id: str|None = Field(
        default=None,
        exclude=True,
        description="Internal identifier of the compute Resource that owns this Job.",
    )
    compute_operations: list[ComputeOperation] = Field(
        default_factory=list,
        exclude=True,
        description="Internal operation declaration inherited from the compute Resource.",
    )
    status: JobStatus|None = Field(default=None, description="Current status of the job")
    job_spec: JobSpec|None = Field(default=None, description="Specification used to create the job")

    @computed_field(description="HAL hypermedia links for this Job")
    @property
    def _links(self) -> dict:
        if self.resource_id is None:
            return {}

        status_href = f"{get_url_prefix()}/compute/status/{self.resource_id}/{self.id}"
        links = {
            "self": build_hal_link(status_href, profile=PROFILE_COMPUTE_JOB),
            "curies": [IRI_CURIE],
            "service-desc": build_hal_link(
                f"{get_url_prefix()}/openapi.json",
                media_type=SERVICE_DESC_MEDIA_TYPE,
            ),
        }
        operation_hrefs = {
            ComputeOperation.get_job: status_href,
            ComputeOperation.update_job: f"{get_url_prefix()}/compute/job/{self.resource_id}/{self.id}",
            ComputeOperation.cancel_job: f"{get_url_prefix()}/compute/cancel/{self.resource_id}/{self.id}",
        }
        for operation, href in operation_hrefs.items():
            if operation in self.compute_operations:
                links[f"iri:{operation.value}"] = build_hal_link(href, media_type=None)
        return links
