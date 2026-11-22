"""Bind the order of a work with its reference. The operator does it once, when the work opens.

Each line of the order gets a number. A finding of a look names one of these
numbers, or one principle. The author side cannot write the bound order.
"""
import re
import time

METHOD = 'work principles 1.2-claude'
KINDS = ('code', 'document', 'research', 'operations')
LINE = re.compile(r'^(O\d+): ', re.M)
PRINCIPLES = ['P' + x for x in 'G01234567']


def bind(name, text, kind, reference):
    """The bound order: a head that the keeper writes, then each line of `text` with its number."""
    if kind not in KINDS:
        raise ValueError('kind is one of: ' + ', '.join(KINDS))
    rows = [line.rstrip() for line in text.splitlines() if line.strip()]
    if not rows:
        raise ValueError('the order is empty')
    ref = '`%s`, run by the keeper on the product of one commit' % reference if reference else \
        'none that the keeper can run'
    head = ['# Order of the work %s' % name, '',
            'This work holds %s. Bound %s. The author side cannot change this file.' % (
                METHOD, time.strftime('%Y-%m-%d %H:%M')),
            'Kind: %s' % kind, 'Reference: %s' % ref, '']
    return '\n'.join(head + ['O%d: %s' % (i + 1, row) for i, row in enumerate(rows)]) + '\n'


AUTHOR = '''You are the author of a work under %s.
- Read `{tool}/PRINCIPLES.md` first. Follow it to the end of the work.
- The order below is bound with the keeper. Each reviewer reads it before it sees your work.
{room}
- Write the page `STATE.md` in your folder here. Then run `wp plan`. Read the first look: it holds the reviewer's own reading of the order.
- Each change of the product enters with `wp enter`.
- When you judge the order met, run `wp done`. A look can take 40 minutes. If your shell stops the wait, run `wp look NAME --wait` again.
- At findings go deeper by principle 5. Mend. Answer each finding on the page. Run `wp done` again. Stop when the tip reads «reviewed».
- {reference}
- If you cannot reach «reviewed», end with: «not solved yet, down to this level, next attempt this».

{bound}''' % METHOD
RUNS = 'At `wp done` the keeper runs the reference of the order first. A product that it refuses gets its failing lines and no look.'
HIDDEN = ('No reference of this order can run here. So the result will read «not confirmed». Claim no more than that.')


def brief(bound, tool, room, reference):
    """The words that an author session gets at its start."""
    return AUTHOR.format(tool=tool, room=room, reference=RUNS if reference else HIDDEN, bound=bound)


def ids(bound):
    """Each name that a finding can carry: the lines of this order, then the principles."""
    return LINE.findall(bound) + PRINCIPLES


def kind(bound):
    return re.search(r'^Kind: (\w+)$', bound, re.M).group(1)
