"""Linux worker confinement before opening the input. Fail closed on unsupported hosts."""

import ctypes as C
import errno
import os
import platform
import resource
import sys
from pathlib import Path


def confine():
    if platform.machine() not in {"x86_64", "aarch64"}:
        raise RuntimeError("Unsupported worker")
    for limit, amount in [
        (resource.RLIMIT_AS, 768 << 20),
        (resource.RLIMIT_CPU, 12),
        (resource.RLIMIT_FSIZE, 16 << 20),
        (resource.RLIMIT_NOFILE, 64),
        (resource.RLIMIT_CORE, 0),
    ]:
        resource.setrlimit(limit, (amount, amount))
    libc = C.CDLL(None, use_errno=True)

    def checked(result):
        if result < 0:
            raise OSError(C.get_errno(), "Worker confinement unavailable")
        return result

    # Landlock restricts both the worker and OCR descendants. No project or home directory grant.
    abi = checked(libc.syscall(444, 0, 0, 1))
    if abi < 3:
        raise RuntimeError("Landlock ABI 3 required")
    all_fs = (1 << 15) - 1
    rules = C.c_uint64(all_fs)
    fd = checked(libc.syscall(444, C.byref(rules), 8, 0))

    class PathRule(C.Structure):
        _pack_ = 1
        _fields_ = [("rights", C.c_uint64), ("fd", C.c_int)]

    read = 1 | 4 | 8
    paths = [
        "/usr",
        "/lib",
        "/lib64",
        "/bin",
        "/etc/fonts",
        "/etc/ld.so.cache",
        sys.base_prefix,
        str(Path(sys.prefix) / "lib"),
        str(Path(__file__).resolve().parent.parent / "core"),
    ]
    for key in ("TESSDATA_PREFIX", "ARAN_OCR_ROOT"):
        if os.getenv(key):
            paths.append(os.environ[key])
    for path in [*paths, os.getcwd()]:
        if not os.path.exists(path):
            continue
        handle = os.open(path, os.O_PATH)
        rights = (
            (4 | 8 | 2 | 16 | 32 | 128 | 256 | 16384)
            if path == os.getcwd()
            else read
            if os.path.isdir(path)
            else 4
        )
        checked(libc.syscall(445, fd, 1, C.byref(PathRule(rights, handle)), 0))
        os.close(handle)
    checked(libc.prctl(38, 1, 0, 0, 0))
    checked(libc.syscall(446, fd, 0))
    os.close(fd)
    sec = C.CDLL("libseccomp.so.2")
    sec.seccomp_init.restype = C.c_void_p
    ctx = C.c_void_p(sec.seccomp_init(0x7FFF0000))
    if not ctx:
        raise RuntimeError("seccomp unavailable")
    for name in (
        "socket",
        "socketpair",
        "connect",
        "ptrace",
        "process_vm_readv",
        "process_vm_writev",
        "mount",
        "unshare",
        "setns",
        "kill",
        "pidfd_open",
        "pidfd_getfd",
        "io_uring_setup",
        "bpf",
    ):
        nr = sec.seccomp_syscall_resolve_name(name.encode())
        if nr >= 0:
            checked(sec.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, nr, 0))
    checked(sec.seccomp_load(ctx))
    sec.seccomp_release(ctx)
