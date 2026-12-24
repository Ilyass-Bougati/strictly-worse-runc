import sys
import os
import socket
import ctypes
from config import load_config

PIVOT_ROOT = 155  # x86-64
MS_REC = 16384
MS_PRIVATE = 262144
MS_BIND = 4096
MNT_DETACH = 2
libc = ctypes.CDLL("libc.so.6", use_errno=True)

config = load_config()

def init_cgroup():
    config.cgroup_path.mkdir(exist_ok=True)

    # writing each value from the config into its cgroup file
    for file, value in config.cgroup.items():
        (config.cgroup_path / file).write_text(value)

def run():
    # Use the command given in the arguments, or fall back to the one in config.json.
    command = sys.argv[1:] or config.command

    # Create new namespaces
    os.unshare(os.CLONE_NEWUTS | os.CLONE_NEWPID | os.CLONE_NEWNS)

    # Fork because the new PID namespace only applies to children, which makes this child PID 1 inside it.
    pid = os.fork()
    if pid == 0:
        # Make every mount private so that what we mount in the container never propagates to the host.
        libc.mount(None, b"/", None, MS_REC | MS_PRIVATE, None)

        # Set the hostname
        socket.sethostname(config.hostname)

        rootfs = os.fsencode(os.path.abspath(config.rootfs))
        oldroot = os.path.join(config.rootfs, ".oldroot")

        # Bind-mount the rootfs onto itself so pivot_root has a mount point
        libc.mount(rootfs, rootfs, None, MS_BIND | MS_REC, None)

        # Parking spot for the old root
        os.makedirs(oldroot, exist_ok=True)

        # Swap roots: rootfs becomes /, host root moves under .oldroot
        libc.syscall(PIVOT_ROOT, rootfs, os.fsencode(os.path.abspath(oldroot)))

        # Move into the new root
        os.chdir("/")

        # Detach the host filesystem and remove its parking directory
        libc.umount2(b"/.oldroot", MNT_DETACH)
        os.rmdir("/.oldroot")

        # Move inside the configured working directory
        os.chdir(config.cwd)

        # Mount a fresh /proc so tools like ps only see the processes in our PID namespace.
        res = libc.mount(b"proc", b"/proc", b"proc", 0, None)
        if res == -1:
            print("Error mounting proc:", os.strerror(ctypes.get_errno()), file=sys.stderr)
            os._exit(1)

        try:
            # Replace this Python process with the command
            os.execvpe(command[0], command, config.env)
        except OSError as e:
            print(f"{command[0]}: {e.strerror}", file=sys.stderr)
            os._exit(127)
    else:
        # Put the child in our cgroup
        (config.cgroup_path / "cgroup.procs").write_text(str(pid))
        _, status = os.waitpid(pid, 0)
        sys.exit(os.waitstatus_to_exitcode(status))


if __name__ == "__main__":
    if os.geteuid() != 0:
        sys.exit("container.py must be run as root")
    init_cgroup()
    run()