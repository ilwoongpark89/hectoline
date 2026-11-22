# Work principles 1.2-claude

A second line of the method, built from zero by one Claude session. It holds nine principles and one tool, `wp`.
The rules are `PRINCIPLES.md`. The tool is `bin/wp` with the package `wp/`. The tries of the tool are in `tests/`.

## What it does

- The operator binds the order of a work with its reference, once. The author cannot change it.
- The author works behind a kernel wall. One entry accepts each change as a unit of at most 100 added lines.
- A keeper program alone writes the history, the reviews and the results. The author cannot write them.
- A reviewer is a new session. It reads the order first and writes its own cases. Then the keeper opens the product.
- Two results stand apart. «Reviewed» comes from a review. «Confirmed» comes from a run of the outside reference.
- A reference that nobody ran reads «not confirmed». A review never stands in for it.

## Quick start

```sh
cd work-principles-1.2-claude
python3 tests/run.py                      # the tries of the tool: a real socket, a real wall
printf 'Write hello.py. It prints hello.\n' > /tmp/order.txt
mkdir /tmp/hello && git init -q /tmp/hello && bin/wp open /tmp/hello --order /tmp/order.txt --kind code
```

`bin/wp open` starts `claude` behind the wall and tells it to run `wp order`. The session then follows the order to its end.
Requirements: macOS with `sandbox-exec`, git, Python 3.11 or later, the `claude` command. Docker for a work whose product lives in a container.

## Result on two benchmark tasks

One try for each cell. The grade is the grader's own: `swebench` 5.0.2 for SWE-bench Verified, Harbor 0.27.0 for Terminal-Bench.

| method | model | django__django-16263 | freecad-impeller |
|---|---|---|---|
| none | claude-opus-5-5 | 0, target tests 2 of 3 | 0, shape score 0.1176 |
| none | claude-fable-5-2 | **1**, target tests 3 of 3, old tests 100 of 100 | 0, shape score 0.0000 |
| 1.2-claude | claude-opus-5-5 | 0, target tests 2 of 3 | 0, shape score 0.0000 |
| 1.2-claude | claude-fable-5-2 | **1**, target tests 3 of 3, old tests 100 of 100 | 0, shape score 0.0783 |

The shape score is the product of the grader for the two files. The grader passes at 0.5.

Read the one passed cell with these facts.

- It is one try. It gives no rate.
- `claude-fable-5-2` passed the same task with no method too. So the pass is no gain of the method. The plain session ran 112 minutes, then died at a usage limit: its patch was graded. The try under the method ran 488 minutes.
- On freecad-impeller the plain `claude-fable-5-2` try ran with a limit of 12600 seconds, the tries under the method with 28800.
- The method did not mark that answer «reviewed»: each of three reviews before «done» named a break. The session ended at its limit of eight hours.
- The third target test asks for one SELECT. The Django project later corrected that expectation, as `benchmark/swe-verified/design.md` of this repository records. By the corrected test class of the project the answer passes 3 of 4.
- No cell reads «done» while its grade is 0. Under the earlier version 1.1-claude one such cell did.
- The tries ran on an earlier state of this tool. Seven faults that real works showed were mended after them.

The numbers are in `results/official.json`.

## The tries of the tool

`python3 tests/run.py` runs 48 tries. `python3 tests/plants.py` plants one fault at a time in a copy of the tool: 122 plants, each caught by a try.

## What the wall does not cover

- A session with no wall can write each file of its user. The keeper marks its changes `OPEN`.
- The wall is `sandbox-exec` of macOS. A Linux host is not covered.
- A reviewer of the same model can share a blind spot of the author. The run of a reference is the answer to that, where one can run.
