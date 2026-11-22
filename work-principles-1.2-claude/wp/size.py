"""Count the size of a change from the change itself.

One piece is one added line that is not blank. In a text file a line counts
one piece for each sentence that it holds, at least one. Removed lines count
nothing. A binary file counts one piece.
"""
import os
import re
import subprocess

LIMIT = 100
TEXT = {'.md', '.txt', '.rst', '.adoc', '.tex', '.org'}
END = re.compile(r'[.!?。](?=["\')\]»”’*_`]*(?:\s|$))')
HUNK = re.compile(rb'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@')


def pieces(path, line):
    """Pieces of one added line of the file at `path`."""
    if not line.strip():
        return 0
    if os.path.splitext(path)[1].lower() in TEXT:
        return max(1, len(END.findall(line)))
    return 1


def _git(repo, *args):
    return subprocess.run(['git', '--git-dir', repo, '-c', 'core.quotePath=false', *args],
                          check=True, capture_output=True).stdout


def measure(repo, base, head):
    """Return (total, rows). A row is (path, pieces, note)."""
    raw = _git(repo, 'diff-tree', '-r', '-z', '-M', '--no-commit-id', base, head).split(b'\0')
    rows, i = [], 0
    while i < len(raw) - 1:
        meta = raw[i].split()
        mode, status = meta[1].decode(), meta[4].decode()[0]
        step = 3 if status in 'RC' else 2
        path = raw[i + step - 1].decode('utf-8', 'replace')
        i += step
        if status == 'D':
            rows.append((path, 0, 'removed'))
        elif mode == '160000':
            rows.append((path, 0, 'submodule'))
        else:
            rows.append((path, *_file(repo, base, head, path)))
    return sum(n for _, n, _ in rows), rows


def _file(repo, base, head, path):
    raw = _git(repo, 'diff', '-U0', '-M', '--no-color', '--no-ext-diff', '--no-textconv', base, head, '--', path)
    if b'\nBinary files ' in raw or b'\nGIT binary patch' in raw:
        return 1, 'binary'
    lines, n, i = raw.split(b'\n'), 0, 0
    while i < len(lines):
        m = HUNK.match(lines[i])
        i += 1
        if not m:
            continue
        left = int(m.group(1) or 1) + int(m.group(2) or 1)
        while left and i < len(lines):
            line = lines[i]
            i += 1
            if line.startswith(b'\\'):
                continue
            left -= 1
            if line.startswith(b'+'):
                n += pieces(path, line[1:].decode('utf-8', 'replace'))
    return n, ''
