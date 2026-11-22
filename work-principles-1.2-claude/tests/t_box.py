"""Tries of a work in a container: the relay, the image of each commit, the proof, the reference, the look."""
import os
import socket
import subprocess
import sys

import harness
from harness import Work

IMAGE = 'wp12-try-box:1'
RECORD = 'printf "The look.\\nOne file, one home.\\n" | wp restructure "Nothing to restructure"'
ENTER = 'wp x sh -c "echo %s >> code.txt" && wp enter "%s"'


def docker(*args, **kw):
    return subprocess.run(['docker'] + list(args), capture_output=True, text=True, **kw)


class Box(Work):
    """A scratch work whose product lives in the folder /work of a scratch container."""

    def __init__(self, **kw):
        if docker('info').returncode:
            raise RuntimeError('Docker does not run, so this try cannot run')
        if docker('image', 'inspect', IMAGE).returncode:
            assert docker('build', '-q', '-t', IMAGE, '-', input='FROM alpine:3.20\nRUN apk add --no-cache git\n').returncode == 0
        super().__init__(**kw)
        self.box = 'wp12-try-%d-%s' % (os.getpid(), os.path.basename(self.base)[-6:].lower().replace('_', 'x'))
        assert docker('run', '-d', '--name', self.box, '--entrypoint', 'sleep', IMAGE, 'infinity').returncode == 0
        self.inside('mkdir /work && cd /work && git init -q -b main . && git config user.email a@a && git config user.name a')

    def inside(self, script):
        return docker('exec', '-w', '/', self.box, 'sh', '-c', script).stdout

    def session(self, script, free=False, env=None, extra=()):
        return super().session(script, free, env, ('--box', self.box, '--workdir', '/work'))

    def close(self):
        from wp import room
        room.Box(self.keep()).clean() if os.path.exists(self.kept) else None
        docker('rm', '-f', self.box)
        for name in docker('ps', '-aq', '--filter', 'name=wp12-demo').stdout.split():
            docker('rm', '-f', name)
        super().close()


def t_box_work():
    w = Box(proof='cat code.txt')
    w.reference = 'sh $WP_REF/check.sh'
    w.ref = os.path.join(w.base, 'reference')
    os.makedirs(w.ref)
    with open(os.path.join(w.ref, 'check.sh'), 'w') as f:
        f.write('grep -q one code.txt && echo "pass line 1"; grep -q one code.txt\n')
    w.reviewer(before='import subprocess; early_x = subprocess.run(["wp", "x", "cat", "code.txt"], capture_output=True, text=True)',
               body='late = subprocess.run(["wp", "x", "cat", "code.txt"], capture_output=True, text=True)\n'
                    'print("EARLY", early_x.returncode, early_x.stderr.strip(), "LATE", late.returncode, late.stdout.split())\n'
                    'print("STATE", subprocess.run(["wp", "x", "ls", "/entered.txt", "/late.txt"], capture_output=True, text=True).stdout.split())')
    out = w.session('wp plan; wp x touch /entered.txt; %s; wp x sh -c "echo dirty >> code.txt; echo x > stray.txt; touch /late.txt"; '
                    'wp done' % (ENTER % ('one', 'Line one')))
    assert 'entered: plan' in out and 'entered: unit' in out and ', 1 pieces' in out, out
    text = w.keep().look('done-1')
    assert "EARLY 125 the product is not open yet: write cases.md first LATE 0 ['one']" in text, text
    assert "STATE ['/entered.txt']" in text, text
    images = docker('images', '--format', '{{.Tag}}', 'wp12-' + os.path.basename(w.keep().jail).replace('-', '')).stdout.split()
    assert images == [w.keep().tip()[:12]], 'one image stays, the one of the tip: %s' % images
    r = w.result()
    assert r['done'] and 'pass line 1' in w.keep().read('runs', w.events('reference')[-1]['run']), r
    assert 'dirty' in w.inside('cat /work/code.txt'), 'the container of the author keeps its own state'
    docker('rmi', '-f', 'wp12-%s:%s' % (os.path.basename(w.keep().jail).replace('-', ''), w.keep().tip()[:12]))
    w.write('STATE.md', '# State\n\nGoal: a demo.\nProof: `cat code.txt`\n\n## Answers\n- done-1: nothing.\n')
    w.session('wp done')
    end = w.events('look-end')[-1]
    assert not end['ok'] and 'is gone' in end['why'], 'a lost state of a commit is a kept failure, never the state of the author: %s' % end
    return 'a work in a container: the relay opens after the cases, the look and the reference see the commit alone'


def t_box_restructure_proof_runs_with_no_network():
    w = Box(proof='cat code.txt; (wget -q -T 3 -O /dev/null http://example.com) 2>/dev/null; echo "net=$?"',
            before='time.sleep(4) if "restructure entered" in brief else None')
    out = w.session('wp plan; %s; %s; %s; %s' % (ENTER % ('one', 'Line one'), RECORD, ENTER % ('two', 'Line two'),
                                                    'wp x sh -c "sed -i 1d code.txt"; git=1; ' + RECORD.replace('Nothing', 'Line one left')))
    assert out.count('entered: restructure') == 1 and 'the proof differs: - one' in out, out
    proof = w.events('restructure')[0]['proof']
    import hashlib
    assert proof['equal'] and proof['sha256'] == hashlib.sha256(b'one\nnet=1\n').hexdigest(), proof
    look = [e for e in w.events('look-end') if e['point'] == 'restructure'][-1]
    assert look['ok'], 'the look at the restructure saw its commit while a later unit entered: %s' % look['why']
    return 'the proof of a restructure runs in a container of each commit, with no network'


def t_stdin_that_never_ends():
    w = Box()
    a, b = socket.socketpair()
    e = dict(os.environ, WP_KEEPER=w.keeper, WP_REVIEWER='%s %s' % (sys.executable, w.fake))
    cmd = [sys.executable, harness.WP, 'open', w.dir, '--order', os.path.join(w.base, 'order.txt'), '--kind', 'code',
           '--box', w.box, '--workdir', '/work', '--', '/bin/sh', '-c', 'wp x echo reached; wp plan']
    r = subprocess.run(cmd, stdin=a, capture_output=True, text=True, env=e, timeout=120)
    a.close(), b.close()
    assert 'reached' in r.stdout and 'entered: plan' in r.stdout, r.stdout + r.stderr
    return 'a socket as the input of the relay does not hang it'
