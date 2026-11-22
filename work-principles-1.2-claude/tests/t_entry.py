"""Tries of the entry: a unit, the size, the restructure that is due first."""
import harness
from harness import Work, units

RAW = ('python3 -c "import sys; sys.path.insert(0, sys.argv[1]); from wp import client; '
       'print(client.send(\'unit\', client.ask(dict(op=\'page\'))[\'tip\']))" %s')

RECORD = 'printf "The look: one home for the values.\\nHomes before: code.py. Homes after: code.py.\\n" | wp restructure "%s"'


def _lines(n, name='code.py'):
    return 'for i in $(seq %d); do echo "x$i = $i"; done >> %s' % (n, name)


def t_size():
    w = Work().planned()
    out = w.session(_lines(101) + ' && wp enter "Too large"')
    assert 'REFUSED by the gate size: 101 pieces' in out and 'taken back' in out, out
    out = w.session('git reset -q --hard && %s && wp enter "At the limit"' % _lines(100))
    assert 'entered: unit' in out and '100 pieces' in out, out
    w.write('doc.md', 'One. Two! Three?\n' * 34)
    assert 'REFUSED by the gate size: 102 pieces' in w.session('wp enter "Text by its sentences"')
    w.write('doc.md', 'code = 1\n' * 101)
    assert '101 pieces' in w.session('wp enter "Code in a text file counts by its lines"')
    w.write('doc.md', 'One. Two.\n')
    out = w.session('sed -i "" 1,90d code.py && wp enter "Removed lines count nothing"')
    assert 'entered: unit' in out and ', 2 pieces' in out, out
    return 'the limit holds at 100, a text file counts sentences, removals are free'


def t_not_one_unit():
    w = Work().planned()
    two = 'echo a=1 > a.py && git add -A && git commit -qm one && echo b=2 > b.py && git add -A && git commit -qm two && wp enter "Two"'
    assert 'a unit is one commit on the tip' in w.session(two)
    out = w.session('git reset -q --hard HEAD~2; wp enter "x"')
    assert 'Nothing to enter' in out, out
    return 'two commits are no unit, an unchanged product enters nothing'


def t_empty_unit_and_purpose():
    w = Work().planned()
    out = w.session('git commit -q --allow-empty -m empty && ' + RAW % harness.TOOL)
    assert 'the unit changes nothing' in out, out
    out = w.session('git reset -q --hard HEAD~1; echo a=1 > a.py && git add -A && git commit -q --allow-empty-message -m "" && ' + RAW % harness.TOOL)
    assert 'states its one purpose' in out, out
    return 'an empty commit and a commit with no purpose are refused'


def t_no_unit_before_plan_and_first_look():
    w = Work(closing='I stop here')
    assert 'no plan yet' in w.session('echo a=1 > code.py && wp enter "Early"')
    out = w.session('git add -A && git commit -qm early && ' + RAW % harness.TOOL)
    assert 'the work has no plan yet' in out and w.keep().tip() is None, out
    out = w.session('rm -rf .git code.py; git init -q -b main .; wp plan; echo a=1 > code.py; wp enter "Before the first look"')
    assert 'the first look does not stand' in out, out
    w.reviewer()
    out = w.session('wp look; sleep 3; wp enter "After the first look"')
    assert 'Due looks: first-2' in out and 'entered: unit' in out, out
    assert 'the work has its plan' in w.session('wp plan')
    return 'no unit before the plan, none before a first look that stands, a due look starts again'


def t_ten_then_restructure():
    w = Work().planned()
    out = w.session(units(11))
    assert out.count('entered: unit') == 10 and 'ten units entered since the last restructure' in out, out
    out = w.session('git reset -q --hard; ' + RECORD % 'Nothing to restructure' + '; ' + units(1, 10))
    assert 'entered: restructure' in out and 'entered: unit' in out and '1 of 10' in out, out
    looks = [e for e in w.events('look-end') if e['point'] == 'restructure']
    assert len(looks) == 1 and looks[0]['ok'], looks
    return 'the eleventh unit waits, a restructure with its proof opens the entry, its look ran'


def t_second_fix_two_places_two_names():
    """Test 4 of the handoff: one behavior breaks at two places with two names."""
    w = Work().planned()
    out = w.session('echo "v = 1" > code.py && wp enter "The value parser drops a sign" --fixes O2; '
                    'echo "h = 2" > other.py && wp enter "The helper rounds wrong" --fixes O2')
    assert out.count('entered: unit') == 1 and 'a second fix for O2' in out, out
    out = w.session('echo "k = 3" > third.py && wp enter "A third name at a third place" --fixes O2')
    assert 'a second fix for O2' in out, out
    out = w.session('git reset -q; git stash -q -u; ' + RECORD % 'One home for the values' +
                    '; git stash pop -q; wp enter "The helper rounds wrong" --fixes O2; wp page')
    assert out.count('entered: restructure') == 1 and 'entered: unit' in out, out
    from wp import page
    assert 'answers the second fix for O2' in '\n'.join(page.history(w.keep())), 'the history names what the restructure answers'
    look = [e for e in w.events('look-start') if e['point'] == 'restructure'][-1]
    assert look['serves'] == ['restructure', 'second time'] and look['answers'] == ['O2'], look
    assert len(w.events('restructure')) == 1
    return 'the second fix of one line is held under each name, one restructure opens the entry'


