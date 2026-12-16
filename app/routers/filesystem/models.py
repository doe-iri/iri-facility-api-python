"""Filesystem-related models."""
# Copied from: https://github.com/eth-cscs/firecrest-v2/blob/master/src/firecrest/filesystem/ops/models.py
#
# Copyright (c) 2025, ETH Zurich. All rights reserved.
#
# Please, refer to the LICENSE file in the root directory.
# SPDX-License-Identifier: BSD-3-Clause

import os
from enum import Enum
from pydantic import Field, AliasChoices, BaseModel

from ...types.scalars import CompressionType, CompressionTypeValue


def to_int(name, default_value):
    try:
        return int(os.environ.get(name) or default_value)
    except:
        return default_value


# Defined here, not in facility_adapter (which imports this module), so request models can declare it.
OPS_SIZE_LIMIT = to_int("OPS_SIZE_LIMIT", 5 * 1024 * 1024)

# The head/tail handlers require exactly one of `bytes` or `lines`; declare that in the schema too.
EXACTLY_ONE_OF_BYTES_OR_LINES = [
    {"required": ["bytes"], "properties": {"bytes": {"type": "integer"}}},
    {"required": ["lines"], "properties": {"lines": {"type": "integer"}}},
]


# Octal permission bits, 3 or 4 digits (e.g. "600", "0750", "2775").
MODE_PATTERN = r"^[0-7]{3,4}$"
CREATE_MODE_DESCRIPTION = ("Octal permission bits applied at creation time, before any content is written, so the new entry is never "
                           "visible with looser permissions. Optional: when not provided the site's default (typically umask-derived) applies.")


class ContentUnit(str, Enum):
    """Defines the unit of content for file operations."""
    lines = "lines"
    bytes = "bytes"


class File(BaseModel):
    """Represents a file or directory in the filesystem."""
    name: str = Field(..., description="File name", examples=["file.txt"])
    type: str = Field(..., description="File type", examples=["file"])
    link_target: str|None = Field(default=None, description="Target path if the file is a symbolic link", examples=["/data/file.txt"])
    user: str = Field(..., description="Owner username", examples=["user"])
    group: str = Field(..., description="Owner group", examples=["users"])
    permissions: str = Field(..., description="POSIX permission string", examples=["rwxr-xr-x"])
    last_modified: str = Field(..., description="Last modification timestamp", examples=["2026-02-21T12:00:00Z"])
    size: str = Field(..., description="File size in bytes as string", examples=["1024"])


class FileContent(BaseModel):
    """Represents the content of a file, along with metadata about the content."""
    content: str = Field(..., description="File content segment", examples=["Hello world"])
    content_type: ContentUnit = Field(..., description="Unit used for content slicing", examples=["lines"])
    start_position: int = Field(..., description="Start position of the returned content", examples=[0])
    end_position: int = Field(..., description="End position of the returned content", examples=[10])


class FileChecksum(BaseModel):
    """Represents the checksum information of a file."""
    algorithm: str = Field(default="SHA-256", description="Checksum algorithm", examples=["SHA-256"])
    checksum: str = Field(..., description="Checksum value", examples=["3a7bd3e2360a3d..."])


class FileStat(BaseModel):
    """Represents the metadata information of a file."""
    # message: str
    mode: int = Field(..., description="File mode", examples=[33188])
    ino: int = Field(..., description="Inode number", examples=[123456])
    dev: int = Field(..., description="Device ID", examples=[2049])
    nlink: int = Field(..., description="Number of hard links", examples=[1])
    uid: int = Field(..., description="User ID of owner", examples=[1000])
    gid: int = Field(..., description="Group ID of owner", examples=[1000])
    size: int = Field(..., description="File size in bytes", examples=[1024])
    atime: int = Field(..., description="Last access time (epoch seconds)", examples=[1708531200])
    ctime: int = Field(..., description="Last metadata change time (epoch seconds)", examples=[1708531200])
    mtime: int = Field(..., description="Last modification time (epoch seconds)", examples=[1708531200])
    # birthtime: int


