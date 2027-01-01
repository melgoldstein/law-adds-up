# Plan, written before the measurement

**Question.** How many printed numbers in the worked examples of today's US tax regulations cannot be right, how long has each of them been law, and how
many such mistakes does an AI proofreader miss?

**Text.** Title 26 of the Code of Federal Regulations, official XML of 23 December 2026. A program cuts it into worked examples. All 8,894 examples with at
least three amounts are read (rule in `adds_up/ecfr.py`; 12 longer than 30,000 characters are cut there).

**Readers.** Claude Haiku 5.5 and Claude Sonnet 5.6, each alone, effort "low", inside Claude Code. One run reads about 40,000 characters: neighbouring
examples stay together, the order of the runs is random (seed 2026). If a usage limit stops the reading, the runs that finished are a random part of the
law, and the README gives their share. A reader accuses a number and must bring a calculation as proof. The exact text of the question is
`adds_up/question.txt`. The 100 examples of the first try and the examples that the script without AI accused were used while building; they are listed in
`data/seen_while_building.json`.

**Judge.** `adds_up/judge.py`: an accusation counts only if the calculation uses printed numbers, stays false under every harmless reading (rounding,
rounding on the way, other brackets, sign, percent), and becomes true with the right number.

**Hidden mistakes.** While reading the law, each reader also meets mistakes that we know: 300 random examples per reader (never the same for both, never one
that was used while building) get one typing slip by the fixed rule in `adds_up/sting.py`, and six real mistakes that the government once printed and later
corrected are put back.

**Second opinion.** Three fresh Claude agents get every accusation of the unchanged law, thrown out or not, in random order. They do not know what the
judge said and are asked to defend the printed text. A wrong number is *confirmed* if the judge proves it and at least two of three defenders give up.

**Opponent.** `adds_up/pattern.py`, a script without AI that finds written calculations and uses the same judge. And the public fault list of Lexifina
(CC0, December 2026), the only earlier list that we found.

**What would prove the idea wrong**

1. Fewer than 50 confirmed wrong numbers in the whole title (scaled to the share that was read).
2. A reader finds less than twice as many hidden slips as the script.
3. The judge throws out more than 10 % of the right accusations of hidden slips, or keeps more than half of the accusations that the defenders call false.
4. The readers find less than half of the number faults in Lexifina's list that lie in our examples and that the judge can prove.
5. The median age of a confirmed wrong number is under 10 years (then it is no story about old mistakes).

Every result is reported, also a failed one.
