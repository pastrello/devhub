"""Linux-only, explicit, fail-closed bubblewrap runner for generated Python.

This is an EXPERIMENTAL proof of isolation. Never fall back to bare subprocess,
chroot, resource.setrlimit alone, Docker socket or the host Python interpreter.
No auto-install of bubblewrap or modification of LXC/user namespace settings.
"""
import ast
import json
import os
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_SOURCE_BYTES = 16384
MAX_OUTPUT_BYTES = 65536
MAX_AST_NODES = 600
MAX_WALL_SECONDS = 8
MIN_CASES = 130

class SandboxError(Exception):
    pass

def preflight():
    """Require non-root Linux, a non-setuid bubblewrap and system Python under /usr."""
    if sys.platform != 'linux':
        raise SandboxError('Linux-only sandbox; no fallback available')
    if os.geteuid() == 0:
        raise SandboxError('Do not run generated code as root; use unprivileged devhub user')
    binary = shutil.which('bwrap')
    if not binary:
        raise SandboxError('bubblewrap not installed; no generated code was executed')
    path = Path(binary).resolve()
    # Executing a user-supplied "bwrap" from PATH would bypass the isolation.
    # Only accept the distro binary at /usr/bin, owned by root and ELF encoded.
    if path != Path('/usr/bin/bwrap'):
        raise SandboxError('Only trusted /usr/bin/bwrap is allowed')
    try:
        meta = path.stat()
        with path.open('rb') as handle:
            magic = handle.read(4)
    except OSError as exc:
        raise SandboxError('bubblewrap binary unavailable') from exc
    if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != 0
            or meta.st_mode & (stat.S_ISUID | 0o022) or magic != b'\x7fELF'):
        raise SandboxError('Refusing untrusted, writable or setuid bubblewrap binary')
    python = Path(sys.executable).resolve()
    if not python.is_file() or not python.is_relative_to('/usr'):
        raise SandboxError('Python interpreter must be installed under /usr')
    py_stat = python.stat()
    if py_stat.st_uid != 0 or py_stat.st_mode & 0o022:
        raise SandboxError('Refusing writable or untrusted system Python')
    oracle = Path(__file__).with_name('task_sandbox_oracle.py')
    if oracle.is_symlink() or not oracle.is_file():
        raise SandboxError('Trusted test oracle unavailable')
    return str(path), str(python), oracle

def _source(raw):
    # Shared limit/Markdown parser; candidate is never imported in host process.
    from task_manager import _source as extract
    source = extract(raw)
    if len(source.encode('utf-8')) > MAX_SOURCE_BYTES:
        raise SandboxError('Generated Python exceeds source limit')
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as exc:
        raise SandboxError('Generated Python syntax invalid') from exc
    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        raise SandboxError('Generated Python AST exceeds node limit')
    return source

def _linux_runtime_mounts():
    # Bind only the system interpreter and its runtime/library tree read-only.
    # Never bind /etc, /home, /root, /var, project repos, model directories or GPU.
    opts = []
    for name in ('/usr', '/lib', '/lib64', '/bin', '/sbin'):
        path = Path(name)
        if path.is_symlink():
            opts.extend(('--symlink', os.readlink(path), name))
        elif path.is_dir():
            opts.extend(('--ro-bind', name, name))
    return opts

def _limit_process():
    # Applied to bubblewrap and inherited by its child; not a sandbox by itself.
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (320 * 1024 * 1024, 320 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT_BYTES, MAX_OUTPUT_BYTES))
    resource.setrlimit(resource.RLIMIT_NOFILE, (48, 48))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NPROC, (32, 32))

