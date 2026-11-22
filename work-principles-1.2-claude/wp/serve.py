"""Receive the requests of the author side. Each byte of a request is hostile input.

The server holds one work. A request names no path. A change arrives as bytes
on the socket, the answer leaves on the same socket. The server writes in the
keeper folder alone. Looks run beside it.
"""
import json
import os
import re
import socket
import struct
import threading
import time

from . import entry, look, order, page, result, room as rooms, wall

HEAD_MAX = 1 << 18
BODY_MAX = 1 << 31
PEERPID = 2
CHANGES = ('plan', 'unit', 'restructure')
TOOL = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
PROOF = re.compile(r'^Proof:\s*`?(.+?)`?\s*$', re.M)


class Server:
    def __init__(self, keep):
        self.keep, self.room, self.path = keep, rooms.of(keep), keep.sock
        self.running, self.confirming = {}, threading.Lock()

    def listen(self):
        os.makedirs(os.path.dirname(self.path), mode=0o700, exist_ok=True)
        if os.path.lexists(self.path):
            os.unlink(self.path)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(self.path)
        self.sock.listen(8)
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
        try:
            conn.settimeout(120)
            pid = struct.unpack('i', conn.getsockopt(0, PEERPID, 4))[0]
            walled = wall.walled(pid, self.keep.root)
            head = json.loads(_read(conn, struct.unpack('>I', _read(conn, 4))[0]))
            answer = self.answer(conn, head if isinstance(head, dict) else {}, walled)
        except Exception as e:  # a bad request ends its own connection alone
            answer = {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)}
        try:
            raw = json.dumps(answer, ensure_ascii=False).encode()
            conn.sendall(struct.pack('>I', len(raw)) + raw)
        except OSError:
            pass
        conn.close()

    def answer(self, conn, head, walled):
        op, key = head.get('op'), self._page(head.get('page'))
        if op in CHANGES:
            return self.change(conn, op, int(head.get('size', -1)), walled, key)
        if op == 'done':
            return self.done(key)
        if op == 'order':
            return {'ok': True, 'text': order.brief(self.keep.order(), TOOL, self.room.author, self.keep.conf().get('reference'))}
        if op == 'page':
            return {'ok': True, 'text': page.render(self.keep), 'tip': self.keep.tip()}
        if op == 'look' and head.get('name'):
            return self.read(str(head['name']), bool(head.get('wait')))
        if op == 'look':
            names = [self.start(*due) for due in self.due()]
            return {'ok': True, 'text': 'Due looks: %s. Running: %s.' % (
                ', '.join(names) or 'none', ', '.join(sorted(self.running.values())) or 'none')}
        return {'ok': False, 'error': 'no such request'}

    def _page(self, text):
        """Keep the page that came with a request. Returns the key of the newest page."""
        with self.keep.lock:
            last = (self.keep.events('page') or [{}])[-1].get('page')
            if isinstance(text, str) and text.strip() and self.keep.page(text) != last:
                last = self.keep.log('page', page=self.keep.page(text))['page']
        return last

    def change(self, conn, op, size, walled, key):
        if not 0 < size < BODY_MAX:
            return {'ok': False, 'error': 'a change carries its bundle'}
        fd, path = self.keep.temp('.bundle')
        try:
            with os.fdopen(fd, 'wb') as f:
                left = size
                while left:
                    chunk = conn.recv(min(left, 1 << 20))
                    if not chunk:
                        return {'ok': False, 'error': 'the bundle stopped early'}
                    f.write(chunk)
                    left -= len(chunk)
            with self.keep.lock:
                return self.judge(path, op, walled, key)
        finally:
            os.unlink(path)

    def judge(self, path, op, walled, key):
        text = self.keep.read('pages', key + '.md') if key else ''
        proof = (PROOF.findall(text) or [None])[-1]
        try:
            fact = entry.take(self.keep, path, op, walled, key,
                              lambda old, new, record: rooms.prove(self.room, old, new, proof, record))
        except entry.Refused as r:
            return {'ok': False, 'refused': r.gate, 'detail': r.detail}
        self.room.mark(fact['commit'], [job[1] for job in self.running] + [due[1] for due in self.due()])
        point = {'plan': 'first', 'restructure': 'restructure'}.get(fact['kind'])
        return {'ok': True, 'kind': fact['kind'], 'commit': fact['commit'], 'size': fact.get('size'),
                'since': len(entry.since(self.keep)),
                'look': self.start(point, fact['commit'], fact.get('answers', ())) if point else None}

    def done(self, key):
        """The author asks for the results of the tip: first the run of the reference, then the look."""
        tip = self.keep.tip()
        if not tip or not entry.first_stands(self.keep):
            return {'ok': False, 'error': 'the work has no plan with a first look yet'}
        with self.confirming:
            ref = result.confirm(self.room, self.keep, tip)
        if ref['status'] == 'refused':
            tail = self.keep.read('runs', ref['run'])[-3000:]
            return {'ok': True, 'look': None, 'text': '%s\nNo look starts for a product that its reference refuses. '
                    'The run of the reference:\n%s' % (result.line(result.of(self.keep, tip)), tail)}
        return {'ok': True, 'look': self.start('done', tip, (), key)}

    def due(self):
        """Points whose look does not stand: the first, each restructure."""
        ok = {(e['point'], e['commit']) for e in self.keep.events('look-end') if e['ok']}
        keys = [('first', e['commit'], ()) for e in self.keep.events('plan')]
        keys += [('restructure', e['commit'], tuple(e['answers'])) for e in self.keep.events('restructure')]
        return [k for k in keys if k[:2] not in ok]

    def start(self, point, commit, answers=(), key=None):
        """Start a look for a point, unless one runs or stands for it. Returns its name."""
        job = (point, commit, key if point == 'done' else None)
        with self.keep.lock:
            if job in self.running:
                return self.running[job]
            for e in self.keep.events('look-end'):
                if e['ok'] and (e['point'], e['commit'], e['page'] if point == 'done' else None) == job:
                    return e['name']
            name = self.running[job] = look.begin(self.keep, point, commit, answers, key)
        threading.Thread(target=self._look, args=(name, job), daemon=True).start()
        return name

    def _look(self, name, job):
        try:
            look.run(self.keep, self.room, name)
        finally:
            self.running.pop(job, None)

    def read(self, name, wait):
        while wait and name in self.running.values():
            time.sleep(0.5)
        text = self.keep.look(name)
        if text is None:
            return {'ok': False, 'error': 'no such look', 'running': sorted(self.running.values())}
        tip = self.keep.tip()
        return {'ok': True, 'text': text + '\n' + result.line(result.of(self.keep, tip)),
                'reviewed': bool(result.of(self.keep, tip)['reviewed'])}

    def idle(self):
        return not self.running

    def close(self):
        """The session ended: the socket leaves."""
        self.sock.close()
        if os.path.lexists(self.path):
            os.unlink(self.path)


def _read(conn, n):
    if n > HEAD_MAX:
        raise ValueError('request too long')
    data = b''
    while len(data) < n:
        chunk = conn.recv(n - len(data))
        if not chunk:
            raise ValueError('request stopped early')
        data += chunk
    return data
