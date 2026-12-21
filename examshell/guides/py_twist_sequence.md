concepts: wrapping-with-modulo, copies-and-aliasing

## Which way, and how far?
? Rotating [10, 20, 30, 40] right by 1: which value comes to the
? front? And after four rotations by 1, where are you?
The last value comes to the front: [40, 10, 20, 30]. Every value moves
one place to the right, and the one at the end wraps round to the
front. Four steps on a list of four bring every value back home.

```
[10, 20, 30, 40]     k = 0
[40, 10, 20, 30]     k = 1
[30, 40, 10, 20]     k = 2
[20, 30, 40, 10]     k = 3
[10, 20, 30, 40]     k = 4     back where it started
```

## k larger than the list
? k may be 100 for a list of 6. Do you need to turn 100 times? And
? what happens if you take the last 5 values of a list of 3?
predict: [10, 20, 30][-5:] = [10, 20, 30]
A slice that reaches past the start just stops there: no error, the
whole list. So a cut that only works for small k gives a wrong answer
for a big one, and nothing warns you.

Every len(arr) steps make a full turn that changes nothing. Only the
steps left over after the full turns count: 7 steps on 5 values are 2
steps, 100 steps on 6 values are 4. The remainder % gives exactly that
rest.
see: wrapping-with-modulo

## Nothing to turn
? What is 3 % len(arr) when arr is []? And when the steps left over
? come to 0, what must come back?
predict: [10, 20, 30][-0:] = [10, 20, 30]
`% 0` raises ZeroDivisionError, so the empty list needs its answer
before any remainder is taken: [] turned any number of steps is [].

When the rest is 0, the list comes back as it was. Careful with
negative indices there: -0 is just 0, so a slice that starts at -0
starts at the front and takes everything, not nothing.

## A new list
? The caller still holds arr after your call. Must it be unchanged?
? Do pop() and insert() on arr keep that promise?
No. pop() and insert() change the list itself, and the caller sees
the change. The subject asks for a NEW list: work on a copy, or build
the result from slices, since a slice is always a new list.

Where to cut, and which piece goes first, is yours.
see: copies-and-aliasing

## hints
[empty list]
1: It fails on [], with k above 0. The answer is [].
2: % len([]) divides by zero, and [] has no last value: answer it first.
[zero]
1: It fails with k = 0. The list must come back as it was.
2: Zero steps move nothing; and -0 is 0, so a cut at -k is then the front.
[default]
1: Which k fails: below the length, equal to it, above? Try 1, len, len + 1.
2: Right: the last values go to the front; each full turn changes nothing.