class PatchFile(BaseModel):
    """Represents the result of a file patch operation."""
    message: str = Field(..., description="Result message", examples=["File updated"])
    new_filepath: str = Field(..., description="New file path", examples=["/home/user/file.new"])
    new_permissions: str = Field(..., description="Updated permissions", examples=["755"])
    new_owner: str = Field(..., description="Updated owner", examples=["user"])


class PatchFileMetadataRequest(BaseModel):
    """Represents a request to update file metadata."""
    new_filename: str|None = Field(default=None, description="New file name", examples=["file.new"])
    new_permissions: str|None = Field(default=None, description="New permissions", examples=["755"])
    new_owner: str|None = Field(default=None, description="New owner", examples=["user"])


class GetDirectoryLsResponse(BaseModel):
    """Represents the response for a directory listing."""
    output: list[File]|None = Field(default=None, description="Directory listing")


class GetFileHeadResponse(BaseModel):
    """Represents the response for reading the beginning of a file."""
    output: FileContent|None = Field(default=None, description="File content from the beginning")


class GetFileTailResponse(BaseModel):
    """Represents the response for reading the end of a file."""
    output: FileContent|None = Field(default=None, description="File content from the end")


class GetFileChecksumResponse(BaseModel):
    """Represents the response for getting file checksum information."""
    output: FileChecksum|None = Field(default=None, description="File checksum information")


class GetFileTypeResponse(BaseModel):
    """Represents the response for getting the type of a file."""
    output: str|None = Field(default=None, description="Type of the file", examples=["directory"])


class GetFileStatResponse(BaseModel):
    """Represents the response for getting file metadata information."""
    output: FileStat|None = Field(default=None, description="File stat information")


class GetFileDownloadResponse(BaseModel):
    """Represents the response for downloading a file."""
    output: str|None = Field(default=None, description="Download URL or identifier", examples=["https://example.com/download/file"])


class PatchFileMetadataResponse(BaseModel):
    """Represents the response for updating file metadata."""
    output: PatchFile|None = Field(default=None, description="Updated file metadata")


class FilesystemRequestBase(BaseModel):
    """Base class for filesystem operation requests."""
    # Should we allow both: path and source_path? Or just one of them?
    path: str|None = Field(default=None, validation_alias=AliasChoices("path", "source_path"), description="Source file or directory path", examples=["/home/user/dir"])


class PutFileChmodRequest(FilesystemRequestBase):
    """Represents a request to change file permissions."""
    mode: str = Field(..., description="Mode in octal permission format", examples=["777"])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/dir/file.out", "mode": "777"}]}}


class PutFileChmodResponse(BaseModel):
    """Represents the response for changing file permissions."""
    output: File|None = Field(default=None, description="Updated file metadata")


class PutFileChownRequest(FilesystemRequestBase):
    """Represents a request to change file ownership."""
    owner: str = Field(default="", description="User name of the new user owner of the file", examples=["user"])
    group: str = Field(default="", description="Group name of the new group owner of the file", examples=["my-group"])
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "path": "/home/user/dir/file.out",
                    "owner": "user",
                    "group": "my-group",
                }
            ]
        }
    }


class PutFileChownResponse(BaseModel):
    """Represents the response for changing file ownership."""
    output: File|None = Field(default=None, description="Updated file metadata")


class PutFileUploadResponse(BaseModel):
    """Represents the response for uploading a file."""
    output: str|None = Field(default=None, description="Upload result or identifier")


class PostMakeDirRequest(FilesystemRequestBase):
    """Represents a request to create a directory."""
    parent: bool = Field(default=False, description="If set to `true` creates all its parent directories if they do not already exist", examples=[True])
    mode: str | None = Field(default=None, pattern=MODE_PATTERN, description=f"{CREATE_MODE_DESCRIPTION} With `parent=true` it applies to the final directory only, as in `mkdir -p -m`.", examples=["700"])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/dir/newdir", "parent": "true"}]}}


