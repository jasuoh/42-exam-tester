# Two pointers

When two lists are sorted you rarely need to search them. Keep one
index into each list and only ever move an index forward. Each step
looks at one value from each list and moves one index, so after at
most len(a) + len(b) steps you are done.

Example: the smallest gap between a value of a and a value of b.

```python
a = [1, 8, 20]
b = [5, 9, 30]
```

```
i  j   a[i]  b[j]  gap   move
0  0     1     5     4   a[i] is smaller: i += 1
1  0     8     5     3   b[j] is smaller: j += 1
1  1     8     9     1   a[i] is smaller: i += 1
2  1    20     9    11   b[j] is smaller: j += 1
2  2    20    30    10   a[i] is smaller: i += 1
3  2   a is used up, stop                smallest gap: 1
```

Why move the smaller one? Everything after it in the other list is
bigger still, so the smaller value can only get further away. It is
done, and its index moves on.

The walk goes on while both indices are inside their lists:

```python
while i < len(a) and j < len(b):
```

Reading a[i] once i == len(a) raises IndexError. So for every task,
ask what is left to do when one list runs out. Here nothing is; in
other tasks the rest of the other list still matters.
