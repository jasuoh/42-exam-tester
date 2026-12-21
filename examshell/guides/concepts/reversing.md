# Reversing a list or a string

Python has three ways to turn a sequence around, and they differ in
what they give back and in what they change.

```
s[::-1]          a new reversed copy; works on lists and strings
reversed(s)      an iterator over s from the back; list() it to see it
lst.reverse()    turns the list itself around and returns None
```

```python
word = "drawer"
back = word[::-1]          # "reward"; word is unchanged

nums = [1, 2, 3]
copy = nums[::-1]          # [3, 2, 1]; nums is still [1, 2, 3]
nums.reverse()             # nums is now [3, 2, 1]
```

Strings cannot change, so they have no reverse() method: slicing or
reversed() are the usual ways. reversed("abc") is not a string; turn
it into one with "".join(reversed("abc")).

The classic trap is keeping the result of reverse():

```python
nums = [1, 2, 3]
nums = nums.reverse()      # nums is now None
```

The slice `[::-1]` reads as "from end to start, step -1". An empty
sequence reverses to an empty one, and one item reverses to itself:
no special case needed for either.

```
[][::-1]       []
"x"[::-1]      "x"
```
