"""Run real sessions for the tries: a real keeper, a real socket, a real wall."""
import os
import shutil
import subprocess
import sys
import tempfile

TOOL = os.environ.get('WP_TOOL') or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
WP = os.path.join(TOOL, 'bin', 'wp')
sys.path.insert(0, TOOL)

ORDER = 'Make the file code.py.\nEach value of code.py is a number.\nThe file other.py holds the helpers.\n'
REVIEWER = '''import os, sys, time
brief = sys.stdin.read()
early = os.path.exists('product') or os.path.exists('page.md')
%(before)s
open('cases.md', 'w').write('my reading of the order: ' + open('order.md').read()[:40])
for _ in range(300):
    if os.path.exists('page.md'):
        break
    time.sleep(0.1)
open('notes.md', 'w').write('a note of the reviewer\\n')
%(body)s
print('## What I ran, what I read, what I did not check')
print('early=%%s product=%%s' %% (early, sorted(os.listdir('product'))[:4] if os.path.isdir('product') else 'none'))
print('## Findings')
print(%(findings)r)
print('## Notes')
print(%(notes)r)
print('## Gates and steps\\n| unit | 0 | needed | - |')
broken, unsettled = %(broken)r, %(unsettled)r
if broken is not None:
    print('Broken: ' + broken)
if unsettled is not None:
    print('Open: ' + unsettled)
print(%(closing)r)
'''
WORKS = []


class Work:
    """One scratch work with its own keeper folder."""

    def __init__(self, reference=None, ref=None, proof='cat *.py 2>/dev/null | wc -l', minutes=None, order=ORDER, env=None, **reviewer):
        self.base = tempfile.mkdtemp(prefix='wp12-try-', dir='/private/tmp')
        self.dir, self.keeper = os.path.join(self.base, 'demo'), os.path.join(self.base, 'keeper')
        self.kept = os.path.join(self.keeper, 'demo')
        os.makedirs(self.dir)
        WORKS.append(self)
        self.env = env or {}
        self.fake, self.minutes, self.reference, self.ref = os.path.join(self.base, 'reviewer.py'), minutes, reference, ref
        self.reviewer(**reviewer)
        self.write('../order.txt', order)
        self.sh('git init -q -b main . && git config user.email a@a && git config user.name a')
        self.write('STATE.md', '# State\n\nGoal: a demo.\nProof: `%s`\n' % proof)

    def reviewer(self, findings='- none', notes='- none', body='', before='', closing='Look: complete', broken='none',
                 unsettled='none'):
        with open(self.fake, 'w') as f:
            f.write(REVIEWER % dict(findings=findings, notes=notes, body=body, before=before, closing=closing, broken=broken,
                                    unsettled=unsettled))

    def write(self, name, text):
        with open(os.path.join(self.dir, name), 'w') as f:
            f.write(text)

    def sh(self, script):
        return subprocess.run(['/bin/sh', '-c', script], cwd=self.dir, capture_output=True, text=True)

    def session(self, script, free=False, env=None, extra=()):
        """Run `script` as the author behind the wall. Returns its output."""
        e = dict(os.environ, WP_KEEPER=self.keeper, WP_REVIEWER='%s %s' % (sys.executable, self.fake), **dict(self.env, **(env or {})))
        if self.minutes:
            e['WP_MINUTES'] = str(self.minutes)
        cmd = [sys.executable, WP, 'open', self.dir, '--order', os.path.join(self.base, 'order.txt'), '--kind', 'code']
        cmd += (['--reference', self.reference] if self.reference else []) + (['--ref', self.ref] if self.ref else [])
        cmd += list(extra) + (['--free'] if free else []) + ['--', '/bin/sh', '-c', script]
        r = subprocess.run(cmd, capture_output=True, text=True, env=e, timeout=300)
        return r.stdout + r.stderr

    def planned(self):
        out = self.session('wp plan')
        assert 'entered: plan' in out, out
        return self

    def keep(self):
        from wp.keep import Keep
        return Keep(self.kept)

    def events(self, *kinds):
        return self.keep().events(*kinds)

    def result(self):
        from wp import result
        return result.of(self.keep(), self.keep().tip())

    def snapshot(self):
        """Each file of the keeper folder with its bytes, to see that nothing moved."""
        out = {}
        for root, dirs, files in os.walk(self.kept):
            for name in files:
                path = os.path.join(root, name)
                if not os.path.islink(path) and os.path.isfile(path):
                    with open(path, 'rb') as f:
                        out[os.path.relpath(path, self.kept)] = f.read()
        return out

    def close(self):
        shutil.rmtree(self.keep().jail, ignore_errors=True)
        shutil.rmtree(self.base, ignore_errors=True)


def units(n, start=0):
    """A script that enters `n` small units."""
    return '\n'.join('echo "v%d = %d" >> code.py && wp enter "Add value %d"' % (i, i, i) for i in range(start, start + n))
