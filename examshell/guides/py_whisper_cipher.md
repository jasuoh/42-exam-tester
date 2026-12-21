concepts: wrapping-with-modulo, character-tests

## Letters as numbers
? To shift "c" by 2 you need "e". How do you get from a letter to a
? number you can add to, and back to a letter?
predict: chr(ord("c") + 2) = "e"
ord() gives the code of a character, chr() turns a code back into
one. The lower-case letters a to z have the codes 97 to 122, one after
the other; the capitals A to Z have 65 to 90.

```
ord("a")     97
ord("A")     65
chr(100)     "d"
```

## Past the end
? Shift "y" by 3. What does adding 3 to its code give, and what should
? it give?
predict: chr(ord("y") + 3) = "|"
121 + 3 is 124, and that is "|", not a letter. The alphabet goes
round in a circle: after z comes a again, so "y" shifted by 3 is "b".

That is a wrap with %, and % wraps a circle that starts at 0. The
codes start at 97, so count each letter from a first: a is 0, y is
24, z is 25. Then any shift wraps, however large: 26 or 52 bring a
letter back to itself, -29 lands where -3 does. Python's % stays in 0
to 25 for a negative number too, so a shift to the left needs no fix.

```
(24 + 3) % 26      1       y is 24: three on is 1, b
(2 - 5) % 26       23      c is 2: five back is 23, x
```
see: wrapping-with-modulo

## Two alphabets
? "Zz" shifted by 1 gives "Aa". If you count every letter from "a",
? where does "Z" land?
predict: ord("Z") - ord("a") = -7
At -7, outside the circle: the capitals come before the lower-case
letters, with six other characters in between. Wrapped and counted
back from "a", the "Z" turns into a lower-case letter: the case is
lost.

Capitals and lower-case letters are two separate circles of 26 each.
Count a capital from "A" and a lower-case letter from "a", and go back
to the same one after the wrap: the case stays.

Digits, spaces and punctuation are on neither circle: they come back
unchanged. isalpha() is True for "é" too, which is on neither
circle; a comparison like `"a" <= c <= "z"` asks for a to z only.
see: character-tests

## Nothing to shift
? What comes back for ""? And for a shift of 0?
The text as it was: "" gives "", and a shift of 0 moves no letter.
Neither needs a special case.

How you pick the circle for each character, and put the result
together, is yours.

## hints
[empty string]
1: It fails on "". The answer is "".
2: No characters, nothing to shift; check code that reads text[0].
[negative number]
1: It fails with a negative shift. "a" shifted by -1 is "z".
2: Wrap both ways: Python's % 26 stays in 0 to 25 for negatives too.
[default]
1: Find the first wrong character. Try "z" by 1, "Z" by 1 and "a" by 27.
2: Count each letter from its own a or A, wrap with % 26, count back.
