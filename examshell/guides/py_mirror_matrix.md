concepts: reversing, copies-and-aliasing

## What gets turned around?
? Picture the matrix as a grid. Does the mirror swap left and right, or
? top and bottom?
predict: [[1, 2], [3, 4]][::-1] = [[3, 4], [1, 2]]
Left and right. Reversing the outer list swaps top and bottom: the
rows change places, but each row stays as it was. The subject wants
the opposite: every row turned around on its own, every row in its
place.

```
grid         top-bottom    left-right
a b c        g h i         c b a
d e f        d e f         f e d
g h i        a b c         i h g
```

A one-column matrix like [[1], [2], [3]] tells the two apart: left
and right changes nothing in it, top and bottom does.

## New, or the same one?
? However you turn a row around: do you get a new row, or is the row
? inside the matrix you were given turned itself?
predict: [1, 2, 3].reverse() = None
It depends on the tool. A slice builds a new list and leaves the row
alone. reverse() turns the row itself around and returns None, so
`row = row.reverse()` leaves you with None.

The caller still holds the matrix it passed in. Reverse its rows in
place and you change the caller's data: the subject asks for a NEW
matrix. The grader here warns that your function modified its input;
the result may still be right, the habit is not.

Copying the outer list is not enough either: `matrix[:]` is a new
list of the same rows, so reversing those rows in place still
changes the caller's.
see: reversing
see: copies-and-aliasing

## No rows, empty rows
? What is the mirror of [], a matrix with no rows? And of [[]], one row
? with nothing in it?
predict: [][::-1] = []
A walk over no rows runs zero times, and an empty row turned around
is an empty row. So [] stays [] and [[]] stays [[]], with no special
case. As many rows come out as go in, each as long as before.

Code that reads matrix[0], or len(matrix[0]), breaks on []. How you
build the new rows and collect them is yours.

## hints
[single element]
1: It fails on a matrix with one row, maybe an empty row like [[]].
2: One row is still a row to turn around; an empty row stays empty.
[empty list]
1: It fails on [], a matrix with no rows. The answer is [].
2: No rows means a loop that never runs; check code that reads matrix[0].
[default]
1: Look at the order of the rows in your result: did they change places?
2: Mirror each row on its own; the rows themselves stay where they are.