class PostFileSymlinkRequest(FilesystemRequestBase):
    """Represents a request to create a symbolic link."""
    link_path: str = Field(..., description="Path to the new symlink", examples=["/home/user/newlink"])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/dir", "link_path": "/home/user/newlink"}]}}


class PostFileSymlinkResponse(BaseModel):
    """Represents the response for creating a symbolic link."""
    output: File|None = Field(default=None, description="Created symlink metadata")


class GetViewFileResponse(BaseModel):
    """Represents the response for viewing a file."""
    output: FileContent|None = Field(default=None, description="File content")


class PostMkdirResponse(BaseModel):
    """Represents the response for creating a directory."""
    output: File|None = Field(default=None, description="Created directory metadata")


class PostCompressResponse(BaseModel):
    """Represents the response for compressing a file."""
    output: File|None = Field(default=None, description="Compressed file metadata")


class PostCompressRequest(FilesystemRequestBase):
    """Represents a request to compress a file."""
    target_path: str = Field(..., description="Path to the compressed file", examples=["/home/user/file.tar.gz"])
    match_pattern: str|None = Field(default=None, description="Regex pattern to filter files to compress", examples=[".*\\.txt$"])
    dereference: bool = Field(default=False, description="If set to `true`, it follows symbolic links and archives the files they point to instead of the links themselves.", examples=[True])
    compression: CompressionTypeValue = Field(default=CompressionType.gzip, description="DOE IRI URN for the compression type (urn:doe-iri:compression:<type>).")
    mode: str | None = Field(default=None, pattern=MODE_PATTERN, description=f"{CREATE_MODE_DESCRIPTION} Applies to the archive file at `target_path`.", examples=["600"])
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "source_path": "/home/user/dir",
                    "target_path": "/home/user/file.tar.gz",
                    "match_pattern": "*./[ab].*\\.txt",
                    "dereference": "true",
                    "compression": CompressionType.none,
                    "mode": "600",
                }
            ]
        }
    }


class PostExtractResponse(BaseModel):
    """Represents the response for extracting a compressed file."""
    output: File|None = Field(default=None, description="Extracted file metadata")


class PostExtractRequest(FilesystemRequestBase):
    """Represents a request to extract a compressed file."""
    target_path: str = Field(..., description="Path to the directory where to extract the compressed file", examples=["/home/user/dir"])
    compression: CompressionTypeValue = Field(default=CompressionType.gzip, description="DOE IRI URN for the compression type (urn:doe-iri:compression:<type>).")
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "source_path": "/home/user/dir/file.tar.gz",
                    "target_path": "/home/user/dir",
                    "compression": CompressionType.none,
                }
            ]
        }
    }


class PostCopyRequest(FilesystemRequestBase):
    """Represents a request to copy a file."""
    target_path: str = Field(..., description="Target path of the copy operation", examples=["/home/user/dir/file.new"])
    dereference: bool = Field(default=False, description=("If set to `true`, it follows symbolic links and copies the files they point to instead of the links themselves."), examples=[True])
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "source_path": "/home/user/dir/file.orig",
                    "target_path": "/home/user/dir/file.new",
                    "dereference": "true",
                }
            ]
        }
    }


class PostCopyResponse(BaseModel):
    """Represents the response for copying a file."""
    output: File|None = Field(default=None, description="Copied file metadata")


class PostMoveRequest(FilesystemRequestBase):
    """Represents a request to move a file."""
    target_path: str = Field(..., description="Target path of the move operation", examples=["/home/user/dir/file.new"])
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "source_path": "/home/user/dir/file.orig",
                    "target_path": "/home/user/dir/file.new",
                }
            ]
        }
    }


class PostMoveResponse(BaseModel):
    """Represents the response for moving a file."""
    output: File|None = Field(default=None, description="Moved file metadata")


class RemoveResponse(BaseModel):
    """Represents the response for removing a file or directory."""
    output: str|None = Field(default=None, description="Removal result message")


