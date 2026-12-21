# Keeping the first of each

Walk a sequence from the left and keep a value only the first time you
meet it. Later copies are dropped; the order of the first meetings is
kept.

```
input:   3  1  3  2  1
kept:    3  1  .  2  .        result [3, 1, 2]
```

To know whether a value is new, something has to remember what you
have kept. The simplest memory is the result itself: a value is new
exactly when it is not in there yet.

```python
nums = [3, 1, 3, 2, 1]
kept = []
for n in nums:
    if n not in kept:
        kept.append(n)
```

The same works on strings, one character at a time: `in` asks whether
a character occurs in a string, and `+` glues a character to the end.

`in` on a list or a string looks at every item until it finds one, so
for long inputs a separate set of seen values is faster: a set answers
`in` in one step. The set only remembers; the order still comes from
the walk.

Why not just `set(nums)`? A set keeps each value once, but it has no
order: it can show its values in any order, and for strings that
order can change from one run of Python to the next. Sorting the set
gives sorted order, which is not the order of the input either.

```
set([3, 1, 3, 2, 1])       {1, 2, 3}    the 3 that came first is gone
list(dict.fromkeys(nums))  [3, 1, 2]    dict keys keep insertion order
```
