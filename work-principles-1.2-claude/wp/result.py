"""The two results of one commit. They stand apart.

«Reviewed» comes from a look: the last complete look before «done» at the
commit carries no finding. «Confirmed» comes from a run of the outside
reference on the product of the commit. A reference that nobody ran reads
«not confirmed». «Done» is said of a commit that is reviewed and confirmed.
A reviewed commit with no confirmation carries the readings that its look
left open: a run of the reference settles them, a look cannot.
"""
import time

NOT_RUN = (None, 126, 127)


def confirm(room, keep, commit):
    """Run the reference of the order on the product of `commit`. Returns the logged fact."""
    conf = keep.conf()
    stands = [e for e in keep.events('reference') if e['commit'] == commit and e['status'] != 'not confirmed']
    if stands:
        return stands[-1]
    if not conf.get('reference'):
        return keep.log('reference', commit=commit, status='not confirmed', seconds=0,
                        why='the order names no reference that the keeper can run')
    began = time.time()
    try:
        code, out = room.run(commit, conf['reference'], seconds=conf.get('reference_seconds', 1800))
    except Exception as e:
        code, out = None, ('the run broke: %s' % e).encode()
    status = 'confirmed' if code == 0 else 'not confirmed' if code in NOT_RUN else 'refused'
    why = {'confirmed': 'the reference ran, exit 0', 'refused': 'the reference ran, exit %s' % code,
           'not confirmed': 'the reference did not run to its end, exit %s' % code}[status]
    run = '%s-%d.txt' % (commit[:12], time.monotonic_ns())
    keep.put('runs', run, out)
    return keep.log('reference', commit=commit, status=status, why=why, exit=code, run=run,
                    seconds=int(time.time() - began))


def of(keep, commit):
    """The results that stand for `commit`."""
    looks = [e for e in keep.events('look-end') if e['ok'] and e['point'] == 'done' and e['commit'] == commit]
    runs = [e for e in keep.events('reference') if e['commit'] == commit]
    ref = runs[-1] if runs else {'status': 'not confirmed', 'why': 'no reference ran at this commit'}
    reviewed = looks[-1]['name'] if looks and not looks[-1]['bound'] else None
    return {'commit': commit, 'reviewed': reviewed, 'look': looks[-1]['name'] if looks else None,
            'open': looks[-1].get('open', []) if reviewed and ref['status'] != 'confirmed' else [],
            'reference': ref['status'], 'why': ref['why'], 'done': bool(reviewed) and ref['status'] == 'confirmed'}


def line(r):
    """One line for the page and for the author."""
    look = 'reviewed by %s%s' % (r['reviewed'], ', readings open: %s' % ', '.join(r['open']) if r['open'] else '') if r['reviewed'] else (
        'not reviewed: %s has findings' % r['look'] if r['look'] else 'not reviewed: no look before «done» stands')
    return 'Result of %s: %s. %s: %s. «Done»: %s.' % (
        r['commit'][:12], look, r['reference'].capitalize(), r['why'], 'yes' if r['done'] else 'no')
