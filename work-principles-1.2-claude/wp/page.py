"""Print the page of the state: the text of the author, then the facts of the keeper.

The facts end with one table: each gate and each step, what it stopped,
what it cost. A look judges that table row by row.
"""
from . import entry, result

GATES = ('unit', 'size', 'restructure-first')


def _who(e):
    return 'behind the wall' if e.get('walled') else 'OPEN: the sender could write the kept state'


def _entry(e):
    if e['kind'] == 'plan':
        return '- plan %s, %s' % (e['commit'][:12], _who(e))
    if e['kind'] == 'unit':
        fix = ', fixes %s' % e['fixes'] if e.get('fixes') else ''
        return '- unit %s, %d pieces, %s: %s%s' % (e['commit'][:12], e['size'], _who(e), e['purpose'], fix)
    if e['kind'] == 'restructure':
        return '- restructure %s on %s, units of %s pieces, proof equal over %d bytes%s, %s: %s' % (
            e['commit'][:12], e['base'][:12], ' + '.join(str(u['size']) for u in e['units']), e['proof'].get('bytes', 0),
            ', answers the second fix for %s' % ', '.join(e['answers']) if e['answers'] else '', _who(e),
            e['record'].split('\n', 1)[0])
    return '- refused by the gate %s: %s' % (e['gate'], e['detail'])


def history(keep, since=0):
    return [_entry(e) for e in keep.events('plan', 'unit', 'restructure', 'refused')[since:]]


def looks(keep):
    ended = {e['name']: e for e in keep.events('look-end')}
    out = []
    for s in keep.events('look-start'):
        e = ended.get(s['name'])
        state = 'runs' if not e else 'FAILED, evidence kept: %s' % e['why'] if not e['ok'] else \
            'complete, %d findings%s%s, %d s' % (
                len(e['bound']), ' [%s]' % ', '.join(e['bound']) if e['bound'] else '',
                ', %d names that are no line [%s]' % (len(e['loose']), ', '.join(e['loose'])) if e['loose'] else '', e['seconds'])
        out.append('- %s at %s for %s: %s' % (s['name'], s['commit'][:12], ' + '.join(s['serves']), state))
    return out


def gates(keep):
    """The table of each gate and step: how often it acted, what it stopped, the seconds it cost."""
    refused, ended = keep.events('refused'), [e for e in keep.events('look-end')]
    proofs = [e['proof'] for e in keep.events('restructure')]
    runs = [e for e in keep.events('reference') if e.get('run')]
    rows = [('gate %s' % g, '%d refusals' % len(hit), '; '.join(e['detail'][:70] for e in hit[-3:]) or 'nothing', 0)
            for g in GATES for hit in [[e for e in refused if e['gate'] == g]]]
    rows += [('step look', '%d looks' % len(ended), '%d findings bound to a line, %d looks failed' % (
                  sum(len(e['bound']) for e in ended), sum(not e['ok'] for e in ended)), sum(e['seconds'] for e in ended)),
             ('step restructure with its proof', '%d landed' % len(proofs), '%d refused with no equal proof' % sum(
                  'no restructure' in e['detail'] for e in refused), sum(p.get('seconds', 0) for p in proofs)),
             ('step reference run', '%d runs' % len(runs), '%d refused' % sum(e['status'] == 'refused' for e in runs),
              sum(e['seconds'] for e in runs)),
             ('step page', '%d forms sent' % len(keep.events('page')), 'read by each look', 0)]
    return ['| gate or step | acted | what it stopped | seconds |', '|---|---|---|---|'] + [
        '| %s | %s | %s | %d |' % row for row in rows]


def facts(keep):
    tip = keep.tip()
    rows = keep.events('plan', 'unit', 'restructure', 'refused')
    last = [e for e in keep.events('look-end') if e['ok']][-1:]
    cut = max((i + 1 for i, e in enumerate(rows) if last and e.get('commit') == last[0]['commit']), default=0)
    since, fixed = len(entry.since(keep)), entry.fixed(keep)
    return ['## Facts that the keeper wrote', '',
            '- Tip: %s.' % (tip or 'none'),
            '- %s' % (result.line(result.of(keep, tip)) if tip else 'Result: no plan entered.'),
            '- Units since the last restructure: %d of %d.%s' % (
                since, entry.TEN, ' A restructure is due.' if since >= entry.TEN else ''),
            '- Lines fixed since the last restructure: %s.' % (', '.join(sorted(fixed)) or 'none'),
            '- Changes from an open session: %d.' % sum(e['kind'] != 'refused' and not e.get('walled') for e in rows),
            '', '### Entered since the last complete look', ''] + (history(keep, cut) or ['- nothing']) + [
            '', '### Looks', ''] + (looks(keep) or ['- none']) + [
            '', '### Gates and steps: what each stopped, what it cost', ''] + gates(keep)


def render(keep):
    pages = keep.events('page')
    text = keep.read('pages', pages[-1]['page'] + '.md') if pages else '(the author sent no page)'
    return text.rstrip() + '\n\n---\n\n' + '\n'.join(facts(keep)) + '\n'
