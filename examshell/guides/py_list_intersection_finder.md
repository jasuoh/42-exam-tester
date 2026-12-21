concepts: sets

## What does it really ask?
? Ana is free on Mon, Tue and Wed; Bo on Tue, Wed and Fri; Cy on Wed
? and Fri. Which days suit all three? Do Ana and Bo decide it?
Only Wed. Ana and Bo alone would pick Tue as well, but Cy is busy:
one list without the value is enough to keep it out. A value belongs
in the answer only when every list holds it, the last one as much as
the first.

```
Ana   Mon  Tue  Wed
Bo         Tue  Wed       Fri
Cy                   Wed  Fri
all three: Wed            Tue: not Cy    Fri: not Ana
```

Checking only the first two lists, or each list against the next,
gets this wrong.

## Where do you start?
? You keep the values common so far and narrow them down, list by
? list. What do they have to be before the first list is looked at?
predict: set() & {1, 2} = set()
Not nothing. Nothing narrowed down stays nothing: an empty start
gives an empty answer, whatever the lists hold. Before any list is
looked at, nothing has been ruled out yet. The first list itself is
a start that rules out only what it lacks.

```
start: Ana's days      Mon Tue Wed
narrowed by Bo's       Tue Wed
narrowed by Cy's       Wed
```

Every further list can only take values away, never add one.
see: sets

## Empty lists
? What if one of the lists is empty? And what if there are no lists
? at all: is there a first one to start from?
predict: len([[]]) = 1
An empty list holds no value, so no value is in every list: the
answer is []. Skipping the empty list as if it did not count gives a
wrong answer, and narrowing by it gives the right one, for free.

No lists at all means no first list: reading lists[0] raises
IndexError. The subject wants [] there. [[]] is not that case: it is
one list, an empty one. A single list is every list there is, so
[[8, 6]] gives [6, 8], and [[]] gives [].

## Once each, in order
? [[4, 9, 4], [9, 4, 4]]: how often is 4 in the answer? And in which
? order must the values come back?
predict: sorted({9, 4, 7}) = [4, 7, 9]
Once: the answer is unique, [4, 9]. And sorted ascending, whatever
the order in the lists. A set already holds each value once, but the
order it shows is not a promise; sorted() of it gives a list in
ascending order.

Counting how many lists hold a value is another way, if a list's
copies count once. Count every copy, and 7 in [[7, 7], [8]] is
counted twice, as often as there are lists, though [8] has no 7.

How you walk the lists and build the answer is yours.

## hints
[empty list]
1: It fails when there are no lists at all. The answer is [].
2: With no lists there is no first list; check code that reads lists[0].
[single element]
1: It fails with only one list, maybe empty: [[5]] gives [5], [[]] gives [].
2: One list shares all its values with itself: once each, sorted.
[default]
1: Compare results: a value not in every list, one missing, a repeat, order?
2: Every list must hold it, an empty one holds nothing; once each, sorted.
