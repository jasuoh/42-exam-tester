concepts: wrapping-with-modulo

## What does it really ask?
? [3, 2, 1] holds every value of [1, 2, 3], each once. Is it a
? rotation of it? What does a rotation keep that a shuffle does not?
No. A rotation keeps the order around a circle. Seat the values at a
round table: every rotation is the same table, read from another
seat. Each value keeps its neighbour on the right, and the last
value's right-hand neighbour is the first.

```
a b c d      the table, read from seat 0
c d a b      read from seat 2: a rotation
b c d a      read from seat 1: a rotation
d c b a      read backwards: same values, not a rotation
```

So "the same values" is not enough. [3, 2, 1] is [1, 2, 3] read
backwards, and the answer is False.

## Where does it start?
? To compare the two lists you need the seat where the second one
? starts. Is index() of its first value always that seat?
predict: ["x", "y", "x", "z"].index("x") = 0
Not when that value occurs more than once. index() gives the first
place only, and the rotation may start at another one.

```
a = x y x z      b = x z x y
from seat 0      x y x z      y is not z: no
from seat 2      x z x y      every value matches: yes
```

A value that occurs twice gives two seats to try, and only one of
them may fit. And one seat has to fit every position at once: a check
that lets each value find a match anywhere in the other list says yes
to [3, 2, 1].

## Around the end
? Read from seat 2 in a list of 4 values. Which places do you read,
? in which order, and what comes after the last place?
predict: (2 + 3) % 4 = 1
After the last place comes the first one again: the reading wraps
round to the front.

```
seats = ["Ana", "Bo", "Cy", "Di"], read from seat 2
i = 0    seat 2    Cy
i = 1    seat 3    Di
i = 2    seat 0    Ana     wrapped
i = 3    seat 1    Bo
```

The remainder % does that wrap in one step, without a list being
built for every seat.

The subject forbids deque.rotate(), and the tester rejects every
call named rotate, your own helper too.
see: wrapping-with-modulo

## Lengths, and nothing at all
? [1, 2] and [1, 2, 1]: is there a seat to start from? And two empty
? lists: how many seats are there to try?
predict: list(range(0)) = []
Lists of different lengths are never rotations of each other. Check
that first: a comparison that stops at the shorter list can say yes,
and one that walks the longer one can read past the end of the other.
[1, 2, 3] against [] is False for the same reason.

Two empty lists have no seat at all, so a loop over the seats never
runs, and a "found one" inside it never happens. The subject says
they are a rotation all the same: True. One value against itself is
a rotation by zero steps: [5] and [5] give True.

How you try the seats, and when you may stop, is yours.

## hints
[empty list]
1: It fails with an empty list. [] / [] is True; [1, 2, 3] / [] is False.
2: Lengths differ: never a rotation. [] / [] is True with no start to try.
[single element]
1: It fails with one value each. [1] / [1] is True, [1] / [2] is False.
2: Zero steps is a rotation too: every list is a rotation of itself.
[default]
1: Which pair fails: the same values reversed, a value twice, two lengths?
2: Lengths must agree, and one start must fit every place; try each.
