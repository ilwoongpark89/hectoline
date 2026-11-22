"""The wall: run a command where the kernel refuses each write outside its own folders.

The profile denies each file write, then opens the folders of the session.
It closes the roads through other programs: local sockets, local ports, app
launches, apple events, jobs, signals past the wall. `walled` asks the kernel
whether a process can write a path. macOS alone: the wall is `sandbox-exec`.
"""
import ctypes
import os
import re
import subprocess

DROP = re.compile(r'^(CLAUDE|ANTHROPIC|WP_|PYTHON|GIT_|TMUX|SSH_)')
OPEN_SOCKETS = ['/private/var/run/mDNSResponder', '/private/var/run/syslog']
DEVICES = ['/dev/null', '/dev/zero', '/dev/dtracehelper', '/dev/ptmx']


def _q(path):
    return '"%s"' % path.replace('\\', '\\\\').replace('"', '\\"')


def agent_folder(cwd):
    """The folder where the agent program keeps the record of a session in `cwd`."""
    return os.path.join(os.path.expanduser('~'), '.claude', 'projects', re.sub(r'[^A-Za-z0-9]', '-', cwd))


def profile(write, sockets=(), network=True, hide=()):
    """The text of the profile. `write` lists the folders that stay writable, `hide` those it cannot read.

    The memory folder of the agent stays closed: a later session outside the wall would read it as its own.
    """
    rules = ['(version 1)', '(allow default)',
             '(deny file-write* (subpath "/"))',
             '(allow file-write* %s (regex #"^/dev/tty") (regex #"^/dev/fd/"))' % ' '.join(
                 ['(literal %s)' % _q(d) for d in DEVICES] + ['(subpath %s)' % _q(w) for w in write]),
             '(deny file-write* (regex #"/\\.claude/projects/[^/]+/memory(/|$)"))',
             '(deny network-outbound (regex #"^/"))',
             '(allow network-outbound %s)' % ' '.join('(literal %s)' % _q(s) for s in OPEN_SOCKETS + list(sockets)),
             '(deny network-outbound (remote ip "localhost:*"))',
             '(deny network-bind (local ip "*:*"))',
             '(deny appleevent-send)', '(deny lsopen)', '(deny job-creation)',
             '(deny signal)', '(allow signal (target same-sandbox))', '(deny mach-priv-task-port)',
             '(deny process-info* (target others))']
    if not network:
        rules.append('(deny network-outbound (remote ip "*:*"))')
    if hide:
        rules.append('(deny file-read* %s)' % ' '.join('(subpath %s)' % _q(h) for h in hide))
        rules.append('(allow file-read* %s)' % ' '.join(
            ['(subpath %s)' % _q(w) for w in write] + ['(literal %s)' % _q(s) for s in sockets]))
    return '\n'.join(rules) + '\n'


def start(argv, cwd, write, tmp, sockets=(), network=True, env=None, hide=(), **popen):
    """Start `argv` behind the wall. `tmp` is its folder for temporary files."""
    real = [os.path.realpath(w) for w in list(write) + [tmp]]
    os.makedirs(real[-1], exist_ok=True)
    text = profile(real, [os.path.realpath(s) for s in sockets], network, [os.path.realpath(h) for h in hide])
    session = {k: v for k, v in os.environ.items() if not DROP.match(k)}
    session.update(env or {}, TMPDIR=real[-1], CLAUDE_CODE_TMPDIR=real[-1], TMPPREFIX=os.path.join(real[-1], 'zsh'))
    return subprocess.Popen(['/usr/bin/sandbox-exec', '-p', text] + list(argv), cwd=cwd, env=session, **popen)


_lib = None


def walled(pid, path):
    """True when the kernel refuses a write of `path` by process `pid`."""
    global _lib
    if _lib is None:
        _lib = ctypes.CDLL('/usr/lib/system/libsystem_sandbox.dylib')
        _lib.sandbox_check.restype = ctypes.c_int
        _lib.sandbox_check.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    return _lib.sandbox_check(pid, b'file-write-data', 1 | 0x40000000,
                              ctypes.c_char_p(os.path.realpath(path).encode())) == 1
