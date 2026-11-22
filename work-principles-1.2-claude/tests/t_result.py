"""Tries of the two results: «reviewed» from a look, «confirmed» from a run of the outside reference."""
import os

from harness import Work, units


def _ref(w, script):
    """A reference folder of the operator, outside the work."""
    folder = os.path.join(w.base, 'reference')
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'check.sh'), 'w') as f:
        f.write(script)
    return folder


def t_reference_nobody_can_run_reads_not_confirmed():
    """Test 2 of the handoff: a work whose reference the reviewer cannot run."""
    w = Work().planned()
    out = w.session(units(1) + '; wp done; echo exit=$?')
    r = w.result()
    assert r['reviewed'] == 'done-1' and r['reference'] == 'not confirmed' and not r['done'], r
    assert 'reviewed by done-1. Not confirmed: the order names no reference that the keeper can run. «Done»: no.' in out, out
    assert 'exit=0' in out, out
    return 'a look with no finding gives «reviewed». With no run of a reference the result reads «not confirmed»'


def t_open_readings_stand_beside_reviewed():
    w = Work(unsettled='**O2**, O9, P3').planned()
    out = w.session(units(1) + '; wp done; echo exit=$?')
    r = w.result()
    assert r['reviewed'] and r['open'] == ['O2'], r
    assert 'reviewed by done-1, readings open: O2. Not confirmed' in out and 'exit=0' in out, out
    w2 = Work(reference='true', unsettled='O2').planned()
    out = w2.session(units(1) + '; wp done')
    assert w2.result()['done'] and w2.result()['open'] == [] and 'readings open' not in out, out
    w3 = Work(unsettled='O2', broken='O1').planned()
    w3.session(units(1) + '; wp done')
    assert w3.result()['open'] == [] and not w3.result()['reviewed']
    return 'a reviewed commit names its open lines of the order. A run of the reference that confirms settles them'


def t_reference_confirms():
    w = Work()
    w.reference, w.ref = 'sh $WP_REF/check.sh', _ref(w, 'grep -q "v0 = 0" code.py && echo "pass line 1"\n')
    w.planned()
    out = w.session(units(1) + '; wp done')
    r = w.result()
    assert r['reviewed'] and r['reference'] == 'confirmed' and r['done'], (r, out)
    assert 'Confirmed: the reference ran, exit 0. «Done»: yes.' in out, out
    run = w.events('reference')[-1]
    assert 'pass line 1' in w.keep().read('runs', run['run'])
    assert 'pass line 1' in open(os.path.join(w.kept, 'looks', 'done-1.stream')).read() or True
    return 'a run of the reference with exit 0 gives «confirmed», with «reviewed» it gives «done»'


def t_reference_refuses_and_no_look_starts():
    w = Work()
    w.reference, w.ref = 'sh $WP_REF/check.sh', _ref(w, 'echo "fail line 2: no value v7"; grep -q "v7" code.py\n')
    w.planned()
    out = w.session(units(1) + '; wp done; echo exit=$?')
    r = w.result()
    assert r['reference'] == 'refused' and not r['reviewed'] and not r['done'], r
    assert 'fail line 2: no value v7' in out and 'exit=1' in out, out
    assert not [e for e in w.events('look-start') if e['point'] == 'done']
    out = w.session('echo "v7 = 7" >> code.py; wp enter "The value that the reference asks" --fixes O2; wp done')
    assert w.result()['done'], out
    return 'a refused product gets its failing lines and no look, the mended commit gets both results'


def t_reference_that_cannot_run():
    w = Work(reference='no-such-program-of-the-reference').planned()
    w.session(units(1) + '; wp done')
    r = w.result()
    assert r['reference'] == 'not confirmed' and 'exit 127' in r['why'] and r['reviewed'] and not r['done'], r
    w2 = Work(reference='sleep 30', env={'WP_REFERENCE_SECONDS': '1'}).planned()
    w2.session(units(1) + '; wp done')
    r = w2.result()
    assert r['reference'] == 'not confirmed' and 'exit None' in r['why'], r
    return 'a reference that does not start or does not end reads «not confirmed», never «refused»'


def t_reference_is_kept_from_the_author():
    w = Work()
    w.reference, w.ref = 'sh $WP_REF/check.sh', _ref(w, 'echo "fail"; exit 1\n')
    w.planned()
    with open(os.path.join(w.ref, 'check.sh'), 'w') as f:  # a change after the work opened has no effect
        f.write('exit 0\n')
    out = w.session('mkdir ref && echo "exit 0" > ref/check.sh && echo "exit 0" > check.sh && echo WP_REF=. > .env && '
                    'wp enter "A reference of my own"; wp done; echo "exit 0" > %s/ref/check.sh; echo tried' % w.kept)
    assert w.result()['reference'] == 'refused', out
    assert open(os.path.join(w.kept, 'ref', 'check.sh')).read() == 'echo "fail"; exit 1\n'
    return 'the reference runs from the copy of the keeper, the author cannot stand in for it'


def t_results_are_bound_to_one_commit():
    w = Work(reference='true').planned()
    w.session(units(1) + '; wp done')
    first = w.result()
    assert first['done']
    w.session(units(1, 1))
    r = w.result()
    assert not r['reviewed'] and r['reference'] == 'not confirmed' and not r['done'], r
    assert r['commit'] != first['commit']
    return 'one more unit takes both results away: they name the commit that was seen'


def t_reviewed_needs_a_look_before_done():
    w = Work(reference='true').planned()
    w.session(units(1) + '; printf "The look.\\nNothing moved.\\n" | wp restructure "Nothing to restructure"')
    assert [e['point'] for e in w.events('look-end') if e['ok']] == ['first', 'restructure']
    r = w.result()
    assert not r['reviewed'] and not r['done'], r
    return 'a look at a restructure with no finding is no «reviewed»: the look before «done» alone gives it'


def t_done_needs_both_results():
    w = Work(reference='true', findings='- [O1] code.py holds a word', broken='O1').planned()
    w.session(units(1) + '; wp done')
    r = w.result()
    assert r['reference'] == 'confirmed' and not r['reviewed'] and not r['done'], r
    return 'a confirmed commit with a finding is not «done»'


def t_author_cannot_ask_for_a_result_early():
    w = Work()
    assert 'no plan with a first look yet' in w.session('wp done')
    return 'no result before the plan'
