"""Python SDK for the Euclyd compiler toolchain sandbox."""

from euclyd_sdk.compiler import CompileError, CompileResult, compile_model
from euclyd_sdk.runtime import RunError, RunResult, run_model
from euclyd_sdk.utils import (
    BinaryHeader,
    EuclydError,
    ToolError,
    find_tool,
    read_header,
)

__version__ = "0.1.0"

__all__ = [
    "BinaryHeader",
    "CompileError",
    "CompileResult",
    "EuclydError",
    "RunError",
    "RunResult",
    "ToolError",
    "__version__",
    "compile_model",
    "find_tool",
    "read_header",
    "run_model",
]
