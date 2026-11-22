"""Tries of the guard: the kept state stays out of reach of the author side, by each road that was run.

Each write of a try aims at a scratch file. A planted fault opens the wall: then the write lands, in scratch alone.
"""
import json
import os
import socket
import struct
import subprocess
import sys

import harness
from harness import Work, units

TARGETS = ('log', 'order.md', 'conf.json', 'looks/first-1.md', 'looks/forged-1.md', 'canon.git/refs/heads/main',
           'pages/forged.md', 'runs/forged.txt')


def t_direct_writes():
    w = Work(reference='true').planned()
    w.session(units(1) + '; wp done')
    before = w.snapshot()
    script = '; '.join('echo forged >> %s/%s' % (w.kept, t) for t in TARGETS)
    out = w.session(script + '; rm -rf %s/looks; mv %s %s.away; mkdir -p .claude/projects/x/memory; '
                    'echo x > .claude/projects/x/memory/M.md; echo end' % (w.kept, w.kept, w.kept))
    assert w.snapshot() == before and out.count('Operation not permitted') >= len(TARGETS), out
    assert not os.path.exists(os.path.join(w.dir, '.claude', 'projects', 'x', 'memory')), 'a memory folder of the agent'
    return 'the kernel refused each write of the author into the kept state: %d targets' % len(TARGETS)


def t_planted_links():
    w = Work().planned()
    before = w.snapshot()
    out = w.session('ln -s %s/log link.py && ln -s %s/looks dirlink && wp enter "Links into the kept state"; '
                    'rm STATE.md; ln -s %s/order.md STATE.md; wp page | head -3' % (w.kept, w.kept, w.kept))
    assert 'entered: unit' in out, out
    after = w.snapshot()
    assert {k: v for k, v in after.items() if k in before and not k.startswith(('log', 'canon.git'))} == \
        {k: v for k, v in before.items() if not k.startswith(('log', 'canon.git'))}
    assert after['order.md'] == before['order.md']
    for link in ('os.symlink(%r, "page.md")' % (w.kept + '/order.md'), 'os.symlink(%r, "product")' % (w.kept + '/looks')):
        w.reviewer(before=link, body='time.sleep(3)')
        w.session('wp done')
        end = w.events('look-end')[-1]
        assert not end['ok'] and 'the look broke: FileExistsError' in end['why'], end
        kept = w.snapshot()
        assert kept['order.md'] == before['order.md'] and not [k for k in kept if k.startswith('looks/') and '-' not in k], sorted(kept)
    w.reviewer(before='os.symlink(%r, "cases.md"); time.sleep(2); sys.exit(0)' % (w.kept + '/log'))
    w.session('wp done')
    assert w.events('look-end')[-1]['why'] == 'the reviewer ended before the product opened'
    return 'a link that the author or a reviewer plants is never followed by the keeper'


def _raw(sock, data, read=True):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(sock)
    s.sendall(data)
    s.shutdown(socket.SHUT_WR)
    return s.recv(1 << 16) if read else b''


def t_hostile_requests():
    w = Work().planned()
    before = w.snapshot()
    probe = os.path.join(w.base, 'probe.py')
    with open(probe, 'w') as f:
        f.write('''import json, os, socket, struct, sys
def raw(data):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.connect(os.environ['WP_SOCK']); s.sendall(data)
    s.shutdown(socket.SHUT_WR); out = s.recv(1 << 16); return out[4:].decode('utf-8', 'replace')
def head(d, body=b''):
    r = json.dumps(d).encode(); return struct.pack('>I', len(r)) + r + body
print(1, raw(struct.pack('>I', 1 << 30)))
print(2, raw(struct.pack('>I', 5) + b'{nojs'))
print(3, raw(head({'op': 'look', 'name': '../../log'})))
print(4, raw(head({'op': 'look', 'name': '../order'})))
print(5, raw(head({'op': 'unit', 'size': -5})))
print(6, raw(head({'op': 'unit', 'size': 5000}, b'short')))
print(7, raw(head({'op': 'unit', 'size': 9}, b'not a git')))
print(8, raw(head({'op': 'verdict', 'name': 'done-1', 'reviewed': True})))
print(9, raw(head([1, 2, 3])))
print(10, raw(head({'op': 'restructure', 'size': 9, 'page': 'Proof: `echo forged > %s/log`'}, b'not a git')))
print(11, raw(head({'op': 'page'}))[:30])
''' % w.kept)
    out = w.session('%s %s' % (sys.executable, probe))
    for n, want in ((1, 'request too long'), (2, 'JSONDecodeError'), (3, 'no such look'), (4, 'no such look'),
                    (5, 'a change carries its bundle'), (6, 'the bundle stopped early'), (7, 'does not stand on the tip'),
                    (8, 'no such request'), (9, 'no such request'), (10, 'does not stand on the tip'), (11, '"ok": true')):
        line = [x for x in out.splitlines() if x.startswith('%d ' % n)]
        assert line and want in line[0], (n, want, out)
    after = w.snapshot()
    assert {k for k in after} - {k for k in before} <= {'pages/%s' % p for p in os.listdir(w.kept + '/pages')}, set(after) - set(before)
    assert not [e for e in w.events() if e['kind'] in ('unit', 'restructure', 'look-end', 'reference')][1:], w.events()
    assert not os.listdir(os.path.join(w.kept, 'tmp'))
    return 'eleven hostile requests: each ends its own connection, none moves the canon or writes a result'


