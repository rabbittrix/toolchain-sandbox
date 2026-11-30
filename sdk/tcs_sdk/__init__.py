"""Python SDK for the TCS compiler toolchain sandbox."""

from tcs_sdk.compiler import CompileError, CompileResult, compile_model
from tcs_sdk.runtime import RunError, RunResult, run_model
from tcs_sdk.utils import (
    BinaryHeader,
    TcsError,
    ToolError,
    find_tool,
    read_header,
)

__version__ = "0.1.0"

__all__ = [
    "BinaryHeader",
    "CompileError",
    "CompileResult",
    "TcsError",
    "RunError",
    "RunResult",
    "ToolError",
    "__version__",
    "compile_model",
    "find_tool",
    "read_header",
    "run_model",
]