def command(bwrap, python, workdir):
    """Return fixed arguments; no shell, dynamic script flags or forwarded environment."""
    return [bwrap, '--unshare-user', '--unshare-net', '--unshare-pid',
            '--unshare-uts', '--unshare-ipc', '--die-with-parent',
            '--new-session', '--cap-drop', 'ALL', '--clearenv',
            '--setenv', 'HOME', '/nonexistent',
            '--setenv', 'PYTHONDONTWRITEBYTECODE', '1',
            '--setenv', 'LANG', 'C.UTF-8',
            # Stable, explicit cwd environment; never inherit host PWD.
            '--setenv', 'PWD', '/work',
            *_linux_runtime_mounts(),
            '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
            '--ro-bind', str(workdir), '/work',
            '--chdir', '/work',
            python, '-I', '-S', '-B', '/work/oracle.py']

def verify(raw):
    """Run independent functional cases only when all isolation preconditions pass.

    Raises SandboxError on configuration/launch failures, never executes without
    bubblewrap; reports candidate test failures as ordinary non-success results.
    """
    binary, python, oracle = preflight()
    try:
        source = _source(raw)
    except (ValueError, TypeError) as exc:
        raise SandboxError('Invalid generated Python source') from exc
    with tempfile.TemporaryDirectory(prefix='devhub-verify-', dir='/tmp') as tmp:
        work = Path(tmp)
        candidate = work/'candidate.py'
        harness = work/'oracle.py'
        candidate.write_text(source, encoding='utf-8')
        harness.write_bytes(oracle.read_bytes())
        candidate.chmod(0o400)
        harness.chmod(0o400)
        out_path, err_path = work/'stdout.log', work/'stderr.log'
        argv = command(binary, python, work)
        env = {'PATH': '/usr/bin:/bin', 'HOME': '/nonexistent',
               'LANG': 'C.UTF-8', 'PYTHONNOUSERSITE': '1',
               'PYTHONDONTWRITEBYTECODE': '1'}
        with out_path.open('wb') as stdout, err_path.open('wb') as stderr:
            try:
                proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL,
                        stdout=stdout, stderr=stderr, cwd='/',
                        env=env, start_new_session=True,
                        preexec_fn=_limit_process, close_fds=True)
            except OSError as exc:
                raise SandboxError('bubblewrap launch failed (fail closed)') from exc
            try:
                code = proc.wait(timeout=MAX_WALL_SECONDS)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                return {'status': 'failed', 'reason': 'timeout',
                        'executed_in_sandbox': False, 'tests_executed': False,
                        'note': 'No complete oracle result; execution state is unverified'}
        output = out_path.read_bytes()[:MAX_OUTPUT_BYTES+1]
        if code != 0 or len(output) > MAX_OUTPUT_BYTES:
            return {'status': 'failed', 'reason': 'candidate_or_sandbox_exit',
                    'exit_code': code, 'executed_in_sandbox': False,
                    'tests_executed': False,
                    'note': 'No complete oracle result; execution state is unverified'}
        try:
            result = json.loads(output)
        except (UnicodeError, ValueError):
            return {'status': 'failed', 'reason': 'invalid_oracle_output',
                    'executed_in_sandbox': False, 'tests_executed': False}
        if (not isinstance(result,dict) or set(result) != {
                'schema','total_cases','failed_cases','examples','all_passed'}
                or type(result['schema']) is not int or result['schema'] != 1
                or type(result['total_cases']) is not int or result['total_cases'] < MIN_CASES
                or type(result['failed_cases']) is not int or result['failed_cases'] < 0
                or not isinstance(result['examples'],list) or len(result['examples']) > 12
                or type(result['all_passed']) is not bool):
            return {'status': 'failed', 'reason': 'invalid_oracle_report',
                    'executed_in_sandbox': False, 'tests_executed': False}
        if result['all_passed'] != (result['failed_cases'] == 0):
            return {'status': 'failed', 'reason': 'inconsistent_oracle_report',
                    'executed_in_sandbox': False, 'tests_executed': False}
        return {'status':'passed' if result['all_passed'] else 'failed',
                'reason':'independent_cases',
                'total_cases':result['total_cases'],
                'failed_cases':result['failed_cases'],
                'examples':result['examples'],
                'executed_in_sandbox': True, 'tests_executed': True,
                'human_review_required': True,
                'warning':'Sandbox is experimental, not approved for production.'}
