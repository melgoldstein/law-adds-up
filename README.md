# Does the law add up?

An AI that checks a document leaves two questions open: **Is its alarm true? And what did it miss?** This project answers both on the worked examples of the US tax regulations, the passages that show people how to calculate their tax.

* **138 of 8,683 worked examples do not add up, as far as a program and three AI runs can tell.** No tax lawyer has checked them. They hold 147 contradictions (140 wrong amounts, 7 wrong years, labels or references), and half of these have been law for 28 years or longer.
* **The AI readers were tested while they worked.** We hid 409 typing slips in their pages and did not say so. Claude Sonnet 5.6 missed 15% of them, Claude Haiku 5.5 35%, a script without AI about 95%. But many slips contradict nothing, so nobody can see them. Of those that can be seen, Sonnet missed 1%, Haiku 18%, the script more than 90%. Sonnet read only one third of the law.
* **The law's own old mistakes are harder.** Where both read the same pages, Haiku missed 24 of the 48 that Sonnet found, and Sonnet missed 4 of the 28 that Haiku found.

![One red line for each contradiction, from the first yearly edition that prints it until today, and five calculations as the law prints them](docs/picture.svg)

Download this folder, open a terminal in it, and run:

```
python -m adds_up
```

This builds the page with all 147 contradictions from the recorded data and opens it. Python 3.10 or newer, nothing to install, no network, no account, a few seconds.

**The biggest limit:** a program checks that the numbers contradict each other. It cannot know whether the text really makes this calculation. Three AI runs decided that for each of the 147. In 19 of them the law itself prints the whole calculation, so there a pocket calculator is enough.

