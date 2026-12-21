concepts: two-pointers

## What does it really ask?
? Both lists are sorted already. Where can the smallest value of both
? be? Do you ever need to search inside a list?
At the front of one of them. Take it away, and the next smallest is
again at a front. You never search inside a list; you only compare
two fronts.

Gluing the lists together and sorting the lot gives the right result
too, and this subject does not forbid sorted(). But it sorts from
scratch what is sorted already, and other exercises forbid sorted().
The merge is the idea worth having.

## Two indices
? How do you remember what you have already taken from each list,
? without changing either list?
One index per list, pointing at its current front. Taking a value
moves only its own list's index, one step forward.

```
list1 = [2, 7]       i = 1    front: 7
list2 = [3, 4, 9]    j = 0    front: 3
```

The 3 is next, and j becomes 1. Equal fronts? Take either one: the
other waits for the next round, so [5] and [5] give [5, 5], both
kept. Negative numbers compare like any others.

pop(0) also takes a front, but it takes it out of the caller's list:
the lists come back changed after the call.
see: two-pointers

## When one list runs out
? list1 = [1, 3, 5], list2 = [2, 4, 6]. You take values while both
? lists still have a front. Which value is never taken?
predict: [2, 4, 6][2:] = [6]
The 6. After the 5, list1 has no front left, and a walk that only goes
on while both lists have one stops right there. Whatever is left in
the other list is sorted already, and no smaller than anything taken
so far: it belongs at the end, as it is. A slice past the end of a list
is just empty, no error.

That rest can be one value or nearly everything:

```
[1, 3, 5] and [2, 4, 6]       list1 runs out: 6 is left
[10] and [1, 2, 3, 4, 5]      list2 runs out: 10 is left
```

## Empty lists
? What if one list is empty from the start? And both?
An empty list is one that has run out before you begin: the rule from
the last step covers it, no special case needed. [] and [1, 2, 3]
give [1, 2, 3]; two empty lists give []. Code that reads list1[0]
before checking is the one that breaks.

How the walk and the rest fit together is yours.

## hints
[empty list]
1: It fails when a list is empty. The answer is the other list, all of it.
2: An empty list has run out before you start; the rest is the other one.
[single element]
1: It fails when one list holds a single value. Is a value missing?
2: Once the short list runs out, the rest of the other list still counts.
[default]
1: Look at the end of your result: is the last value, or a run, missing?
2: When one list runs out, what is left in the other goes on the end.
