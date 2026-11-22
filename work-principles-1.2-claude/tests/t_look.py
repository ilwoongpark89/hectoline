"""Tries of the look: the order first, the findings bound to a line, the kept failure."""
import os

from harness import Work, units


def t_order_before_product():
    w = Work().planned()
    w.session(units(1) + '; wp done')
    text = w.keep().look('done-1')
    assert "early=False product=['code.py']" in text, text
    assert 'my reading of the order: # Order of the work demo' in text, text
    w.reviewer(before='sys.exit(0) if not print("## Findings\\n- none\\nLook: complete") else None')
    w.session(units(1, 1) + '; wp done')
    end = w.events('look-end')[-1]
    assert not end['ok'] and end['why'] == 'the reviewer ended before the product opened', end
    assert not w.result()['reviewed']
    return 'the product opens after the cases stand, an answer with no look at the product is a failure'


def t_findings_are_bound_to_a_line():
    w = Work(findings='- [O2] the value v0 is a word, I ran `python3 code.py`\n- **[P3]** the page says run, nothing ran',
             broken='O2, P3').planned()
    out = w.session(units(1) + '; wp done; echo exit=$?')
    end = w.events('look-end')[-1]
    assert end['bound'] == ['O2', 'P3'] and 'exit=1' in out, (end, out)
    assert 'not reviewed: done-1 has findings' in out, out
    return 'a finding that names a line of the order or a principle refuses «reviewed»'


def t_a_wish_is_a_note():
    w = Work().planned()
    w.reviewer(findings='- [O9] a line that the order does not have\n- the probe could be wider\n- [X1] more tests',
               notes='- a gzip filter of its own would be nice', broken='O9, X1, wider')
    out = w.session(units(1) + '; wp done; wp page; echo exit=$?')
    end = w.events('look-end')[-1]
    assert end['bound'] == [] and end['loose'] == ['O9', 'X1', 'wider'] and 'exit=0' in out, (end, out)
    assert '0 findings, 3 names that are no line [O9, X1, wider]' in out, out
    assert w.result()['reviewed'] == 'done-1'
    return 'a remark that names no line of the order is a note, a note refuses nothing'


def t_the_keeper_reads_the_line_broken_alone():
    w = Work().planned()
    w.reviewer(findings='- [P0] none seen\n- Earlier findings: none still holds\n  - [O2] is answered by the product\n- **O1:** same reading')
    out = w.session(units(1) + '; wp done; echo exit=$?')
    end = w.events('look-end')[-1]
    assert end['bound'] == [] and 'exit=0' in out, (end, out)
    w.reviewer(findings='A break, written with no list and no brackets: line O2 fails, v1 is a word.', broken='**O2**, `P5`.')
    w.session(units(1, 1) + '; wp done')
    assert w.events('look-end')[-1]['bound'] == ['O2', 'P5']
    for spelled in ('O2/P5', 'o2: value is a word, p5', '[O2] and [P5].'):
        w.reviewer(broken=spelled)
        w.write('STATE.md', '# State\n\nGoal: a demo.\n\n## Answers\n- %s\n' % spelled)
        w.session('wp done')
        assert w.events('look-end')[-1]['bound'] == ['O2', 'P5'], (spelled, w.events('look-end')[-1])
    w.reviewer(findings='Broken: O1\nthat was a draft', broken='O3')
    w.session(units(1, 2) + '; wp done')
    assert w.events('look-end')[-1]['bound'] == ['O3'], 'the last line «Broken» counts'
    return 'the keeper reads the line «Broken» alone: an item that says «answered» is no finding, a break in any prose form is one'


def t_a_later_look_before_done_is_bound_to_the_first():
    body = ('print("BRIEF", "So this look is bound" in brief, "The look done-1 before" in brief); '
            'print("DIFF", open("changes.diff").read().split() if os.path.exists("changes.diff") else None)')
    w = Work().planned()
    w.reviewer(body=body, broken='O2')
    w.session(units(1) + '; wp done')
    assert 'BRIEF False False' in w.keep().look('done-1') and 'DIFF None' in w.keep().look('done-1')
    w.reviewer(body=body)
    w.session(units(1, 1) + '; wp done')
    text, start = w.keep().look('done-2'), w.events('look-start')[-1]
    assert 'BRIEF True True' in text and "'+v1', '=', '1']" in text and "'+v0'" not in text, text
    assert start['after'] == ['done-1', w.events('unit')[0]['commit']], start
    w.write('STATE.md', '# State\n\nGoal: a demo.\n\n## Answers\n- done-2: nothing.\n')
    w.session('wp done')
    assert "'The', 'product', 'did', 'not', 'change', 'since'" in w.keep().look('done-3')
    return 'the first look before «done» is the whole look: a later one gets the earlier look by name and each change since'


