# Work principles 1.2-claude

Nine principles, one for each row of the source of truth.
An author reads this file before the first unit. A reviewer reads it before each look.
Each rule names the class of fault that asks for it, in the last part of this file.

## The four sides

- The operator opens a work. It binds the order with its reference, once.
- The author writes the product, behind a wall: the kernel refuses each of its writes outside the work.
- The keeper is a program outside the wall. It alone writes the canon, the log, the look files, the results.
- A reviewer is a new session that the keeper starts for one look. It did not write the work.

## G. Two results, apart

- «Reviewed»: the last look before «done» found no break of a line of the order.
- «Confirmed»: the keeper ran the reference of the order on the product of the commit. The run passed.
- A reference that nobody ran reads «not confirmed». A look never stands in for it.
- A line of the order with two readings that no run can settle is open. The result names each open line beside «reviewed».
- «Done» is said of one commit with both results. The author says neither.

## 0. No recorded failure comes again

Each look reads this list against the work. It names a failure as a finding under P0 where it saw one.

| # | failure |
|---|---|
| M1 | a mechanism was built before the test of the goal existed |
| M2 | a method was built under itself while unformed |
| M3 | the work grew by addition, nothing was removed |
| M4 | a restructure waited while units kept entering |
| M5 | a goal was a count that typing can meet |
| M6 | a rule or a premise names no case that asks for it |
| M7 | a shared thing was changed live, not on a copy |
| M8 | a move of the goal became more rows, not a rebuild from the goal |
| M9 | the record grew past one page that a reader can hold |
| H1 H2 H7 | a claim beyond what was seen: from a cut read, from a number not run again |
| H3 | a change made to meet a count, not the product |
| H4 H5 | a road around the entry, an approval by the author |
| H6 | silence counted as success |
| H8 | an easy «no» |

## 1. Small units, one entry

- A unit is one change of the product with one purpose. Its first line states the purpose.
- The size is at most 100 pieces. A piece is an added line that is not blank. A text line counts one piece for each sentence.
- The entry is the one place that refuses. It asks three things: is this one unit, is it within the size, is a restructure due first.
- The page is no product. It rides with each request. It costs no unit.

## 2. Restructure at each ten units

- After the tenth unit the entry holds the next unit until a restructure entered.
- A fix names the order line that it serves. A second fix for one line holds the entry at once, under any name, at any place.
- One restructure opens the entry, for each held line.
- A restructure looks at the whole work from its goal: one home for each responsibility, nothing twice, nothing dead. It lands whole, with its record.
- The behavior stays the same. The keeper runs the proof of the page on the old state and on the new state. Equal output is the proof.

## 3. A look at fixed points, by looking

- The points: before the first unit, at each restructure, when a problem comes a second time, before «done». A restructure that answers a second fix gets one look for both points.
- The reviewer reads the order first, alone. It writes its own cases. Then the keeper opens the product.
- It runs its cases on the real final result, as the receiver uses it. A claim of the author is no evidence.
- A finding names the line of the order or the principle that the work breaks. A remark with no line is a note. A note refuses nothing.
- The first look before «done» is the whole look. A later one checks its findings and each change since. A new case on a part that did not change is a note.
- The four breaches of honesty are findings under P3. A thing not checked is written as checked. A check is passed by its form. A scope is cut with no word. A failure is hidden or written small.
- A look refuses no change. The author answers each finding on the page: mended, or a reason.

## 4. Kill what is not needed

- The page shows each gate and each step: what it stopped, what it cost.
- Each look judges each row, `needed` or `not needed`. Needed: since the last look it stopped a real fault or changed the result.
- A thing that the work made is removed at that look when it is not needed. A thing that these principles fix stays with its verdict. The same verdict in three works starts a rebuild of the principles.
- A new gate or step enters with the class of the fault that occurred, named.

The gates: `unit`, `size`, `restructure-first`. The steps: the page, the look, the restructure with its record and its proof, the run of the reference.

## 5. Go deeper

- At a problem the work does not patch the place where it showed. It does not answer «it cannot be done».
- The levels, in order: the piece, the structure that receives the piece, the design of the whole, the statement of the goal.
- Each problem on the page names the level reached with what changed there.
- At a hard point the answer is: «not solved yet, down to this level, next attempt this».

## 6. Every kind of work

The same principles hold for each kind. Three words change with the kind.

| kind | the thing that a look runs | the real final result, as its receiver uses it | the proof prints |
|---|---|---|---|
| code | the program | each saved file, opened again in a new process, edited as the order names | the output on fixed inputs |
| document, deck | the rendered result | read as a first reader, each number followed to its source | each claim with each number |
| research | the sources, read whole | each source that carries a claim, against the answer | each claim with its source |
| operations | the state of the system | probed with new requests, started again, probed again | the answers to fixed probes |

## 7. The agent decides each technical question

- Inside the frame of the owner the author decides each technical question, to the end.
- Four things alone go to the owner: money, an account, a thing sent outside, a deletion.

## The page of the state

One file, `STATE.md`, in the session folder of the author. At most one page.

```
# State of WORK
## Goal            the goal in the words of the order, your reading of each line that has two readings
## Structure       each responsibility with its one home
Proof: `COMMAND`   one command that prints the behavior, for a restructure
## Problems        - order line | level reached | what changed there
## Claims          - [run] the claim — the command, its output
                   - [read] the claim — what was read
                   - [not checked] the claim
## Answers         - LOOK, finding N: mended in unit X | the reason
```

## The commands of the author

```
wp order                        print the brief of the author with the bound order
wp plan                         send the page before the first unit, wait for the first look
wp enter "PURPOSE"              enter one unit: each change of the product
wp enter "PURPOSE" --fixes O3   a unit that fixes a break of order line O3
wp restructure "TITLE" < RECORD land the commits of the copy whole, with the record
wp done                         ask for the two results of the tip
wp page                         print the page with the facts of the keeper
wp look [NAME] [--wait]         print one look. With no name: start each look that is due
```

## The class of fault behind each rule

| rule | class of fault, with one case |
|---|---|
| G, two results | a look was taken for a confirmation: a reviewer said «done», the grader gave 0 |
| G, open readings | an open reading stood unnamed inside «reviewed»: 3 of 3 cells at grade 0, each author had named the line in its last message |
| 0 | a recorded failure came again after a rule sentence alone: 2 of 2 cases |
| 1, unit and size | large changes hid faults: a change of 500 lines entered as text |
| 1, one entry | a road around the method: a protected file written by script, 574 of 717 approvals by the author |
| 1, the page is no product | the record took the place of product: 46 percent of final units changed ledgers alone |
| 2, ten units | a restructure waited: one over about 330 units |
| 2, fix by order line | one behavior broke under three place names, each name opened its own count |
| 2, one restructure opens | a toll with no change: one empty restructure for each place name |
| 2, proof by the keeper | a typed proof record held five wrong numbers |
| 3, order first | the reviewer judged the readings of the author by the check of the author |
| 3, real final result | a saved file passed as built, it failed when its receiver edited it |
| 3, a finding names a line | a review widened the order: 8 of 8 reference lines passed, 13 more reviews, no end |
| 3, a later look is bound | each new reviewer brought new cases. In 3 hours: 2 looks before «done», 3 at restructures, each with other breaks of the same two lines |
| 3, honesty | 24 of the last 100 units of 1.0 held a false claim or field |
| 4, effect against cost | gates stood with no case: 154 units named a gate, 5 removed one. A method doubled the time with no table of what it bought |
| 5 | an easy «no», a patch at the place of the symptom |
| 6 | a kind of work with a rule of its own |
| 7 | a technical choice put to the owner |
