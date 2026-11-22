"""The commands of the author side. They speak to the keeper through one socket.

Each request carries the page of the author, `STATE.md` of the session
folder. The page stands beside the product: it is no part of a unit.
"""
import json
import os
import shlex
import socket
import struct
import subprocess
import sys

GIT = shlex.split(os.environ.get('WP_GIT', 'git'))
PRODUCT = ['--', '.', ':(exclude)STATE.md']


def git(*args, check=True, binary=False):
    r = subprocess.run(GIT + list(args), capture_output=True)
    if check and r.returncode:
        sys.exit('git %s: %s' % (args[0], r.stderr.decode('utf-8', 'replace').strip()))
    return r.stdout if binary else r.stdout.decode('utf-8', 'replace').strip()


def ask(head, body=b''):
    """Send one request with the page. Returns the answer of the keeper."""
    path = os.environ.get('WP_SOCK')
    if not path:
        sys.exit('WP_SOCK is not set: no keeper serves this session')
    try:
        with open('STATE.md', encoding='utf-8', errors='replace') as f:
            head = dict(head, page=f.read()[:60000])
    except OSError:
        pass
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(path)
    raw = json.dumps(dict(head, size=len(body))).encode()
    s.sendall(struct.pack('>I', len(raw)) + raw + body)
    n = struct.unpack('>I', _read(s, 4))[0]
    return json.loads(_read(s, n))


def _read(s, n):
    data = b''
    while len(data) < n:
        chunk = s.recv(n - len(data))
        if not chunk:
            sys.exit('the keeper closed the connection')
        data += chunk
    return data


def send(op, base):
    """Send the commits after `base` as one change. Returns the answer."""
    spec = ['HEAD'] if base is None else ['HEAD', '^' + base]
    return ask({'op': op}, git('bundle', 'create', '-', *spec, binary=True))


def report(answer):
    if answer.get('ok'):
        note = ', %d pieces' % answer['size'] if answer.get('size') is not None else ''
        print('entered: %s %s%s. Units since the last restructure: %s of 10.' % (
            answer['kind'], answer['commit'][:12], note, answer.get('since')))
    elif answer.get('refused'):
        print('REFUSED by the gate %s: %s' % (answer['refused'], answer['detail']))
    else:
        print('ERROR: %s' % answer.get('error'))
    if answer.get('look'):
        print('A look started: %s. Read it with: wp look %s --wait' % (answer['look'], answer['look']))
    return 0 if answer.get('ok') else 1


def commit(message, allow_empty=False):
    git('add', '-A', *PRODUCT)
    r = subprocess.run(GIT + ['commit', '-q', '-m', message] + ['--allow-empty'] * allow_empty, capture_output=True)
    return r.returncode == 0


def dirty():
    return git('status', '--porcelain', *PRODUCT) != ''


def _tip():
    tip = ask({'op': 'page'})['tip']
    if not tip:
        sys.exit('The work has no plan yet: write the page STATE.md, then send `wp plan`.')
    return tip


def plan(args):
    """wp plan: send the page before the first unit. The first look starts."""
    if not os.path.exists('STATE.md'):
        sys.exit('write the page STATE.md in this folder first')
    if git('rev-parse', '--verify', '-q', 'HEAD', check=False) == '' or dirty():
        commit('The state before the first unit', allow_empty=True)
    answer = send('plan', None)
    return report(answer) or look([answer['look'], '--wait'])


def enter(args):
    """wp enter PURPOSE [--fixes LINE]: one unit."""
    purpose, fixes = _flag(args, '--fixes')
    if len(purpose) != 1:
        sys.exit('usage: wp enter "the one purpose of this unit" [--fixes O3]')
    tip = _tip()
    if not dirty() and git('rev-parse', '--verify', '-q', 'HEAD', check=False) == (tip or ''):
        print('Nothing to enter: the product did not change. The page went to the keeper with this request.')
        return 1
    made = dirty() and commit(purpose[0] + ('\n\nFixes: %s' % fixes if fixes else ''))
    answer = send('unit', tip)
    if not answer.get('ok') and made:
        git('reset', '-q', '--soft', 'HEAD~1')
        print('Your commit was taken back. The changes stay staged.')
    return report(answer)


def restructure(args):
    """wp restructure TITLE < record: the commits of the copy land whole, with the record."""
    record = sys.stdin.read().strip()
    if len(args) != 1 or not record:
        sys.exit('usage: wp restructure "title" < record.md')
    tip = _tip()
    commit('%s\n\n%s' % (args[0], record), allow_empty=True)
    answer = send('restructure', tip)
    if not answer.get('ok'):
        git('reset', '-q', '--soft', 'HEAD~1')
        print('The record commit was taken back. Earlier commits of the copy stay.')
    return report(answer)


def done(args):
    """wp done: ask for the results of the tip. Exit 0 when the tip is reviewed."""
    answer = ask({'op': 'done'})
    if not answer.get('ok') or not answer.get('look'):
        print(answer.get('text') or 'ERROR: %s' % answer.get('error'))
        return 1
    print('The look %s reads the tip. If your shell stops this wait, run: wp look %s --wait' % (
        answer['look'], answer['look']))
    return look([answer['look'], '--wait'])


def show_order(args):
    """wp order: print the brief of the author with the bound order."""
    print(ask({'op': 'order'})['text'])
    return 0


def show_page(args):
    print(ask({'op': 'page'})['text'])
    return 0


def look(args):
    """wp look [NAME] [--wait]: print one look. With no name: start each look that is due."""
    names = [a for a in args if not a.startswith('--')]
    answer = ask({'op': 'look', 'name': names[0] if names else '', 'wait': '--wait' in args})
    print(answer.get('text') or 'ERROR: %s. Running: %s' % (answer.get('error'), answer.get('running')))
    return 0 if answer.get('reviewed', answer.get('ok')) else 1


def _flag(args, flag):
    rest, value, i = [], None, 0
    while i < len(args):
        if args[i] == flag and i + 1 < len(args):
            value, i = args[i + 1], i + 2
        else:
            rest.append(args[i])
            i += 1
    return rest, value


COMMANDS = {'order': show_order, 'plan': plan, 'enter': enter, 'restructure': restructure, 'done': done, 'page': show_page, 'look': look}
