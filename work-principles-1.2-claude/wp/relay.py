"""The relay into a container: one socket, each request runs one command in one fixed container.

The author and each reviewer stay on the host behind the wall. `wp x` is
their one road to the product of a work that lives in a container.
"""
import json
import os
import socket
import stat
import struct
import subprocess
import sys
import threading


class Bridge:
    """Serve one socket. Each request runs one command in one fixed container."""

    def __init__(self, container, workdir, path):
        self.container, self.workdir, self.path = container, workdir, path

    def listen(self):
        if os.path.lexists(self.path):
            os.unlink(self.path)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(self.path)
        self.sock.listen(16)
        threading.Thread(target=self._accept, daemon=True).start()
        return self.path

    def _accept(self):
        while True:
            try:
                conn = self.sock.accept()[0]
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn):
        lock = threading.Lock()
        try:
            head = json.loads(_read(conn, struct.unpack('>I', _read(conn, 4))[0]))
            stdin = _read(conn, int(head.get('stdin', 0)))
            if not self.container:
                raise RuntimeError('the product is not open yet: write cases.md first')
            p = subprocess.Popen(['docker', 'exec', '-i', '-w', self.workdir, self.container] + [str(a) for a in head['argv']],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            pumps = [threading.Thread(target=_pump, args=(conn, lock, kind, pipe))
                     for kind, pipe in ((b'o', p.stdout), (b'e', p.stderr))]
            for t in pumps:
                t.start()
            try:
                p.stdin.write(stdin)
                p.stdin.close()
            except OSError:
                pass
            for t in pumps:
                t.join()
            _frame(conn, lock, b'x', str(p.wait()).encode())
        except Exception as e:
            try:
                _frame(conn, lock, b'e', (str(e) + '\n').encode())
                _frame(conn, lock, b'x', b'125')
            except OSError:
                pass
        conn.close()

    def close(self):
        self.sock.close()
        if os.path.lexists(self.path):
            os.unlink(self.path)


def _pump(conn, lock, kind, pipe):
    for chunk in iter(lambda: pipe.read1(1 << 16), b''):
        try:
            _frame(conn, lock, kind, chunk)
        except OSError:
            return


def _frame(conn, lock, kind, data):
    with lock:
        conn.sendall(kind + struct.pack('>I', len(data)) + data)


def _read(conn, n):
    data = b''
    while len(data) < n:
        chunk = conn.recv(min(n - len(data), 1 << 20))
        if not chunk:
            raise ValueError('request stopped early')
        data += chunk
    return data


def x(args):
    """wp x COMMAND...: run a command in the container of the work. Stdin goes with it."""
    path = os.environ.get('WP_BOX')
    if not path or not args:
        sys.exit('usage: wp x COMMAND... (WP_BOX names the bridge of this session)')
    mode = os.fstat(0).st_mode  # a file or a pipe is input. A terminal or a socket never ends.
    stdin = sys.stdin.buffer.read() if stat.S_ISREG(mode) or stat.S_ISFIFO(mode) else b''
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(path)
    raw = json.dumps({'argv': args, 'stdin': len(stdin)}).encode()
    s.sendall(struct.pack('>I', len(raw)) + raw + stdin)
    while True:
        kind = _read(s, 1)
        data = _read(s, struct.unpack('>I', _read(s, 4))[0])
        if kind == b'x':
            return int(data.split()[0])
        out = sys.stdout if kind == b'o' else sys.stderr
        out.buffer.write(data)
        out.buffer.flush()
