concepts: two-pointers

## What does it really ask?
? Every input list is already sorted. Where can the smallest value of
? all of them be?
At the front of one of the lists, so it is the smallest of the fronts.
Take it away, and the next smallest is again at the front of some
list. You never search inside a list; you only ever look at fronts.
Gluing the lists together and sorting would throw that away, and the
subject forbids it.

## Two lists, two indices
? How do you remember what you have already taken, without changing
? the input lists?
One index for each list, pointing at its current front. Taking a
value moves only its own list's index, one step forward.

```
a = [1, 4, 9]    i = 1    front of a: 4
b = [2, 3]       j = 0    front of b: 2
```

The 2 is next, and j becomes 1. Equal fronts? Take either one: the
other waits for the next round, so every duplicate ends up in the
result.
see: two-pointers

## When one list runs out
? Index i has reached len(a). What happens if you read a[i] now, and
? what is still left to do?
predict: [4, 8, 9][3:] = []
Reading a[i] raises IndexError, so a list whose index has reached its
length must drop out of the comparison. A slice past the end is just
empty, no error. What is left in the other list is already sorted and
no smaller than anything you took.

## Empty lists, many lists
? What if a list is empty from the start? What if there are five
? lists, or none at all?
An empty list is one that has run out before you begin: the rule from
the last step covers it, no special case needed. No lists at all merge
into an empty list.

And five lists instead of two: what does your two-index idea turn
into? That choice is yours.

## hints
[empty list]
1: It fails when there are no lists at all. The answer is an empty list.
2: With no lists there is no first list; check code that reads one anyway.
[single element]
1: It fails with only one inner list, and that list may be empty.
2: An empty list has no front: compare an index with its length first.
[default]
1: Compare with the expected result: is a value missing, doubled or late?
2: Two pointers: which index moves after a take, and when a list drops out.
