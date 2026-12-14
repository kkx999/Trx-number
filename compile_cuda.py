"""Build both SM 7.5 kernels with NVRTC, without a physical GPU."""
import ctypes as ct
import sys
from pathlib import Path
import offline


def compile_one(lib, m):
    program = ct.c_void_p()
    source = (offline.ROOT / "kernels.cu").read_bytes()
    def check(code):
        if code:
            raise RuntimeError(f"NVRTC error {code}")
    check(lib.nvrtcCreateProgram(ct.byref(program), source, b"kernels.cu", 0, None, None))
    try:
        opts = (ct.c_char_p * 4)(b"-std=c++14", b"--use_fast_math", b"-arch=sm_75",
                                 f"-DPOINTS_PER_THREAD={m}".encode())
        code = lib.nvrtcCompileProgram(program, len(opts), opts)
        size = ct.c_size_t()
        check(lib.nvrtcGetProgramLogSize(program, ct.byref(size)))
        log = ct.create_string_buffer(size.value)
        check(lib.nvrtcGetProgramLog(program, log))
        if log.value:
            print(log.value.decode(errors="replace"))
        check(code)
        check(lib.nvrtcGetCUBINSize(program, ct.byref(size)))
        buf = ct.create_string_buffer(size.value)
        check(lib.nvrtcGetCUBIN(program, buf))
        if not buf.raw.startswith(b"\x7fELF") or b"vanity_kernel" not in buf.raw:
            raise RuntimeError("Invalid CUDA kernel")
        path = offline.ROOT / f"sm_75_m{m}.cubin"
        path.write_bytes(buf.raw)
        print(path.name, size.value, flush=True)
    finally:
        check(lib.nvrtcDestroyProgram(ct.byref(program)))


if __name__ == "__main__":
    if sys.platform == "win32":
        library = ct.WinDLL("nvrtc64_120_0.dll")
    else:
        import nvidia.cuda_nvrtc as nvrtc
        library = ct.CDLL(str(next(Path(nvrtc.__path__[0]).glob("lib/libnvrtc.so*"))))
    for points in (8, 16):
        compile_one(library, points)
