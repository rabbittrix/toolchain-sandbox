"""Path lookup and binary-header helpers shared by the SDK."""

from __future__ import annotations

import os
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path

HEADER = struct.Struct("<4sHHHHHH")
MAGIC = b"ECLD"
FLAG_OPTIMIZED = 0x0001
_CONFIGS = ("", "Release", "Debug", "RelWithDebInfo", "MinSizeRel")
_TOOL_ENV = {
    "euclyd-compiler": "EUCLYD_COMPILER",
    "euclyd-run": "EUCLYD_RUN",
}


class EuclydError(RuntimeError):
    """Base class for failures raised by the Euclyd SDK."""


class ToolError(EuclydError):
    """A toolchain executable exited with a non-zero status."""

    def __init__(self, message: str, returncode: int, stdout: str, stderr: str) -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


@dataclass(frozen=True)
class BinaryHeader:
    """Fixed prefix of an ECLD image."""

    name: str
    version: int
    flags: int
    n_symbols: int
    n_ops: int
    optimized: bool


def project_root() -> Path:
    """Return the repository root for an editable checkout of this SDK."""

    return Path(__file__).resolve().parents[2]


def find_tool(name: str) -> Path:
    """Locate a toolchain executable.

    Search order is the tool's environment override (``EUCLYD_COMPILER`` or
    ``EUCLYD_RUN``), ``EUCLYD_HOME/bin``, the local ``build/bin`` tree, then
    ``PATH``.
    """

    env_name = _TOOL_ENV.get(name, "")
    override = os.environ.get(env_name) if env_name else None
    if override:
        path = Path(override)
        if path.is_file():
            return path
        raise FileNotFoundError(f"{env_name}={override} is not a file")

    names = (name, f"{name}.exe")
    candidates: list[Path] = []
    home = os.environ.get("EUCLYD_HOME")
    if home:
        for tool_name in names:
            candidates.append(Path(home) / "bin" / tool_name)

    build_bin = project_root() / "build" / "bin"
    for config in _CONFIGS:
        base = build_bin / config if config else build_bin
        for tool_name in names:
            candidates.append(base / tool_name)

    discovered = shutil.which(name)
    if discovered:
        candidates.append(Path(discovered))

    for candidate in candidates:
        if candidate.is_file():
            return candidate
    hint = env_name or "PATH"
    raise FileNotFoundError(f"could not find {name}; build the project or set {hint}")


def read_header(path: Path) -> BinaryHeader:
    """Read the 16-byte header and model name from a compiled image."""

    data = Path(path).read_bytes()
    if len(data) < HEADER.size:
        raise ValueError("truncated Euclyd header")
    magic, version, flags, n_symbols, n_ops, name_len, reserved = HEADER.unpack_from(
        data
    )
    if magic != MAGIC:
        raise ValueError(f"bad magic {magic!r}")
    if version != 1:
        raise ValueError(f"unsupported version {version}")
    if reserved != 0:
        raise ValueError("reserved header field is not zero")
    start = HEADER.size
    end = start + name_len
    if end > len(data):
        raise ValueError("truncated model name")
    try:
        name = data[start:end].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("model name is not utf-8") from exc
    return BinaryHeader(
        name=name,
        version=version,
        flags=flags,
        n_symbols=n_symbols,
        n_ops=n_ops,
        optimized=bool(flags & FLAG_OPTIMIZED),
    )
