concepts: adjacent-pairs, character-tests

## Which pairs count?
? In "123", is the 2 part of one pair or of two? And does "13" count:
? 3 is greater than 1, after all.
Two pairs: "12" and "23". Pairs overlap, so a character in the middle
belongs to the pair on its left and the pair on its right. And "13"
does not count: the second digit must be exactly one more than the
first, and the two must stand right next to each other.

```
"4567"     45, 56, 67           3 pairs
"4557"     45                   1 pair: 5 5 and 5 7 are not
"4x5"      no pair              the x stands between them
```

## Walking neighbours
? A string of length 5 has how many neighbour pairs? How many has a
? string of length 1, or the empty string?
predict: list(zip("abc", "abc"[1:])) = [('a', 'b'), ('b', 'c')]
One fewer than its length: 4 for length 5. A string of one character
has none, and neither has "". A walk over the indices 0 to len - 2
looks at each pair once, and on a short string it never runs: no
special case needed. Reading text[i + 1] with i at the last index is
what raises IndexError.
see: adjacent-pairs

## Letters are neighbours too
? To compare two characters you can turn them into numbers. What does
? int("b") do? And ord("b") - ord("a")?
predict: ord("b") - ord("a") = 1
int("b") raises ValueError: only digits turn into numbers. ord() works
on any character, and that is the trap: "a" and "b" are neighbours in
the character table too, so "ab" would look like a valid pair.

So before comparing, ask both characters: are you a digit? Only a
pair of two digits takes part.

```
"7".isdigit()    True
"b".isdigit()    False
"x9"             one side is no digit: not a pair
```
see: character-tests

## After 9
? 9 + 1 is 10, not a digit. Is "90" a valid pair? What would a
? comparison written with % 10 say?
predict: (9 + 1) % 10 = 0
"90" is not valid, the subject says so. With % 10 the numbers wrap
around and 0 counts as the one after 9: that comparison would count
"90" as a pair. Compare the plain values and 9 has no successor among
the digits at all.

```
"567890"    56, 67, 78, 89      4 pairs, not 5
```

How you combine the walk, the digit test and the comparison into one
count is yours.

## hints
[empty string]
1: It fails on "". It has no pair in it, so the answer is 0.
2: n characters have n - 1 pairs; check code that reads text[0] first.
[default]
1: Count the pairs of the failing text by hand: one extra, or missing?
2: The ideas: neighbours only, both must be digits, and 9 then 0 is none.
