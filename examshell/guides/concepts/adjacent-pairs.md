# Walking adjacent pairs

Many questions about a sequence are questions about neighbours: does
it ever go down, how often does a value repeat right away, where does
a run end. A sequence of n items has n - 1 neighbour pairs, and they
overlap: every item but the first and the last is in two of them.

```
[3, 5, 4, 4]      (3, 5)  (5, 4)  (4, 4)      4 items, 3 pairs
```

The plain way is an index that stops one short of the end, so that
i + 1 is still inside:

```python
temps = [3, 5, 4, 4, 1]
drops = 0
for i in range(len(temps) - 1):
    if temps[i + 1] < temps[i]:
        drops += 1
# drops == 2: 5 to 4, and 4 to 1
```

With `range(len(temps))` the last round reads temps[len(temps)], one
past the end, and raises IndexError.

zip() of the sequence and the sequence shifted by one gives the pairs
directly, and stops at the shorter of the two:

```
list(zip("abc", "abc"[1:]))     [('a', 'b'), ('b', 'c')]
list(zip("a", "a"[1:]))         []
```

Short sequences need no special case. With one item or none,
`range(len(s) - 1)` is range(0) or range(-1): both empty, so the loop
never runs and there is no pair to look at.
