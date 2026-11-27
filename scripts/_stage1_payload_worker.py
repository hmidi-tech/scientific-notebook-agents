"""Read an approved Stage 1 snapshot inside a dedicated Linux namespace."""

import ctypes
import json
import os
import sys
from pathlib import Path

# Linux UAPI in linux/prctl.h and linux/capability.h.
PR_SET_NO_NEW_PRIVS = 38
LINUX_CAPABILITY_VERSION_3 = 0x20080522


def main() -> None:
    snapshot, parent_net, names, denied_paths = sys.argv[1:]
    clean = set(os.environ) <= {"PATH", "LANG", "LC_ALL"}
    isolated_net = os.readlink("/proc/self/ns/net") != parent_net
    if not clean or not isolated_net:
        raise SystemExit("Stage 1 worker environment or network isolation check failed")

    # Load libc before making the candidate snapshot the filesystem root.
    libc = ctypes.CDLL(None, use_errno=True)
    os.chroot(snapshot)
    os.chdir("/")
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise SystemExit("Could not disable new privileges")
    # Version 3 uses two sets of three u32 capability masks.
    header = (ctypes.c_uint32 * 2)(LINUX_CAPABILITY_VERSION_3, 0)
    cleared = (ctypes.c_uint32 * 6)()
    if libc.capset(ctypes.byref(header), ctypes.byref(cleared)) != 0:
        raise SystemExit("Could not clear worker capabilities")
    try:
        os.chroot(".")
    except PermissionError:
        pass
    else:
        raise SystemExit("Worker retained chroot capability")
    if any(Path(path).exists() for path in json.loads(denied_paths)):
        raise SystemExit("Unexpected host path visible in worker")

    files = {name: Path(name).read_bytes().decode("utf-8") for name in json.loads(names)}
    print(
        json.dumps(
            {
                "files": files,
                "isolated_worker": {
                    "environment_clean": clean,
                    "network_namespace_isolated": isolated_net,
                    "host_paths_visible": False,
                    "chroot_capability_dropped": True,
                },
            }
        )
    )


if __name__ == "__main__":
    main()
