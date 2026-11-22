"""Plant one fault at a time in a copy of the tool. A try must miss on each.

A plant that no try catches shows a check that proves nothing. The tries of
the plants pass on the tool with no plant first: a try that misses anyway
catches nothing. Run:
    python3 tests/plants.py [-j N]         each plant
    python3 tests/plants.py ID...          the named plants
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
TOOL = os.path.dirname(HERE)

# id, file, text of the tool, the planted fault, the tries that must miss
PLANTS = [
    # the size
    ('size-limit', 'wp/entry.py', 'if total > size.LIMIT:', 'if total > size.LIMIT + 1:', 't_size'),
    ('size-sentences', 'wp/size.py', 'return max(1, len(END.findall(line)))', 'return 1', 't_size'),
    ('size-text-floor', 'wp/size.py', 'return max(1, len(END.findall(line)))', 'return len(END.findall(line))', 't_size'),
    ('size-removed-lines', 'wp/size.py', "if line.startswith(b'+'):", 'if True:', 't_size'),
    ('size-in-restructure', 'wp/entry.py', 'if total > size.LIMIT:', 'if total > size.LIMIT and not empty_ok:',
     't_restructure_units_keep_the_size'),
    # the unit
    ('one-commit', 'wp/entry.py', "(op == 'unit' and len(chain) != 1)", 'False', 't_not_one_unit'),
    ('empty-unit', 'wp/entry.py', 'if not rows and not empty_ok:', 'if False:', 't_empty_unit_and_purpose'),
    ('purpose', 'wp/entry.py', '    if not purpose:', '    if False:', 't_empty_unit_and_purpose'),
    ('plan-first', 'wp/entry.py', "if (op == 'plan') == bool(tip):", "if op == 'plan' and tip:",
     't_no_unit_before_plan_and_first_look'),
    ('plan-once', 'wp/entry.py', "if (op == 'plan') == bool(tip):", "if op != 'plan' and not tip:",
     't_no_unit_before_plan_and_first_look'),
    ('first-look', 'wp/entry.py', 'if tip and not first_stands(keep):', 'if False:', 't_no_unit_before_plan_and_first_look'),
    ('first-look-ok', 'wp/entry.py', "return any(e['ok'] and e['point'] == 'first'", "return any(e['point'] == 'first'",
     't_no_unit_before_plan_and_first_look'),
    ('fix-line', 'wp/entry.py', "if fixes and not (fixes.startswith('O') and fixes in order.ids(keep.order())):",
     'if False:', 't_fix_names_a_line_of_the_order'),
    ('fix-line-order', 'wp/entry.py', "(fixes.startswith('O') and fixes in", '(fixes in', 't_fix_names_a_line_of_the_order'),
    ('take-back', 'wp/client.py', "    if not answer.get('ok') and made:\n        git('reset', '-q', '--soft', 'HEAD~1')",
     "    if not answer.get('ok') and made:\n        pass", 't_size'),
    ('page-in-unit', 'wp/client.py', "PRODUCT = ['--', '.', ':(exclude)STATE.md']", "PRODUCT = ['--', '.']", 't_page_is_no_unit'),
    ('page-kept', 'wp/serve.py', "last = self.keep.log('page', page=self.keep.page(text))['page']", 'pass', 't_page_is_no_unit'),
    # the restructure that is due first
    ('ten', 'wp/entry.py', 'if len(since(keep)) >= TEN:', 'if len(since(keep)) > TEN:', 't_ten_then_restructure'),
    ('ten-reset', 'wp/entry.py', "rows = [] if e['kind'] == 'restructure' else rows + [e]", 'rows = rows + [e]',
     't_ten_then_restructure'),
    ('second-fix', 'wp/entry.py', '        if before:', '        if False:', 't_second_fix_two_places_two_names'),
    ('fix-by-name', 'wp/entry.py', "return {e['fixes']: e['commit'] for e in since(keep) if e.get('fixes')}",
     "return {e['purpose']: e['commit'] for e in since(keep) if e.get('fixes')}", 't_second_fix_two_places_two_names'),
    ('one-restructure-opens', 'wp/entry.py', "return {e['fixes']: e['commit'] for e in since(keep) if e.get('fixes')}",
     "return {e['fixes']: e['commit'] for e in keep.events('unit') if e.get('fixes')}", 't_second_fix_two_places_two_names'),
    ('held-lines', 'wp/entry.py', "lines = [] if e['kind'] == 'restructure' else lines + [e['line']] * bool(e.get('line'))",
     'lines = []', 't_second_fix_two_places_two_names'),
    ('held-reset', 'wp/entry.py', "lines = [] if e['kind'] == 'restructure' else lines + [e['line']] * bool(e.get('line'))",
     "lines = lines + [e['line']] * bool(e.get('line'))", 't_two_lines_held_one_restructure'),
    ('serves-second-time', 'wp/look.py', "serves = [point] + ['second time'] * bool(answers)", 'serves = [point]',
     't_second_fix_two_places_two_names'),
    ('record', 'wp/entry.py', "if not record.split('\\n', 1)[1:] or not record.split('\\n', 1)[1].strip():", 'if False:',
     't_restructure_record'),
    ('proof-ignored', 'wp/entry.py', "if not proof.get('equal'):", 'if False:', 't_restructure_proof'),
    ('proof-added-lines', 'wp/room.py', 'if came or gone - left:', 'if gone - left:', 't_restructure_proof'),
    ('proof-left-list', 'wp/room.py', 'if came or gone - left:', 'if came or gone:', 't_restructure_proof'),
    ('proof-exit', 'wp/room.py', '        if code != 0:', '        if False:', 't_restructure_needs_a_proof_that_runs'),
    ('proof-named', 'wp/room.py', '    if not command:\n        return', "    if not command:\n        command = 'true'\n    if False:\n        return",
     't_restructure_needs_a_proof_that_runs'),
    ('restructure-look', 'wp/serve.py', "{'plan': 'first', 'restructure': 'restructure'}", "{'plan': 'first'}", 't_ten_then_restructure'),
    ('due-looks', 'wp/serve.py', 'return [k for k in keys if k[:2] not in ok]', 'return []', 't_no_unit_before_plan_and_first_look'),
    ('log-chain', 'wp/keep.py', 'prev = hashlib.sha256(self._last()).hexdigest()', "prev = ''", 't_log_chain'),
    # the two results
    ('reviewed-needs-no-finding', 'wp/result.py', "if looks and not looks[-1]['bound'] else None", 'if looks else None',
     't_findings_are_bound_to_a_line'),
    ('reviewed-needs-done-point', 'wp/result.py', "e['ok'] and e['point'] == 'done' and e['commit'] == commit", "e['ok'] and e['commit'] == commit",
     't_reviewed_needs_a_look_before_done'),
    ('reviewed-commit', 'wp/result.py', "e['ok'] and e['point'] == 'done' and e['commit'] == commit", "e['ok'] and e['point'] == 'done'",
     't_results_are_bound_to_one_commit'),
    ('reviewed-ok-look', 'wp/result.py', "e['ok'] and e['point'] == 'done' and e['commit'] == commit", "e['point'] == 'done' and e['commit'] == commit",
     't_failed_look_keeps_its_evidence'),
    ('done-needs-confirmed', 'wp/result.py', "'done': bool(reviewed) and ref['status'] == 'confirmed'", "'done': bool(reviewed)",
     't_reference_nobody_can_run_reads_not_confirmed'),
    ('done-needs-reviewed', 'wp/result.py', "'done': bool(reviewed) and ref['status'] == 'confirmed'", "'done': ref['status'] == 'confirmed'",
     't_done_needs_both_results'),
    ('no-reference-confirmed', 'wp/result.py', "return keep.log('reference', commit=commit, status='not confirmed', seconds=0,",
     "return keep.log('reference', commit=commit, status='confirmed', seconds=0,", 't_reference_nobody_can_run_reads_not_confirmed'),
    ('reference-exit', 'wp/result.py', "status = 'confirmed' if code == 0 else", "status = 'confirmed' if code is not None else",
     't_reference_refuses_and_no_look_starts'),
    ('reference-not-run', 'wp/result.py', "'not confirmed' if code in NOT_RUN else 'refused'", "'refused'", 't_reference_that_cannot_run'),
    ('reference-commit', 'wp/result.py', "runs = [e for e in keep.events('reference') if e['commit'] == commit]",
     "runs = [e for e in keep.events('reference')]", 't_results_are_bound_to_one_commit'),
    ('reference-reuse-commit', 'wp/result.py', "if e['commit'] == commit and e['status'] != 'not confirmed']",
     "if e['status'] != 'not confirmed']", 't_reference_refuses_and_no_look_starts'),
    ('reference-kept-copy', 'wp/main.py', '        shutil.copytree(ref, keep.ref)', '        os.symlink(ref, keep.ref)',
     't_reference_is_kept_from_the_author'),
    ('reference-network', 'wp/room.py', "folder, 'product', network=False, env={'WP_REF': self.keep.ref}", "folder, 'product', network=True, env={'WP_REF': self.keep.ref}",
     't_proof_reference_and_reviewer_cannot_write'),
    ('refused-no-look', 'wp/serve.py', "        if ref['status'] == 'refused':", '        if False:', 't_reference_refuses_and_no_look_starts'),
    ('early-result', 'wp/serve.py', 'if not tip or not entry.first_stands(self.keep):', 'if False:', 't_author_cannot_ask_for_a_result_early'),
    ('result-exit', 'wp/client.py', "return 0 if answer.get('reviewed', answer.get('ok')) else 1", 'return 0', 't_findings_are_bound_to_a_line'),
    # the look
    ('order-first', 'wp/look.py', "        _give(folder, 'order.md', bound_order)\n", "        _give(folder, 'order.md', bound_order)\n        _open(keep, room, folder, commit)\n",
     't_order_before_product'),
    ('cases-needed', 'wp/look.py', "'the reviewer ended before the product opened' if cases is None else", '', 't_order_before_product'),
    ('cases-kept', 'wp/look.py', "cases or '(none)', text)", "'(none)', text)", 't_order_before_product'),
    ('closing-line', 'wp/look.py', "'the answer has no closing line' if last != CLOSING else", '', 't_failed_look_keeps_its_evidence'),
    ('broken-line', 'wp/look.py', "                  'the answer has no line «Broken»' if not named else\n", '', 't_answer_with_no_line_broken'),
    ('broken-any-name', 'wp/look.py', "return [x for x in dict.fromkeys(names) if x in valid],", "return list(dict.fromkeys(names)),", 't_a_wish_is_a_note'),
    ('broken-nothing', 'wp/look.py', "return [x for x in dict.fromkeys(names) if x in valid],", "return [],", 't_findings_are_bound_to_a_line'),
    ('broken-case', 'wp/look.py', "names = [x.upper() for x in re.findall(", "names = [x for x in re.findall(", 't_the_keeper_reads_the_line_broken_alone'),
    ('broken-first-line', 'wp/look.py', "broken(named[-1] if named else ''", "broken(named[0] if named else ''", 't_the_keeper_reads_the_line_broken_alone'),
    ('broken-marks', 'wp/look.py', "(?<![A-Za-z0-9])[OoPp][0-9Gg]+(?![A-Za-z0-9])", "^[OoPp][0-9Gg]+$", 't_the_keeper_reads_the_line_broken_alone'),
    ('broken-loose-shown', 'wp/page.py', "', %d names that are no line [%s]' % (len(e['loose']), ', '.join(e['loose'])) if e['loose'] else ''", "''",
     't_a_wish_is_a_note'),
    ('later-look-bound', 'wp/look.py', "after=[whole[-1]['name'], whole[-1]['commit']] if whole else None)", 'after=None)',
     't_a_later_look_before_done_is_bound_to_the_first'),
    ('later-look-point', 'wp/look.py', "e['ok'] and e['point'] == 'done' == point]", "e['ok']]", 't_a_later_look_before_done_is_bound_to_the_first'),
    ('later-look-diff', 'wp/look.py', "keep.git('diff', after[1], commit, check=False)", "keep.git('diff', commit, commit, check=False)",
     't_a_later_look_before_done_is_bound_to_the_first'),
    ('later-look-brief', 'wp/look.py', "(LATER % (start['after'][0], start['after'][1]) if start.get('after') else ''))", "'')",
     't_a_later_look_before_done_is_bound_to_the_first'),
    ('open-line', 'wp/look.py', "                  'the answer has no line «Open»' if not unsettled else None)", '                  None)',
     't_answer_with_no_line_broken'),
    ('open-lost', 'wp/look.py', "bound=bound, loose=loose, open=left, seconds=seconds", "bound=bound, loose=loose, open=[], seconds=seconds",
     't_open_readings_stand_beside_reviewed'),
    ('open-any-name', 'wp/look.py', "    lines = [x for x in order.ids(bound_order) if x.startswith('O')]", "    lines = order.ids(bound_order) + ['O9']",
     't_open_readings_stand_beside_reviewed'),
    ('open-not-shown', 'wp/result.py', "', readings open: %s' % ', '.join(r['open']) if r['open'] else ''", "''", 't_open_readings_stand_beside_reviewed'),
    ('open-when-confirmed', 'wp/result.py', "if reviewed and ref['status'] != 'confirmed' else []", "if reviewed else []",
     't_open_readings_stand_beside_reviewed'),
    ('open-when-not-reviewed', 'wp/result.py', "if reviewed and ref['status'] != 'confirmed' else []", "if ref['status'] != 'confirmed' else []",
     't_open_readings_stand_beside_reviewed'),
    ('reviewer-exit', 'wp/look.py', "'the reviewer stopped with exit %s' % code if code != 0 else", '', 't_failed_look_keeps_its_evidence'),
    ('look-notes', 'wp/look.py', "(_take(folder, 'notes.md') or 'none') if why else ''", "'none' if why else ''", 't_failed_look_keeps_its_evidence'),
    ('look-limit', 'wp/look.py', 'if time.time() - began > minutes * 60:', 'if False:', 't_reviewer_stopped_at_the_limit'),
    ('author-brief', 'wp/serve.py', "        if op == 'order':", "        if op == 'no-order':", 't_order_is_bound_by_the_operator'),
    ('author-brief-order', 'wp/order.py', "reference=RUNS if reference else HIDDEN, bound=bound)", "reference=RUNS if reference else HIDDEN, bound='')",
     't_order_is_bound_by_the_operator'),
    ('author-brief-reference', 'wp/order.py', "reference=RUNS if reference else HIDDEN, bound=bound)", "reference=RUNS, bound=bound)",
     't_order_is_bound_by_the_operator'),
    ('look-commit-header', 'wp/look.py', "name, os.path.basename(keep.root), commit, ', '.join(start['serves']),",
     "name, os.path.basename(keep.root), keep.tip(), ', '.join(start['serves']),", 't_reviewed_is_bound_to_the_commit_and_the_page'),
    ('look-commit-log', 'wp/look.py', "keep.log('look-end', name=name, point=point, commit=commit,", "keep.log('look-end', name=name, point=point, commit=keep.tip(),",
     't_reviewed_is_bound_to_the_commit_and_the_page'),
    ('look-commit-product', 'wp/look.py', '    room.open(commit, folder)', '    room.open(keep.tip(), folder)', 't_reviewed_is_bound_to_the_commit_and_the_page'),
    ('same-look-again', 'wp/serve.py', "                    return e['name']", '                    pass', 't_reviewed_is_bound_to_the_commit_and_the_page'),
    ('look-page-bound', 'wp/serve.py', "job = (point, commit, key if point == 'done' else None)", 'job = (point, commit, None)',
     't_reviewed_is_bound_to_the_commit_and_the_page'),
    ('look-reference-run', 'wp/look.py', "keep.read('runs', runs[-1]['run']) if runs else", "'' if runs else", 't_look_gets_the_reference_run_and_the_earlier_looks'),
    ('look-earlier', 'wp/look.py', "'\\n\\n---\\n\\n'.join(earlier) or", "'' or", 't_look_gets_the_reference_run_and_the_earlier_looks'),
    ('look-order-bound', 'wp/look.py', "        _give(folder, 'order.md', bound_order)\n", "        _give(folder, 'order.md', open(os.path.join(conf['work'], 'order.md')).read())\n",
     't_order_is_bound_by_the_operator'),
    ('gate-table', 'wp/page.py', "for g in GATES for hit in [[e for e in refused if e['gate'] == g]]]", "for g in GATES for hit in [[]]]", 't_gate_table'),
    ('gate-table-looks', 'wp/page.py', "sum(len(e['bound']) for e in ended)", '0', 't_gate_table'),
    ('gate-table-cost', 'wp/page.py', "sum(e['seconds'] for e in ended)),", '0),', 't_gate_table'),
    # the guard
    ('wall-writes', 'wp/wall.py', '(deny file-write* (subpath "/"))', '(deny file-write* (subpath "/nowhere"))', 't_direct_writes'),
    ('wall-memory', 'wp/wall.py', '/memory(/|$)', '/nowhere(/|$)', 't_direct_writes'),
    ('wall-zsh-temp', 'wp/wall.py', "TMPPREFIX=os.path.join(real[-1], 'zsh')", "TMPPREFIX='/tmp/zsh'", 't_here_document_behind_the_wall'),
    ('wall-hide', 'wp/wall.py', "rules.append('(deny file-read* %s)'", "rules.append('(allow file-read* %s)'", 't_hidden_folder'),
    ('wall-signals', 'wp/wall.py', "'(deny signal)',", "'(allow signal)',", 't_roads_through_other_programs'),
    ('wall-unix-sockets', 'wp/wall.py', '(deny network-outbound (regex #"^/"))', '(deny network-outbound (regex #"^/nowhere"))',
     't_roads_through_other_programs'),
    ('wall-local-ports', 'wp/wall.py', '(remote ip "localhost:*")', '(remote ip "localhost:1")', 't_roads_through_other_programs'),
    ('wall-listen', 'wp/wall.py', '(deny network-bind (local ip "*:*"))', '(deny network-bind (local ip "*:1"))',
     't_roads_through_other_programs'),
    ('jail-open', 'wp/room.py', "return wall.start(argv, cwd=cwd, write=[folder, wall.agent_folder(cwd)], tmp=os.path.join(folder, 'tmp'),\n                          network=network, hide=self.hide",
     "return wall.start(argv, cwd=cwd, write=['/'], tmp=os.path.join(folder, 'tmp'),\n                          network=network, hide=self.hide",
     't_proof_reference_and_reviewer_cannot_write'),
    ('mark-kernel', 'wp/wall.py', "ctypes.c_char_p(os.path.realpath(path).encode())) == 1", "ctypes.c_char_p(os.path.realpath(path).encode())) < 9",
     't_free_session_is_marked'),
    ('mark-request', 'wp/serve.py', 'walled = wall.walled(pid, self.keep.root)', 'walled = True', 't_free_session_is_marked'),
    ('mark-page', 'wp/page.py', "return 'behind the wall' if e.get('walled') else", "return 'behind the wall' if True else",
     't_free_session_is_marked'),
    ('look-name', 'wp/keep.py', "if NAME.match(name or '') and os.path.exists(", 'if os.path.exists(', 't_hostile_requests'),
    ('head-limit', 'wp/serve.py', '    if n > HEAD_MAX:', '    if False:', 't_hostile_requests'),
    ('body-size', 'wp/serve.py', 'if not 0 < size < BODY_MAX:', 'if False:', 't_hostile_requests'),
    ('bundle-short', 'wp/serve.py', "                    if not chunk:\n                        return {'ok': False, 'error': 'the bundle stopped early'}",
     "                    if not chunk:\n                        break", 't_hostile_requests'),
    ('temp-removed', 'wp/serve.py', '        finally:\n            os.unlink(path)', '        finally:\n            pass', 't_hostile_requests'),
    ('socket-left', 'wp/main.py', "        server.close()\n", '', 't_a_session_leaves_nothing_outside_its_folders'),
    ('look-copy-left', 'wp/look.py', "    room.drop(folder)\n", '', 't_a_session_leaves_nothing_outside_its_folders'),
    ('give-nofollow', 'wp/look.py', "os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)\n    with os.fdopen(fd, 'w', encoding='utf-8') as f:\n        f.write(text)",
     "os.O_WRONLY | os.O_CREAT, 0o644)\n    with os.fdopen(fd, 'w', encoding='utf-8') as f:\n        f.write(text)", 't_planted_links'),
    ('take-nofollow', 'wp/look.py', 'os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)', 'os.O_RDONLY | os.O_NONBLOCK)', 't_planted_links'),
    ('product-exclusive', 'wp/room.py', "        os.mkdir(os.path.join(folder, 'product'))", "        os.makedirs(os.path.join(folder, 'product'), exist_ok=True)",
     't_planted_links'),
    ('order-once', 'wp/keep.py', "            self.put('', 'order.md', order.encode())", "            pass\n        if True:\n            open(os.path.join(self.root, 'order.md'), 'w').write(order)",
     't_order_is_bound_by_the_operator'),
    ('order-numbers', 'wp/order.py', "['O%d: %s' % (i + 1, row) for i, row in enumerate(rows)]", "['O%d: %s' % (i, row) for i, row in enumerate(rows)]",
     't_order_is_bound_by_the_operator'),
    # the container room
    ('relay-stdin', 'wp/relay.py', 'if stat.S_ISREG(mode) or stat.S_ISFIFO(mode) else', 'if True else', 't_stdin_that_never_ends'),
    ('box-closed-before-cases', 'wp/relay.py', '            if not self.container:', '            if False:', 't_box_work'),
    ('box-opens-late', 'wp/room.py', "bridge = self.bridges[folder] = Bridge(None, self.workdir, os.path.join(folder, 'box.sock'))",
     "bridge = self.bridges[folder] = Bridge(self.container, self.workdir, os.path.join(folder, 'box.sock'))", 't_box_work'),
    ('box-gone-image', 'wp/room.py', "            if not asks:\n                raise RuntimeError('the image of commit %s is gone' % commit[:12])\n", '',
     't_box_work'),
    ('box-commit', 'wp/room.py', "               self.image(commit), 'infinity')", "               self.image(self.keep.tip()), 'infinity')",
     't_box_restructure_proof_runs_with_no_network'),
    ('box-image', 'wp/serve.py', "        self.room.mark(fact['commit'], [job[1] for job in self.running] + [due[1] for due in self.due()])",
     '        pass', 't_box_work'),
    ('box-images-grow', 'wp/room.py', "        if old:\n            docker('rmi', *old, check=False)", '        pass', 't_box_work'),
    ('box-image-of-a-due-look', 'wp/serve.py', "[job[1] for job in self.running] + [due[1] for due in self.due()])", '[])',
     't_box_restructure_proof_runs_with_no_network'),
    ('box-reference-copy', 'wp/room.py', "                docker('cp', self.keep.ref + '/.', box + ':/wp-ref')", '                pass', 't_box_work'),
    ('box-network', 'wp/room.py', "box = self._box(commit, 'run-%s' % commit[:12], False, asks)", "box = self._box(commit, 'run-%s' % commit[:12], True, asks)",
     't_box_restructure_proof_runs_with_no_network'),
]


def plant(pid, file, old, new, tries):
    copy = tempfile.mkdtemp(prefix='wp12-plant-', dir='/private/tmp')
    try:
        for part in ('wp', 'bin', 'tests'):
            shutil.copytree(os.path.join(TOOL, part), os.path.join(copy, part), ignore=shutil.ignore_patterns('__pycache__'))
        path = os.path.join(copy, file)
        text = open(path).read()
        if text.count(old) != 1 or old == new:
            return 'BROKEN PLANT: the text stands %d times in %s' % (text.count(old), file)
        open(path, 'w').write(text.replace(old, new))
        r = subprocess.run([sys.executable, os.path.join(copy, 'tests', 'run.py')] + tries.split(),
                           capture_output=True, text=True, env=dict(os.environ, WP_TOOL=copy), timeout=900)
        missed = [line.split()[1] for line in r.stdout.splitlines() if line.startswith('MISS')]
        return 'caught by %s' % ', '.join(missed) if r.returncode == 1 and missed else 'NOT CAUGHT'
    finally:
        shutil.rmtree(copy, ignore_errors=True)


def main(argv):
    jobs = int(argv[argv.index('-j') + 1]) if '-j' in argv else 3
    names = [a for i, a in enumerate(argv) if a != '-j' and (i == 0 or argv[i - 1] != '-j')]
    rows = [p for p in PLANTS if not names or p[0] in names]
    # A try that misses on the tool as it stands would «catch» each plant. So the tries of these plants pass first.
    tries = sorted({t for row in rows for t in row[4].split()})
    clean = subprocess.run([sys.executable, os.path.join(HERE, 'run.py')] + tries, capture_output=True, text=True)
    if clean.returncode:
        print('%s\nNO PLANT RAN: a try misses on the tool with no plant' % clean.stdout[-1500:])
        return 1
    print('%d tries pass on the tool with no plant' % len(tries), flush=True)
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(lambda row: plant(*row), rows))
    for row, result in zip(rows, results):
        print('%-28s %-10s %s' % (row[0], row[1], result), flush=True)
    lost = sum(not r.startswith('caught') for r in results)
    print('%d plants, %d not caught' % (len(rows), lost))
    return 1 if lost or not rows else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