**Not the first list:** in December 2026 [Lexifina](https://github.com/lexifina/lean-us-law) published faults in US law that AI readers had found. 36 of our 147 are on that list, 111 are not. In the other direction: their list has 86 wrong numbers in our examples, and our judge can show 42 of these with a calculation. New here are the calculation that everybody can check, the age of each contradiction, and the measured share of what the AI misses.

## How it works

1. **An AI accuses.** It reads the law in random order. Every number carries a tag, such as `$62,250{n9}`. For each number that looks wrong the AI must write the right number and a calculation with these tags: `n9 -> $62,500 | n9 = n3 - n4`. (§ 1.1374-4 prints $62,250 = $122,500 − $60,000.)
2. **A program judges.** It computes with exact fractions and looks for an excuse: rounding, rounding on the way, brackets that the text left out, a loss without its minus sign, "about". Only if there is none, and the calculation becomes true with the right number, it says *contradiction*. This is the hard part: [`exact.py`](adds_up/exact.py).
3. **Three fresh AIs defend the printed text.** They do not know what the program said. A contradiction counts only if at least two of the three found no honest reading.
4. **Old editions show the age.** The same words are looked up in 29 yearly editions of the law, back to 1997.

## What did the readers miss?

In 300 of the examples that Haiku read, and in 109 of Sonnet's, a fixed random rule changed one digit or swapped two. The readers knew that a few examples contain a printing mistake. They did not know that we had planted some. Airports test their guards like that, with pictures of guns between the real suitcases. Many slips hit a number that no calculation uses, so nobody can notice them. To sort these out, a third group of AI runs was told where each slip is and had to show it with a calculation. If the program accepted that calculation, the slip "can be seen". This is a strict sieve: 11 slips that the readers did find failed it, so they stand only in the column "all hidden slips".

| | hidden slips that can be seen | all hidden slips | false alarms in 1,000 examples of the real law |
|---|---|---|---|
| Claude Sonnet 5.6, one third of the law | **86 of 87 (99%)**, 95% interval 94% to 100% | 93 of 109 (85%) | 0.4 (only one) |
| script without AI, Sonnet's pages | 7 of 87 (8%) | 7 of 109 (6%) | 1.1 |
| Claude Haiku 5.5, the whole law | **191 of 234 (82%)**, 95% interval 76% to 86% | 195 of 300 (65%) | 6.6 |
| script without AI, Haiku's pages | 15 of 234 (6%) | 15 of 300 (5%) | 2.8 |

The script ([`pattern.py`](adds_up/pattern.py)) is the simple opponent. It finds calculations that the text writes out, such as "$62,250 ($122,500 − $60,000)", and uses the same judge. A false alarm is an accusation that the judge let pass and the defenders did not. Of the 147 real contradictions Haiku found 114, Sonnet 52 in its third of the law, and the script 21; 5 of them no AI saw. (One of these 5, in § 1.162-31, was the sample in our question to the readers.)

**A hidden slip is easier to find than a real old mistake.** 2,680 examples were read by both models as they stand in the law. There Sonnet found 48 real mistakes, Haiku 28, and 24 were the same. So Haiku found 50% of Sonnet's real mistakes, although it finds 82% of the hidden slips. And of five mistakes that the government once printed and later corrected, put back into Haiku's pages, it found two (a sixth one could not be counted, see the notes; Haiku missed it too). Slips that a random rule makes are a good test, but they flatter the reader. Two thirds of the law were read by Haiku alone, so we expect more mistakes there.

## What are the judge and the defenders worth?

* **The judge does not throw away the truth:** of the right accusations of hidden slips it refused 17 of 204 from Haiku and 5 of 97 from Sonnet. But in the real law it refused 18 accusations that the defenders would accept, most of them about a rounded number or its last digit. They are not in our count.
* **The judge alone is no filter for false alarms.** Of 94 accusations of the real law that the defenders called false, it had let 83 pass. Without the 25 of the script it is 58 of 69. Often the reader compares numbers that do not belong together, for example a value before a merger with one after it, and then they do contradict each other. The judge is there for something else: no contradiction in the list rests on the arithmetic of an AI.
* **The defenders filter well, as far as we can test it.** Between the real accusations we gave them 40 hidden slips and 40 false claims, without a hint. A false claim is a right calculation of the law with one number exchanged. They gave up on 39 of 40 hidden slips and on 0 of 40 false claims.

## Tests that could have failed

[PLAN.md](PLAN.md) was committed before the measurement. It names results that would prove the idea wrong:

| Wrong if … | Result | |
|---|---|---|
| fewer than 50 confirmed contradictions in the whole title | 147 | passed |
| a reader finds less than twice as many hidden slips as the script | 13 times and 13 times as many | passed |
| the judge refuses more than 10% of the right accusations of hidden slips | 8.3% and 5.2% | passed |
| … or keeps more than half of the accusations that the defenders call false | keeps 83 of 94 | **failed** |
| the readers find less than half of the wrong numbers on Lexifina's list that our judge can show | Haiku 27 of 37, Sonnet 14 of 17, script 6 of 37 | passed |
| the median age of a contradiction is under 10 years | 28 years | passed |

The failed one changed this text: we no longer call the program a filter for false alarms.

## Try it on your own text

```
python -m adds_up check docs/sample.txt                   # without AI: calculations that the text writes out
python -m adds_up ask docs/sample.txt                     # prints a question with tagged numbers: paste it into any AI chat
python -m adds_up judge docs/sample.txt docs/answer.txt   # the program judges what the AI answered
```

`docs/sample.txt` is an invented report with two mistakes, `docs/answer.txt` is the real answer of Claude Haiku 5.5. The script finds one of the two, the AI both.

Good to know: `check` only sees calculations in one of three forms, `$30 ($10 + $20)`, `$10 + $20 = $30` and `$30 = $10 + $20`. When in doubt it says nothing. For everything else you need the AI. Both commands read the American style (`1,234.56`) and no units such as km or hours. They are kind to round prices: `$5,020 = 40 × $125` passes, because $125 may be a rounded $125.50.

## Nearest projects

* **[Lexifina, lean-us-law](https://github.com/lexifina/lean-us-law)**: AI readers list about 65,000 faults of all kinds in US law. Its wrong numbers rest on AI readings; it gives no calculation that a program has checked, no miss rate and no ages.
* **[statcheck](https://github.com/MicheleNuijten/statcheck)** recomputes p-values in psychology papers and forgives rounding. A kind but exact judge is its idea. It reads one fixed notation; here an AI finds the calculation in free text.
* **[FinVerBench](https://arxiv.org/abs/2605.29586)**, **[FIND](https://arxiv.org/abs/2512.18601)** and **[Skepthical](https://arxiv.org/abs/2611.17052)** put mistakes into financial reports and papers to test AI checkers. Here they are hidden inside the real job.
* **[Catala](https://github.com/CatalaLang/catala)** turns law into programs. It needs the rule; this project only needs the printed numbers.

Three AI searches, independent of each other, found no earlier work that lets an AI accuse with a calculation, judges it exactly, and measures on the same pages what was missed.

## The files

| File | What it does |
|---|---|
| [`exact.py`](adds_up/exact.py) | when do printed numbers really contradict each other? |
| [`tagger.py`](adds_up/tagger.py) | finds every number, its exact value and its last printed place |
| [`judge.py`](adds_up/judge.py) | one accusation in, one verdict out |
| [`pattern.py`](adds_up/pattern.py) | the opponent without AI |
| [`sting.py`](adds_up/sting.py) | hides known mistakes and builds the pages for the readers |
| [`findings.py`](adds_up/findings.py), [`history.py`](adds_up/history.py) | defenders and their votes; the yearly editions |
| [`score.py`](adds_up/score.py), [`facts.py`](adds_up/facts.py) | the measured numbers on this page |
| [`page.py`](adds_up/page.py), [`ecfr.py`](adds_up/ecfr.py) | the page and the picture; the official XML cut into examples |

`python -m adds_up score` computes the measured numbers again from the recordings in `data/` and compares them (about a minute). Only the ages are taken from `data/findings.json`: `python -m adds_up ages FOLDER` computes them again and downloads 420 MB of old editions for that. `python -m pytest` runs 269 tests (about a minute, needs `pip install pytest`). `score` also builds the pages of all readers, defenders and helpers again and compares their SHA-256 with the recorded ones.

## Honest notes

* **An AI (Claude) wrote the code, the tests, the plan and this text, and searched for earlier work.** No tax lawyer has checked the findings.
* All AI runs are from 29 December 2026: 535 by Claude Haiku 5.5 and 179 by Claude Sonnet 5.6 as readers, 111 by Claude Opus 5.6 as defenders and 28 as helpers who were told about the slips. The readers ran at effort "low". They all ran as subagents inside Claude Code. Their settings, such as temperature and system text, could not be fixed.
* Sonnet read only one third of the law, because our AI runs were limited. The pages were read in random order, so this third is a random sample.
* A run does not count if it used anything outside its folder: 11 of Haiku (eight called a tool of Claude Code that has nothing to do with the task, three read or wrote a file elsewhere) and 5 of Sonnet (a small script in a temporary folder). All but one were repeated. These notes are our own log, the recordings cannot prove them.
* 58 runs of Sonnet read their own long output back from a file that Claude Code keeps outside the folder; we compared these files with the page of the run, nothing else was in them, and the runs count.
* The judge was changed after Haiku's answers were known. The last big change was committed when most runs of Sonnet were already finished. But on Sonnet's hidden slips today's judge gives the same verdict, all 101 times, as the judge that was committed before Sonnet's first run. So Sonnet's hidden slips are the fair test of the judge. A late repair reads examples that an answer names twice. It gave Haiku two more accusations and Sonnet none.
* One of the two new accusations of Haiku is about § 1.45Q-5: $27,610,000 for 1,000,000 tons, printed as $27.16 a ton. No defender read it, so it is not among the 147. Counting only slips that "can be seen", and the column of false alarms, were added after PLAN.md.
* **A contradiction does not say which number is wrong.** "Should be" is only the number that makes the calculation true. Only the agency can say what the text should be.
* Another AI (Claude Opus 5.6, 31 December) read all 147 again. Its notes are in the file named below, its run is not recorded. In 10 it thinks that another number of the same calculation is the misprint, and in 2 it could not decide; the page says so there ([`proofread.json`](data/proofread.json)).
* In five examples (§§ 1.123-1, 1.401(m)-2, 1.1248(f)-2, 1.1272-1, 1.1502-36) two of the contradictions probably come from one slip, such as two swapped numbers, so about 142 separate slips stand behind the 147.
* A wrong number in an example does not make the rule wrong. This is no legal or tax advice.
* The oldest edition with text online is from 1997, and volumes 3, 6 and 17 of 1997, 7 of 1999, 10 and 12 of 2002 are missing there. Volumes 6, 14 and 16 of 1998 hold only a list of form numbers. So "1997 or earlier", "1998 or earlier" and "1999 or earlier" can mean much earlier.
* An old edition counts only if all numbers of the calculation stand there in the same words. So an age is a minimum: a text that was reworded or moved to another section starts again.
* 144 examples hold pictures, mostly formulas, that neither the readers nor the defenders saw. 8,894 examples have at least three amounts. 5 of them are left out: our converter damaged a power or a number in 4, and in one the tags gave away an old mistake that we had put back. 206 more were seen only with a hidden mistake in them. That leaves 8,683. And 12 long ones are cut after 30,000 characters.
* The recordings hold the answers, the names of the tools that a run used, and the SHA-256 of the page that it read. Folder paths were replaced by `<folder>`.
* Tested on Windows 11 with Python 3.12. Linux: not tested yet (the file for GitHub's checks is ready).

## Licence

Code: MIT. The regulations and the corrections in the Federal Register are works of the US government and in the public domain. `data/lexifina_26.json` comes from Lexifina, CC0 1.0.
