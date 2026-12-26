"""Small WSL CUDA driver test. No PyTorch, nvcc or separate Linux driver needed."""
import ctypes as c

cuda = c.CDLL("/usr/lib/wsl/lib/libcuda.so.1")
ptr = c.c_void_p
ref = c.byref

def call(fn, *args):
    rc = getattr(cuda, fn)(*args)
    if rc:
        msg = c.c_char_p()
        cuda.cuGetErrorString(rc, ref(msg))
        raise RuntimeError(f"{fn}: {rc} {msg.value}")

call("cuInit", 0)
gpu = c.c_int()
call("cuDeviceGet", ref(gpu), 0)
name = c.create_string_buffer(256)
call("cuDeviceGetName", name, 256, gpu)
print("CUDA device:", name.value.decode())
context, module, kernel, buf = ptr(), ptr(), ptr(), ptr()
call("cuDevicePrimaryCtxRetain", ref(context), gpu)
call("cuCtxSetCurrent", context)
ptx = b"""
.version 7.0
.target sm_80
.address_size 64
.visible .entry double_values(.param .u64 input_ptr)
{
    .reg .u64 %base, %delta, %addr;
    .reg .u32 %idx, %v;
    ld.param.u64 %base, [input_ptr];
    mov.u32 %idx, %tid.x;
    mul.wide.u32 %delta, %idx, 4;
    add.u64 %addr, %base, %delta;
    ld.global.u32 %v, [%addr];
    add.u32 %v, %v, %v;
    st.global.u32 [%addr], %v;
    ret;
}
"""
try:
    call("cuModuleLoadData", ref(module), ptx)
    call("cuModuleGetFunction", ref(kernel), module, b"double_values")
    a = (c.c_uint32 * 256)(*range(256))
    size = c.c_size_t(c.sizeof(a))
    call("cuMemAlloc_v2", ref(buf), size)
    call("cuMemcpyHtoD_v2", buf, a, size)
    params = (ptr * 1)(c.addressof(buf))
    call("cuLaunchKernel", kernel, 1, 1, 1, 256, 1, 1, 0, None, params, None)
    call("cuCtxSynchronize")
    call("cuMemcpyDtoH_v2", a, buf, size)
    if list(a) != [2*i for i in range(256)]:
        raise RuntimeError("GPU returned unexpected data")
    print("PASS: 256/256 GPU results verified")
finally:
    if buf.value:
        call("cuMemFree_v2", buf)
    if module.value:
        call("cuModuleUnload", module)
    call("cuCtxSetCurrent", None)
    call("cuDevicePrimaryCtxRelease_v2", gpu)