class PostFileRequest(FilesystemRequestBase):
    """Request body for the file-type endpoint."""
    path: str = Field(..., description="A file or folder path", examples=["/home/user/file.txt"])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/file.txt"}]}}


class PostChecksumRequest(FilesystemRequestBase):
    """Request body for the checksum endpoint."""
    path: str = Field(..., description="Path to the file to checksum", examples=["/home/user/file.txt"])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/file.txt"}]}}


class PostStatRequest(FilesystemRequestBase):
    """Request body for the stat endpoint."""
    path: str = Field(..., description="A file or folder path", examples=["/home/user/file.txt"])
    dereference: bool = Field(default=False, description="Follow symbolic links", examples=[False])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/file.txt", "dereference": False}]}}


class PostLsRequest(FilesystemRequestBase):
    """Request body for the ls endpoint."""
    path: str = Field(..., description="The path to list", examples=["/home/user"])
    show_hidden: bool = Field(default=False, alias="showHidden", description="Show hidden files", examples=[False])
    numeric_uid: bool = Field(default=False, alias="numericUid", description="List numeric user and group IDs", examples=[False])
    recursive: bool = Field(default=False, description="Recursively list files and folders", examples=[False])
    dereference: bool = Field(default=False, description="Show information for the file the link references", examples=[False])
    model_config = {"populate_by_name": True, "json_schema_extra": {"examples": [{"path": "/home/user", "showHidden": False, "numericUid": False, "recursive": False, "dereference": False}]}}


class PostHeadRequest(FilesystemRequestBase):
    """Request body for the head endpoint."""
    path: str = Field(..., description="File path", examples=["/home/user/file.txt"])
    file_bytes: int | None = Field(default=None, alias="bytes", description="Return the first NUM bytes of the file", examples=[1024])
    lines: int | None = Field(default=None, description="Return the first NUM lines of the file", examples=[10])
    skip_trailing: bool = Field(default=False, alias="skipTrailing", description="Return the whole file without the last NUM bytes/lines", examples=[False])
    model_config = {"populate_by_name": True, "json_schema_extra": {"oneOf": EXACTLY_ONE_OF_BYTES_OR_LINES, "examples": [{"path": "/home/user/file.txt", "lines": 10}]}}


class PostTailRequest(FilesystemRequestBase):
    """Request body for the tail endpoint."""
    path: str = Field(..., description="File path", examples=["/home/user/file.txt"], min_length=1)
    file_bytes: int | None = Field(default=None, alias="bytes", ge=1, description="Return the last NUM bytes of the file", examples=[1024])
    lines: int | None = Field(default=None, ge=1, description="Return the last NUM lines of the file", examples=[10])
    skip_heading: bool = Field(default=False, alias="skipHeading", description="Return the whole file without the first NUM bytes/lines", examples=[False])
    model_config = {"populate_by_name": True, "json_schema_extra": {"oneOf": EXACTLY_ONE_OF_BYTES_OR_LINES, "examples": [{"path": "/home/user/file.txt", "lines": 10}]}}


class PostViewRequest(FilesystemRequestBase):
    """Request body for the view endpoint."""
    path: str = Field(..., description="File path", examples=["/home/user/file.txt"])
    size: int = Field(default=0, ge=1, le=OPS_SIZE_LIMIT, description="Number of bytes to retrieve from the file", examples=[4096])
    offset: int = Field(default=0, ge=0, description="Byte offset to start reading from", examples=[0])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/file.txt", "size": 4096, "offset": 0}]}}


class PostRmRequest(FilesystemRequestBase):
    """Request body for the rm endpoint."""
    path: str = Field(..., description="The path to delete", examples=["/home/user/old-file.txt"])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/old-file.txt"}]}}


class PostDownloadRequest(FilesystemRequestBase):
    """Request body for the download endpoint."""
    path: str = Field(..., description="A file to download", examples=["/home/user/file.txt"])
    model_config = {"json_schema_extra": {"examples": [{"path": "/home/user/file.txt"}]}}
