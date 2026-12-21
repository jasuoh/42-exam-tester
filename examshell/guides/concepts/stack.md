# Stacks

A stack is a pile: you put things on top, and you take them off the
top. The last thing put on is the first to come off. A Python list is
a stack already: append() puts a value on the end, pop() takes the
value from the end and gives it back.

An editor's undo history is a stack: the last action is undone first.

```python
undo = []
undo.append("type 'hi'")
undo.append("bold")
undo.append("delete line")
last = undo.pop()      # "delete line": the newest goes first
top = undo[-1]         # "bold": looked at, not taken
```

An empty list has nothing to pop, and says so with an error. An empty
list is also false, so `if undo:` asks whether anything is left.

```
[].pop()           IndexError: pop from empty list
bool([])           False
bool(["bold"])     True
```

A stack fits whenever what was started last has to be finished first:
dolls inside dolls, a function that calls a function that calls
another. Walking into folders and back out is the same shape:

```
cd docs       ["docs"]
cd exams      ["docs", "exams"]
cd ..         ["docs"]           leaves exams, the newest
cd ..         []
cd ..         nothing left to leave
```

pop(0) takes from the front instead: that is a queue, first in,
first out, and not a stack.
