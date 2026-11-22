"""The kept state of one work: its bound order, its canon, its log, its look files.

This module is the one writer of the keeper folder. Each fact of the history
is one line of the log. Each line carries the hash of the line before.
Nothing here opens a path that the author side names. Copies for a look or a
run stand in `jail`, outside the keeper folder.
"""
import hashlib
import json
import os
import re
import subprocess
import threading
import time

NAME = re.compile(r'^[a-z]+-\d+$')
GIT_ENV = {'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_TERMINAL_PROMPT': '0',
           'PATH': '/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin',
           'GIT_AUTHOR_NAME': 'keeper', 'GIT_AUTHOR_EMAIL': 'keeper@wp',
           'GIT_COMMITTER_NAME': 'keeper', 'GIT_COMMITTER_EMAIL': 'keeper@wp'}


class Keep:
    def __init__(self, root):
        self.root = os.path.realpath(root)
        self.canon = os.path.join(self.root, 'canon.git')
        self.logfile = os.path.join(self.root, 'log')
        self.ref = os.path.join(self.root, 'ref')
        tag = '%s-%s' % (os.path.basename(self.root)[:16], hashlib.sha256(self.root.encode()).hexdigest()[:8])
        base = os.path.join('/private/tmp', 'wp12-%d' % os.getuid())
        self.jail = os.path.join(base, 'j', tag)
        self.sock = os.path.join(base, 's', tag)  # short: a socket path has a limit
        self.lock = threading.RLock()

    def create(self, conf, order):
        """Make the folder. The operator fixes `conf` and the bound `order` here, once."""
        for d in ('looks', 'pages', 'runs', 'tmp'):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        if not os.path.exists(self.canon):
            self.git('init', '-q', '--bare', '-b', 'main', self.canon, bare=False)
            self.put('', 'conf.json', json.dumps(conf).encode())
            self.put('', 'order.md', order.encode())
            self.log('opened', conf=conf, order=hashlib.sha256(order.encode()).hexdigest())

    def conf(self):
        return json.loads(self.read('', 'conf.json'))

    def order(self):
        return self.read('', 'order.md')

    def git(self, *args, bare=True, data=None, check=True):
        cmd = ['git'] + (['--git-dir', self.canon] if bare else []) + list(args)
        r = subprocess.run(cmd, input=data, capture_output=True, env=GIT_ENV, cwd=self.root)
        if check and r.returncode:
            raise RuntimeError('git %s: %s' % (args[0], r.stderr.decode('utf-8', 'replace').strip()))
        return r.stdout.decode('utf-8', 'replace').strip() if check else r

    def tip(self):
        r = self.git('rev-parse', '--verify', '-q', 'refs/heads/main', check=False)
        return r.stdout.decode().strip() or None

    def log(self, kind, **fact):
        """Append one fact."""
        with self.lock:
            prev = hashlib.sha256(self._last()).hexdigest()
            row = dict(fact, kind=kind, at=time.strftime('%Y-%m-%d %H:%M:%S'), prev=prev)
            fd = os.open(self.logfile, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o644)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
                f.flush()
                os.fsync(f.fileno())
            return row

    def _last(self):
        try:
            with open(self.logfile, 'rb') as f:
                return f.read().splitlines()[-1]
        except (OSError, IndexError):
            return b''

    def events(self, *kinds):
        try:
            with open(self.logfile, encoding='utf-8') as f:
                rows = [json.loads(x) for x in f if x.strip()]
        except OSError:
            rows = []
        return [r for r in rows if not kinds or r['kind'] in kinds]

    def chain_holds(self):
        """True when each line of the log names the hash of the line before."""
        prev = b''
        with open(self.logfile, 'rb') as f:
            for line in f.read().splitlines():
                if json.loads(line)['prev'] != hashlib.sha256(prev).hexdigest():
                    return False
                prev = line
        return True

    def temp(self, suffix):
        """A new file in the keeper folder. Returns (fd, path)."""
        path = os.path.join(self.root, 'tmp', '%d-%d%s' % (os.getpid(), time.monotonic_ns(), suffix))
        return os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), path

    def put(self, folder, name, data):
        """Write a new file of the keeper folder. An existing name is never written again."""
        path = os.path.join(self.root, folder, name)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        return path

    def read(self, folder, name):
        with open(os.path.join(self.root, folder, name), encoding='utf-8', errors='replace') as f:
            return f.read()

    def page(self, text):
        """Keep one form of the page of the author. Returns its short hash."""
        data = text.encode()[:1 << 16]
        key = hashlib.sha256(data).hexdigest()[:12]
        if not os.path.exists(os.path.join(self.root, 'pages', key + '.md')):
            self.put('pages', key + '.md', data)
        return key

    def look(self, name):
        """The text of one look file, complete or failed, or None."""
        for suffix in ('.md', '.failed.md'):
            if NAME.match(name or '') and os.path.exists(os.path.join(self.root, 'looks', name + suffix)):
                return self.read('looks', name + suffix)
        return None
