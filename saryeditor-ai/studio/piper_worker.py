"""Start Piper with ONNX Runtime telemetry disabled."""
import runpy

import onnxruntime

if __name__ == "__main__":
    onnxruntime.disable_telemetry_events()
    runpy.run_module("piper", run_name="__main__")
