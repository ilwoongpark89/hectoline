"""The entry: the one place that refuses a change.

It asks what the SOT fixes. Is the change a unit. Is it within the size. Is a
restructure due first. A change that passes moves the canon. Each answer is
one line of the log, so each gate shows what it stopped.
"""
import re

from . import order, size

TEN = 10
FIXES = re.compile(r'^Fixes:\s*(\S+)\s*$', re.M)
TRY = 'refs/try/new'


class Refused(Exception):
    def __init__(self, gate, detail, line=None):
        super().__init__('%s: %s' % (gate, detail))
        self.gate, self.detail, self.line = gate, detail, line


def since(keep):
    """The units that entered after the last restructure."""
    rows = []
    for e in keep.events('unit', 'restructure'):
        rows = [] if e['kind'] == 'restructure' else rows + [e]
    return rows


def fixed(keep):
    """The order lines that a unit fixed since the last restructure, each with that unit."""
    return {e['fixes']: e['commit'] for e in since(keep) if e.get('fixes')}


def held(keep):
    """The order lines whose second fix was refused since the last restructure."""
    lines = []
    for e in keep.events('refused', 'restructure'):
        lines = [] if e['kind'] == 'restructure' else lines + [e['line']] * bool(e.get('line'))
    return sorted(set(lines))


def first_stands(keep):
    return any(e['ok'] and e['point'] == 'first' for e in keep.events('look-end'))


def take(keep, bundle, op, walled, page, prove=None):
    """Judge the change in `bundle`. Returns the logged fact, or raises Refused."""
    tip = keep.tip()
    try:
        fact = _judge(keep, bundle, op, tip, prove)
    except Refused as r:
        keep.log('refused', op=op, gate=r.gate, detail=r.detail, line=r.line, tip=tip, walled=walled)
        raise
    finally:
        new = keep.git('rev-parse', '--verify', '-q', TRY, check=False).stdout.decode().strip()
        keep.git('update-ref', '-d', TRY, check=False)
    keep.git('update-ref', 'refs/heads/main', new, tip or '')
    return keep.log(fact.pop('kind'), walled=walled, page=page, **fact)


def _judge(keep, bundle, op, tip, prove):
    if (op == 'plan') == bool(tip):
        raise Refused('unit', 'the work has its plan' if tip else 'the work has no plan yet: send `wp plan`')
    if tip and not first_stands(keep):
        raise Refused('unit', 'the first look does not stand yet: `wp look` starts it again')
    fetch = keep.git('-c', 'fetch.fsckObjects=true', 'fetch', '-q', '--no-tags', '--no-write-fetch-head',
                     bundle, '+HEAD:' + TRY, check=False)
    if fetch.returncode:
        raise Refused('unit', 'the change does not stand on the tip %s' % (tip or 'none')[:12])
    new = keep.git('rev-parse', TRY)
    if op == 'plan':
        return {'kind': 'plan', 'commit': new}
    chain = [row.split() for row in keep.git('rev-list', '--reverse', '--parents', tip + '..' + new).splitlines()]
    linear = chain and chain[0][1:] == [tip] and all(
        len(row) == 2 and row[1] == before[0] for before, row in zip(chain, chain[1:]))
    if not linear or (op == 'unit' and len(chain) != 1):
        raise Refused('unit', 'a unit is one commit on the tip, a restructure is a line of them')
    units = [_unit(keep, row[1], row[0], empty_ok=(op == 'restructure')) for row in chain]
    if op == 'unit':
        unit = units[0]
        before = fixed(keep).get(unit['fixes'])
        if before:
            raise Refused('restructure-first', 'a second fix for %s since the last restructure, after unit %s. '
                          'Go one level deeper. One restructure opens the entry for each line'
                          % (unit['fixes'], before[:12]), line=unit['fixes'])
        if len(since(keep)) >= TEN:
            raise Refused('restructure-first', 'ten units entered since the last restructure')
        return dict(unit, kind='unit')
    record = keep.git('log', '-1', '--format=%B', new)
    if not record.split('\n', 1)[1:] or not record.split('\n', 1)[1].strip():
        raise Refused('unit', 'a restructure carries its record: the look, the homes before and after, what left')
    proof = prove(tip, new, record) if prove else {'equal': False, 'why': 'no proof can run'}
    if not proof.get('equal'):
        raise Refused('unit', 'no restructure: %s' % proof.get('why', 'the proof differs'))
    return {'kind': 'restructure', 'commit': new, 'base': tip, 'units': units, 'record': record,
            'proof': proof, 'answers': held(keep)}


def _unit(keep, parent, commit, empty_ok):
    message = keep.git('log', '-1', '--format=%B', commit)
    purpose = message.split('\n', 1)[0].strip()
    total, rows = size.measure(keep.canon, parent, commit)
    fixes = (FIXES.findall(message) or [None])[-1]
    if not purpose:
        raise Refused('unit', 'a unit states its one purpose in its first line')
    if any(note == 'submodule' for _, _, note in rows):
        raise Refused('unit', 'a submodule holds changes outside the entry')
    if not rows and not empty_ok:
        raise Refused('unit', 'the unit changes nothing')
    if fixes and not (fixes.startswith('O') and fixes in order.ids(keep.order())):
        raise Refused('unit', 'a fix names one line of the order, %s is none' % fixes)
    if total > size.LIMIT:
        raise Refused('size', '%d pieces, the limit is %d: %s' % (
            total, size.LIMIT, ', '.join('%s %s' % (p, n) for p, n, _ in rows if n)))
    return {'commit': commit, 'purpose': purpose, 'size': total, 'fixes': fixes,
            'files': [[p, n, note] for p, n, note in rows]}
