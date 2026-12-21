# Copies and aliasing

A name does not hold a list; it points at one. Assigning a list to a
second name gives the same list a second name, it copies nothing.

```python
a = [1, 2]
b = a
b.append(3)        # a is [1, 2, 3] too: a and b are one list
```

A function gets the caller's list the same way. Change it in place,
with append(), sort(), reverse() or `lst[i] = ...`, and the caller
sees the change after the call. When a task asks for a NEW result, the
input must come back as it was.

A slice, list() or copy() makes a new outer list, but only a shallow
copy: the items inside are the same objects. For a list of lists that
means the inner lists are shared.

```python
grid = [[1, 2], [3, 4]]
twin = grid[:]          # a new outer list
twin[0].append(9)       # grid is [[1, 2, 9], [3, 4]] too
twin is grid            # False
twin[0] is grid[0]      # True
```

A new inner list has to be built for each row: a slice of the row,
list(row), or a list you fill yourself.

The same trap appears when building a grid with `*`:

```
[[0] * 3] * 2                       one row, listed twice
[[0] * 3 for _ in range(2)]         two separate rows
```

Set one cell in the first grid and it changes in both rows; in the
second only in its own row.