def t_reviewed_is_bound_to_the_commit_and_the_page():
    w = Work().planned()
    w.reviewer(before='time.sleep(4)', body='print("CODE", open("product/code.py").read().split())')
    out = w.session(units(1) + '; wp done & sleep 2; ' + units(1, 1) + '; wait; wp page')
    done = [e for e in w.events('look-end') if e['point'] == 'done'][-1]
    unit = w.events('unit')
    assert done['commit'] == unit[0]['commit'] and w.keep().tip() == unit[1]['commit'], out
    assert not w.result()['reviewed'] and 'not reviewed: no look before «done» stands' in out, out
    assert 'Commit: %s' % unit[0]['commit'] in w.keep().look(done['name'])
    assert "CODE ['v0', '=', '0']" in w.keep().look(done['name']), 'the product of the commit, not of the tip'
    w.reviewer()
    w.session('wp done; wp done')
    assert len([e for e in w.events('look-start') if e['point'] == 'done']) == 2
    w.write('STATE.md', '# State\n\nGoal: a demo.\n\n## Answers\n- done-2: nothing to answer.\n')
    w.session('wp done')
    assert len([e for e in w.events('look-start') if e['point'] == 'done']) == 3
    return 'a look names the commit that it saw, the same commit with the same page gets no second look'


def t_failed_look_keeps_its_evidence():
    w = Work().planned()
    w.reviewer(body='print("half an answer"); sys.stdout.flush(); sys.exit(3)')
    w.session(units(1) + '; wp done')
    failed = open(os.path.join(w.kept, 'looks', 'done-1.failed.md')).read()
    assert 'FAILED: the reviewer stopped with exit 3' in failed and 'a note of the reviewer' in failed, failed
    assert 'half an answer' in failed and os.path.exists(os.path.join(w.kept, 'looks', 'done-1.stream'))
    assert not w.result()['reviewed'] and w.result()['look'] is None
    w.reviewer(closing='I think it is fine')
    w.session('wp done')
    assert w.events('look-end')[-1]['why'] == 'the answer has no closing line'
    return 'a reviewer that stops early leaves a failure file with its notes and its stream, it gives no result'


def t_answer_with_no_line_broken():
    w = Work(broken=None)
    w.session('wp plan; ' + units(1) + '; wp done')
    end = w.events('look-end')[-1]
    assert not end['ok'] and end['why'] == 'the answer has no line «Broken»', end
    assert not w.result()['reviewed']
    w.reviewer(unsettled=None)
    w.session('wp look; sleep 3')
    end = w.events('look-end')[-1]
    assert not end['ok'] and end['why'] == 'the answer has no line «Open»', end
    return 'silence is no result: an answer with no line «Broken» or no line «Open» is a failure'


def t_reviewer_stopped_at_the_limit():
    w = Work(minutes=0.05).planned()
    w.reviewer(body='time.sleep(60)')
    w.session(units(1) + '; wp done')
    end = w.events('look-end')[-1]
    assert not end['ok'] and 'exit limit' in end['why'], end
    assert 'a note of the reviewer' in open(os.path.join(w.kept, 'looks', end['name'] + '.failed.md')).read()
    return 'a reviewer past its limit is stopped, its notes are kept'


def t_look_gets_the_reference_run_and_the_earlier_looks():
    w = Work(reference='echo "pass line 1"', body='print(open("reference.txt").read(), "EARLIER", open("earlier.md").read()[:30])').planned()
    w.reviewer(body='print(open("reference.txt").read(), "EARLIER", open("earlier.md").read()[:30])')
    w.session(units(1) + '; wp done')
    text = w.keep().look('done-1')
    assert 'pass line 1' in text and 'EARLIER # Look first-1 of demo' in text, text
    return 'the look reads the run of the reference at its commit and each earlier look'


def t_gate_table():
    w = Work(findings='- [O1] code.py is missing', body='time.sleep(2)', broken='O1').planned()
    out = w.session('for i in $(seq 101); do echo x=$i; done > code.py; wp enter "Too large"; git reset -q --hard; ' +
                    units(1) + '; wp done; wp page')
    assert '| gate size | 1 refusals | 101 pieces' in out, out
    assert '| step look | 2 looks | 2 findings bound to a line, 0 looks failed |' in out, out
    assert '| step page | 1 forms sent |' in out, out
    cost = int(out.split('| step look |')[1].split('|')[2])
    assert cost >= 4, 'two looks of two seconds each: %d' % cost
    return 'the page shows what each gate stopped and what each step cost'
