"""ResumeFence: deterministic state revalidation for paused AI workflows."""
from .core import FenceError,capture_manifest,verify_manifest
__all__=["FenceError","capture_manifest","verify_manifest"]
__version__="0.1.0"
