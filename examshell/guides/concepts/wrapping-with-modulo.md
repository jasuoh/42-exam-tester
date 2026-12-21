# Wrapping around with %

Some counts go round in a circle: the hours on a clock, the days of
the week, seats around a table. After the last one comes the first
again. The remainder operator % does that wrap in one step.

`a % n` is what is left when a is divided by n. For a positive n it
is always between 0 and n - 1, however large a is:

```
(10 + 5) % 12      3      5 hours after 10, on a clock of 0 to 11
(4 + 3) % 7        0      3 days after day 4, in a week of 0 to 6
100 % 7            2      100 days on lands where 2 days on does
```

Going backwards wraps too. In Python, with a positive n the result
stays between 0 and n - 1 even when a is negative; in C, -1 % 12 is
-1, so C code often adds n first. Python needs no such fix.

```
(1 - 3) % 7        5      3 days before day 1
-1 % 12            11
```

A whole number of rounds brings you back where you started. So a big
count can be cut down with % n first, and nothing changes:

```
(2 + 14) % 7 == (2 + 0) % 7      True
```

`% 0` raises ZeroDivisionError: a circle with no seats has nowhere
to go. An empty circle has to be handled before the %.

The circle has to start at 0 for this to work. Months run from 1 to
12, so count them from 0 first: November is 10. Three months on is
13, and 13 % 12 is 1, the second month counted from 0: February.
