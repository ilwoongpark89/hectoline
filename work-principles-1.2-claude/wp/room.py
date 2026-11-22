"""The room of a product at one commit: open it for a look, run a command in it.

Each run here is behind the wall or in a container of its own, on a copy.
So a thing that the author wrote never runs with the power to write the kept
state. `Host` holds a work whose product is the files of its canon. `Box`
holds a work whose product lives in a container.
"""
import collections
import hashlib
import os
import re
import shutil
import subprocess
import time

from . import wall
from .relay import Bridge

BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), 'bin')
LEFT = re.compile(r'^Left:\s*(.*?)(?:\s+—\s.*)?$', re.M)
CAP = 16 * 1024 * 1024


class Host:
    def __init__(self, keep):
        self.keep, self.hide = keep, keep.conf().get('hide', ())

    def mark(self, commit, needed=()):
        """A change entered. The canon holds each state of this kind of work."""

    def start(self, argv, folder, cwd='', network=True, env=None, **popen):
        """Start `argv` behind the wall. It can write `folder` alone."""
        cwd = os.path.realpath(os.path.join(folder, cwd))
        return wall.start(argv, cwd=cwd, write=[folder, wall.agent_folder(cwd)], tmp=os.path.join(folder, 'tmp'),
                          network=network, hide=self.hide, env=env, **popen)

    def open(self, commit, folder):
        """Put the product of `commit` in the new folder `folder/product`. Returns the words for a brief."""
        os.mkdir(os.path.join(folder, 'product'))
        tar = self.keep.git('archive', '--format=tar', commit, check=False).stdout
        subprocess.run(['/usr/bin/tar', '-x', '-C', os.path.join(folder, 'product')], input=tar, check=True)

    where = '`product/` is a copy of the product at the commit. You can change the copy.'
    author = '- The product is this folder. It is a Git repository. `STATE.md` is the page: it is no part of the product.'

    def run(self, commit, command, seconds=600, asks=False):
        """Run a shell command on the product of `commit`, with no network. Returns (exit or None, output)."""
        folder = os.path.join(self.keep.jail, 'run-%d' % time.monotonic_ns())
        os.makedirs(folder)
        self.open(commit, folder)
        try:
            p = self.start(['/bin/sh', '-c', command], folder, 'product', network=False, env={'WP_REF': self.keep.ref},
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           start_new_session=True)
            try:
                out = p.communicate(timeout=seconds)[0]
                return p.returncode, out[:CAP]
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, 9)
                return None, p.communicate()[0][:CAP]
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def drop(self, folder):
        shutil.rmtree(folder, ignore_errors=True)


def docker(*args, data=None, check=True):
    r = subprocess.run(['docker'] + list(args), input=data, capture_output=True)
    if check and r.returncode:
        raise RuntimeError('docker %s: %s' % (args[0], r.stderr.decode('utf-8', 'replace').strip()))
    return r


