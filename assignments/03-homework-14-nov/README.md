# Python Homework — 14 November

Two independent coding questions for Python lists, dictionaries, loops,
conditionals, and basic calculations. Each solution reads the specified
commands or values from standard input and prints only the required output.

## Q1. Simple Expense Summary

Read a count and that many non-negative integer expenses. Store them in a
list, then calculate total, average, and highest using loops (without `sum()`
or `max()` for the main calculations). Output labels and two-decimal average
format are checked exactly.

## Q2. Contact Book

Maintain numeric contact IDs mapped to phone-number strings. Process `ADD`,
`VIEW`, `SEARCH`, `UPDATE`, and `DELETE` commands. Duplicate adds preserve the
existing number; `VIEW` lists contacts in ascending numeric ID order. Output
responses are checked exactly.

The `questions` directory contains the full prompts and automatic test cases.
Evaluate with `python main.py --assignment 03-homework-14-nov --question q1
--submission <path-to-q1.py>` (use `q2` for the contact book).

Automatic tests assess input/output behavior. Discuss code readability,
understanding, and the listed edge cases during review as well.
