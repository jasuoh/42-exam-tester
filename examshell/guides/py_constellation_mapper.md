concepts: copies-and-aliasing

## What does it really ask?
? A star comes as (row, col). In the list of strings you return,
? which of the two picks the string, and which the character in it?
The row picks the string: row 0 is the first string, the top of the
grid. The column picks the character inside that string, counted from
the left. (0, 0) is the top-left cell.

```
dim 4, star (0, 3)      dim 4, star (3, 0)
...*                    ....
....                    ....
....                    ....
....                    *...
```

Mix the two up and every star lands in its mirror cell across the
diagonal. On a shape that is the same in its mirror, a diagonal or a
plus, nothing shows: test with a star off the diagonal.

## Changing one character
? A row is the string "....". Can you set its third character to `"*"`
? in place? If not, what can you change in place?
predict: list("....") == [".", ".", ".", "."] = True
No: strings cannot change. `row[2] = "*"` raises TypeError, whatever
row holds. A list can change, and a list of single characters turns
back into a string with join().

```
list("ooooo")          ['o', 'o', 'o', 'o', 'o']
set index 1 to "x"     ['o', 'x', 'o', 'o', 'o']
"".join() of that      "oxooo"
```

## One row, or many?
? You build the grid as a list of rows and put one star into row 0.
? Can the star show up in another row too?
It can, if the rows are one list listed several times. `*` on a list
of lists repeats the same row, it copies nothing: set a cell in one
of them and every row shows it. Each row needs a list of its own.

```
star (0, 1), dim 3, rows shared     rows separate
.*.                                 .*.
.*.                                 ...
.*.                                 ...
```
see: copies-and-aliasing

## Off the map
? In a grid of 3 rows, a star at (5, 5) raises IndexError. What does
? a star at (-1, 0) do?
predict: [7, 8, 9][-1] = 9
Worse: nothing warns you. A negative index counts from the end, so -1
is the last row, and the star lands there. The subject wants every
star outside the grid ignored, the negative ones included: a row and
a column count only from 0 up to dim - 1. dim itself is outside
already.

The same cell listed twice is still one star: a `"*"` put on a
`"*"` changes nothing. And a dim of 0 or less gives [], no rows at all.

How you build the rows, place the stars and turn the rows into
strings is yours.

## hints
[empty list]
1: It fails with no stars. Still dim rows of dots; a dim of 0 gives [].
2: The size comes from dim alone; with no stars every cell is a dot.
[single element]
1: It fails with one star. Is it inside the grid at all? Try (dim, dim).
2: Only 0 up to dim - 1 is inside; dim and anything above is ignored.
[default]
1: Compare grids: a star in every row, in its mirror cell, or off the map?
2: A list per row, grid[row][col], and only 0 to dim - 1 counts, never -1.
