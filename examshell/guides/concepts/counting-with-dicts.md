# Counting with a dict

A dict can map each value to how often it occurs. Walk the input once:
a value met for the first time starts at 1, a value met again goes up
by one.

```python
words = "the cat saw the dog and the cat".split()
counts = {}
for w in words:
    counts[w] = counts.get(w, 0) + 1
# counts == {"the": 3, "cat": 2, "saw": 1, "dog": 1, "and": 1}
```

`counts[w] += 1` alone raises KeyError the first time a word comes
up: there is no count yet to add to. get() with a default of 0 covers
that, and so does an `if w in counts` first.

A count keeps what a set throws away. A set holds each value once and
forgets how often it came; a count remembers both.

```
set(["red", "red", "blue"])       {'red', 'blue'}         how often? gone
counts of the same                {'red': 2, 'blue': 1}
```

For one value, a string or a list can count by itself, but it walks
the whole sequence each time:

```
"banana".count("a")               3
[4, 1, 4, 4].count(4)             3
```

collections.Counter does the dict walk above for you:

```
Counter(["red", "red", "blue"])   Counter({'red': 2, 'blue': 1})
```

A value that never occurs is simply not in the dict; get(value, 0)
reads it as a count of 0.