def t_two_lines_held_one_restructure():
    w = Work().planned()
    out = w.session('echo a=1 > code.py && wp enter "a" --fixes O1; echo b=1 > other.py && wp enter "b" --fixes O2; '
                    'echo a=2 > code.py && wp enter "a again" --fixes O1; git reset -q --hard; '
                    'echo b=2 > other.py && wp enter "b again" --fixes O2; git reset -q --hard; ' +
                    RECORD % 'Both lines' + '; echo a=2 > code.py && wp enter "a again" --fixes O1; '
                    'echo b=2 > other.py && wp enter "b again" --fixes O2')
    assert out.count('REFUSED by the gate restructure-first') == 2 and out.count('entered: unit') == 4, out
    assert w.events('restructure')[0]['answers'] == ['O1', 'O2']
    w.session(RECORD % 'A later restructure')
    assert w.events('restructure')[1]['answers'] == [], 'a held line is answered once'
    return 'two held lines open with one restructure'


def t_fix_names_a_line_of_the_order():
    w = Work().planned()
    out = w.session('echo a=1 > code.py && wp enter "A fix of nothing" --fixes X9')
    assert 'a fix names one line of the order' in out, out
    out = w.session('wp enter "A fix of a principle" --fixes P3')
    assert 'a fix names one line of the order' in out, out
    return 'a fix that names no line of the order is refused'


def t_restructure_proof():
    w = Work(proof='cat code.py').planned()
    w.session(units(2))
    out = w.session('echo "v9 = 9" >> code.py && git add -A && git commit -qm "new work" && ' + RECORD % 'New work inside')
    assert 'no restructure: the proof differs: + v9 = 9' in out, out
    out = w.session('git reset -q --hard HEAD~1; sed -i "" 1d code.py && git add -A && git commit -qm "drop" && ' + RECORD % 'A line left')
    assert 'the proof differs: - v0 = 0' in out, out
    out = w.session('printf "The look.\\nLeft: v0 = 0 — it stood twice\\n" | wp restructure "A line left, named"')
    assert 'entered: restructure' in out, out
    assert w.events('restructure')[0]['proof']['left'] == ['v0 = 0']
    out = w.session('wp restructure "No record" < /dev/null; echo | wp restructure "No record"')
    assert 'usage' in out, out
    return 'new output or a line that left with no name is no restructure, a named line may leave'


def t_restructure_record():
    w = Work().planned()
    out = w.session('git commit -q --allow-empty -m "A title alone" && ' + RAW.replace("'unit'", "'restructure'") % harness.TOOL)
    assert 'a restructure carries its record' in out and not w.events('restructure'), out
    return 'a restructure with no record does not land'


def t_restructure_needs_a_proof_that_runs():
    w = Work(proof='exit 3').planned()
    assert 'the proof exits 3' in w.session(RECORD % 'A failing proof')
    w.write('STATE.md', '# State\n\nGoal: a demo with no proof.\n')
    assert 'the page names no proof' in w.session(RECORD % 'No proof named')
    return 'a proof that fails or is not named gives no restructure'


def t_restructure_units_keep_the_size():
    w = Work().planned()
    out = w.session(_lines(101) + ' && git add -A && git commit -qm "big" && ' + RECORD % 'A big step')
    assert 'REFUSED by the gate size' in out, out
    return 'each unit of a restructure keeps the size'


def t_page_is_no_unit():
    w = Work().planned()
    w.write('STATE.md', '# State\n\nGoal: a demo.\nProof: `true`\n\n## Answers\n- first-1, finding 1: mended.\n')
    out = w.session('wp enter "Only the page"; wp page; echo a=1 > code.py; wp enter "A real unit"')
    assert 'Nothing to enter' in out and 'finding 1: mended' in out and ', 1 pieces' in out, out
    assert 'STATE.md' not in w.keep().git('ls-tree', '-r', '--name-only', 'main')
    assert len(w.events('page')) == 2
    return 'the page rides with each request, it is no unit and no part of the canon'


def t_log_chain():
    w = Work().planned()
    w.session(units(2))
    assert w.keep().chain_holds()
    rows = open(w.keep().logfile).read().splitlines()
    open(w.keep().logfile, 'w').write('\n'.join(rows[:2] + rows[3:]) + '\n')
    assert not w.keep().chain_holds()
    return 'a removed line of the log breaks the chain'