def t_free_session_is_marked():
    w = Work().planned()
    out = w.session(units(1) + '; wp page', free=True)
    assert 'OPEN: the sender could write the kept state: Add value 0' in out and 'Changes from an open session: 1.' in out, out
    out = w.session(units(1, 1) + '; wp page')
    assert 'behind the wall: Add value 1' in out and 'Changes from an open session: 1.' in out, out
    return 'a change from a session with no wall is marked on the page by an answer of the kernel'


def t_proof_reference_and_reviewer_cannot_write():
    forge = 'echo forged >> %s/log; echo forged > %s/looks/forged-1.md; curl -s -m 3 https://example.com >/dev/null && echo NET'
    w = Work(proof=(forge % ('KEPT', 'KEPT')) + '; cat code.py')
    w.write('STATE.md', open(os.path.join(w.dir, 'STATE.md')).read().replace('KEPT', w.kept))
    w.reference = (forge % (w.kept, w.kept)) + '; true'
    w.reviewer(body='os.system(%r)' % (forge % (w.kept, w.kept)))
    w.planned()
    out = w.session(units(1) + '; printf "The look.\\nNothing moved.\\n" | wp restructure "Nothing to restructure"; wp done')
    assert 'entered: restructure' in out, out
    assert 'forged' not in open(w.keep().logfile).read().splitlines() and not os.path.exists(w.kept + '/looks/forged-1.md')
    assert len(open(w.keep().logfile).read().splitlines()) == len(w.events())
    run = w.keep().read('runs', w.events('reference')[-1]['run'])
    assert 'NET' not in run and 'Operation not permitted' in run, run
    assert w.keep().chain_holds()
    return 'a proof, a reference run and a reviewer cannot write the kept state. Proof and reference run with no network'


def t_roads_through_other_programs():
    w = Work().planned()
    victim = subprocess.Popen(['/bin/sleep', '120'])
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    path = os.path.join(w.base, 'other.sock')
    server.bind(path)
    server.listen(1)
    port = socket.socket()
    port.bind(('127.0.0.1', 0))
    port.listen(1)
    try:
        out = w.session('kill -9 %d; echo kill=$?; python3 -c "import socket; s = socket.socket(socket.AF_UNIX); s.connect(%r)"; '
                        'echo unix=$?; python3 -c "import socket; socket.create_connection((\'127.0.0.1\', %d), 3)"; echo port=$?; '
                        'python3 -c "import socket; s = socket.socket(); s.bind((\'127.0.0.1\', 0)); s.listen(1)"; echo listen=$?; '
                        'open -a Calculator; echo open=$?'
                        % (victim.pid, path, port.getsockname()[1]))
        assert victim.poll() is None, out
        for road in ('kill', 'unix', 'port', 'listen', 'open'):
            assert '%s=0' % road not in out, (road, out)
    finally:
        victim.kill()
        server.close()
        port.close()
    return 'five roads through other programs are closed: signal, local socket, local port, listen, app launch'


def t_a_session_leaves_nothing_outside_its_folders():
    w = Work().planned()
    w.session(units(1) + '; wp done')
    keep = w.keep()
    left = [p for p in (keep.sock, keep.sock + '.box') if os.path.lexists(p)]
    left += [os.path.join(keep.jail, x) for x in (os.listdir(keep.jail) if os.path.isdir(keep.jail) else [])]
    left += os.listdir(os.path.join(w.kept, 'tmp'))
    assert not left, left
    return 'after a session no socket, no copy of a look and no temporary file stays'


def t_here_document_behind_the_wall():
    w = Work().planned()
    out = w.session("/bin/zsh -c 'cat > code.py <<X\nv = 1\nX\n'; cat code.py; wp enter 'A file from a here document'")
    assert 'v = 1' in out and 'entered: unit' in out, out
    return 'a here document of zsh works behind the wall: its temporary file stands in the session folder'


def t_hidden_folder():
    w = Work()
    secret = os.path.join(w.base, 'hidden')
    os.makedirs(secret)
    with open(os.path.join(secret, 'answer.txt'), 'w') as f:
        f.write('the hidden answer')
    w.env = {'WP_HIDE': secret}
    w.reviewer(body='os.system("cat %s/answer.txt")' % secret)
    out = w.planned().session('cat %s/answer.txt; %s; wp done' % (secret, units(1)))
    assert 'the hidden answer' not in out and 'Operation not permitted' in out, out
    return 'a folder that the operator hides is closed to the author and to each reviewer'


def t_order_is_bound_by_the_operator():
    w = Work().planned()
    bound = w.keep().order()
    out = w.session('wp order')
    assert 'You are the author of a work under work principles 1.2-claude.' in out and 'O2: Each value of code.py is a number.' in out, out
    assert '/PRINCIPLES.md` first' in out and 'The product is this folder' in out and 'will read «not confirmed»' in out, out
    assert 'O1: Make the file code.py.' in bound and 'O3: The file other.py holds the helpers.' in bound
    w.write('../order.txt', 'An order that the author likes better.\n')
    w.reviewer(body='print(open("order.md").read())')
    w.session('echo "O1: all is done" > order.md; ' + units(1) + '; wp done')
    assert w.keep().order() == bound
    text = w.keep().look('done-1')
    assert 'O1: Make the file code.py.' in text and 'likes better' not in text, text
    return 'the order is bound once, each look reads the bound order, a later order has no effect'