class Box:
    """The room of a work in a container. The operator names the container."""

    def __init__(self, keep):
        conf = keep.conf()
        self.keep, self.container, self.workdir, self.hide = keep, conf['container'], conf['workdir'], conf.get('hide', ())
        self.tag = 'wp12-' + re.sub(r'[^a-z0-9]', '', os.path.basename(keep.jail).lower())
        self.bridges = {}
        self.author = ('- The product lives in a Linux container, in the folder `%s`. It is a Git repository. Your shell on this '
                       'host is a relay alone.\n- Run a command there: `wp x COMMAND`. Example: `wp x sh -c \'ls -la && cat notes.txt\'`.\n'
                       '- Write a file there: write it in your folder here, then `wp x sh -c \'cat > %s/NAME\' < NAME`. '
                       'The `wp` commands run Git there for you.' % (self.workdir, self.workdir))
        self.where = ('The product lives in a container at the commit, in `%s`. Run a command there: '
                      '`wp x COMMAND`. Write a file there: `wp x sh -c \'cat > PATH\' < FILE`. '
                      'It is a copy, you can change it.' % self.workdir)

    def image(self, commit):
        return '%s:%s' % (self.tag, commit[:12])

    def mark(self, commit, needed=()):
        """Keep the state of the container as the image of `commit`. Drop each image that no look can ask for."""
        docker('commit', self.container, self.image(commit))
        keep = {self.image(c) for c in set(needed) | {commit}}
        old = [t for t in docker('images', '--format', '{{.Repository}}:{{.Tag}}', self.tag).stdout.decode().split() if t not in keep]
        if old:
            docker('rmi', *old, check=False)

    def _box(self, commit, name, network, asks=False):
        if docker('image', 'inspect', self.image(commit), check=False).returncode:
            if not asks:
                raise RuntimeError('the image of commit %s is gone' % commit[:12])
            docker('commit', self.container, self.image(commit))  # it asks for entry: its state is the author's container now
        box = '%s-%s' % (self.tag, name)
        docker('rm', '-f', box, check=False)
        docker('run', '-d', '--name', box, '--entrypoint', 'sleep', *([] if network else ['--network', 'none']),
               self.image(commit), 'infinity')
        return box

    def start(self, argv, folder, cwd='', network=True, env=None, **popen):
        """Start `argv` on the host behind the wall. Its bridge reaches no container before `open`."""
        bridge = self.bridges[folder] = Bridge(None, self.workdir, os.path.join(folder, 'box.sock'))
        cwd = os.path.realpath(os.path.join(folder, cwd))
        env = dict(env or {}, WP_BOX=bridge.listen(), PATH=BIN + ':' + os.environ.get('PATH', ''))
        return wall.start(argv, cwd=cwd, write=[folder, wall.agent_folder(cwd)], tmp=os.path.join(folder, 'tmp'),
                          sockets=[bridge.path], network=network, env=env, hide=self.hide, **popen)

    def open(self, commit, folder):
        self.bridges[folder].container = self._box(commit, os.path.basename(folder), True)

    def run(self, commit, command, seconds=600, asks=False):
        """Run a shell command in a container of `commit`, with no network. Returns (exit or None, output).
        `asks`: the commit asks for entry, the keeper holds no state of it yet."""
        box = self._box(commit, 'run-%s' % commit[:12], False, asks)
        try:
            if os.path.isdir(self.keep.ref):
                docker('cp', self.keep.ref + '/.', box + ':/wp-ref')
            r = subprocess.run(['docker', 'exec', '-w', self.workdir, '-e', 'WP_REF=/wp-ref', box, 'sh', '-c', command],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=seconds)
            return r.returncode, r.stdout[:CAP]
        except subprocess.TimeoutExpired as e:
            return None, (e.stdout or b'')[:CAP]
        finally:
            docker('rm', '-f', box, check=False)

    def drop(self, folder):
        bridge = self.bridges.pop(folder, None)
        if bridge:
            bridge.close()
            if bridge.container:
                docker('rm', '-f', bridge.container, check=False)
        shutil.rmtree(folder, ignore_errors=True)

    def clean(self):
        """Remove each image that this work kept."""
        tags = docker('images', '-q', self.tag, check=False).stdout.decode().split()
        if tags:
            docker('rmi', '-f', *sorted(set(tags)), check=False)


def prove(room, old, new, command, record):
    """Run one proof command on both commits. Equal output is the proof of the same behavior."""
    if not command:
        return {'equal': False, 'why': 'the page names no proof: add the line `Proof: COMMAND`'}
    began, outs = time.time(), []
    for commit in (old, new):
        code, out = room.run(commit, command, asks=commit == new)
        if code != 0:
            return {'equal': False, 'seconds': int(time.time() - began), 'why': 'the proof exits %s at %s: %s' % (
                code, commit[:12], out.decode('utf-8', 'replace')[-300:])}
        outs.append(out)
    before, after = (collections.Counter(o.splitlines()) for o in outs)
    left = collections.Counter(x.strip().encode() for x in LEFT.findall(record))
    gone, came = before - after, after - before
    fact = {'seconds': int(time.time() - began), 'command': command}
    if came or gone - left:
        show = [b'+ ' + x for x in came][:5] + [b'- ' + x for x in gone - left][:5]
        return dict(fact, equal=False, why='the proof differs: ' + b' | '.join(show).decode('utf-8', 'replace'))
    return dict(fact, equal=True, bytes=len(outs[0]), sha256=hashlib.sha256(outs[0]).hexdigest(),
                left=[x.decode('utf-8', 'replace') for x in gone.elements()])


def of(keep):
    """The room that the operator fixed for this work."""
    return Box(keep) if keep.conf().get('container') else Host(keep)
