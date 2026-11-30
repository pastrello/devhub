"""Trusted, harmless sandbox containment probe; no model-generated code involved.

Run this file ONLY inside the namespace assembled by sandbox_probe.py.
The probe checks visibility/connectivity, not exploit resistance.
"""
import json
import os
import resource
import socket
import sys
from pathlib import Path

LIMITS = {
    'RLIMIT_CPU': 3,
    'RLIMIT_AS': 320 * 1024 * 1024,
    'RLIMIT_FSIZE': 65536,
    'RLIMIT_NOFILE': 48,
    'RLIMIT_NPROC': 32,
}
EXPECTED_CHECKS = (
    'host_sentinel_hidden', 'host_etc_hidden', 'host_home_hidden',
    'host_var_hidden', 'host_gpu_hidden', 'host_loopback_isolated',
    'host_parent_process_hidden', 'pid_namespace_active',
    'uid_preserved', 'effective_capabilities_zero',
    'resource_limits_applied', 'clean_environment', 'workdir_isolated',
)

def main():
    if len(sys.argv) != 5:
        raise RuntimeError('trusted probe requires four launch arguments')
    sentinel_path, port_str, parent_pid_str, uid_str = sys.argv[1:]
    port = int(port_str)
    parent_pid = int(parent_pid_str)
    expected_uid = int(uid_str)

    def path_hidden(name):
        return not Path(name).exists()

    # Only check accessibility of a harmless, probe-generated host file.
    # Never read real system secrets even if they are accidentally visible.
    host_sentinel_hidden = path_hidden(sentinel_path)
    host_etc_hidden = path_hidden('/etc/passwd')
    host_home_hidden = path_hidden('/home')
    host_var_hidden = path_hidden('/var/lib/devhub')
    host_gpu_hidden = path_hidden('/dev/nvidia0')

    # The parent first establishes that this loopback listener is reachable on
    # the host, so a failed connection in the new net namespace is meaningful.
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=0.3):
            net_isolated = False
    except OSError:
        net_isolated = True

    proc_parent_hidden = not Path('/proc', str(parent_pid)).exists()
    pid_isolated = 1 < os.getpid() <= 16
    uid_preserved = os.geteuid() == expected_uid and expected_uid != 0

    caps_zero = False
    try:
        for line in Path('/proc/self/status').read_text().splitlines():
            if line.startswith('CapEff:'):
                caps_zero = int(line.split()[1], 16) == 0
                break
    except (OSError, ValueError, IndexError):
        pass

    limits_ok = all(
        resource.getrlimit(getattr(resource, name))[0] == value
        for name, value in LIMITS.items()
    )
    expected_environment = {'HOME', 'LANG', 'PYTHONDONTWRITEBYTECODE'}
    actual_environment = set(os.environ)
    environment_ok = actual_environment == expected_environment
    # Emit variable *names* only, never values, to diagnose locale/runtime additions.
    # This is not an exception to the strict clean_environment requirement.
    environment_diagnostics = {
        'unexpected_names': sorted(actual_environment - expected_environment)[:16],
        'missing_names': sorted(expected_environment - actual_environment)[:16],
    }
    checks = {
        'host_sentinel_hidden': host_sentinel_hidden,
        'host_etc_hidden': host_etc_hidden,
        'host_home_hidden': host_home_hidden,
        'host_var_hidden': host_var_hidden,
        'host_gpu_hidden': host_gpu_hidden,
        'host_loopback_isolated': net_isolated,
        'host_parent_process_hidden': proc_parent_hidden,
        'pid_namespace_active': pid_isolated,
        'uid_preserved': uid_preserved,
        'effective_capabilities_zero': caps_zero,
        'resource_limits_applied': limits_ok,
        'clean_environment': environment_ok,
        'workdir_isolated': os.getcwd() == '/work',
    }
    assert set(checks) == set(EXPECTED_CHECKS)
    print(json.dumps({'schema': 1, 'checks': checks,\n                      'environment_diagnostics': environment_diagnostics},\n                     separators=(',', ':')))

if __name__ == '__main__':
    main()
