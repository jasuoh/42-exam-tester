concepts: recursion, reversing

## What does it really ask?
? "aab" splits into "aa" and "b". How many cuts is that? And how many
? does "" need?
One cut: two pieces, one cut between them. The answer counts the
cuts, always one fewer than the pieces, except for "": no characters,
no piece, and no cut either. The subject wants 0 there, not -1.

```
"aab"      "aa" | "b"           2 pieces   1 cut
"aba"      "aba"                1 piece    0 cuts
"abc"      "a" | "b" | "c"      3 pieces   2 cuts
```

Every single character is a palindrome, so a split always exists: a
string of n characters never needs more than n - 1 cuts.

## Is a piece a palindrome?
? How do you check that a piece reads the same both ways, without a
? loop of your own?
predict: "abca"[::-1] == "abca" = False
Compare it with its reverse: "abba" reversed is "abba", "abca" is
"acba". A slice of the string gives the piece, and `[::-1]` turns it
around.
see: reversing

## Is the longest first piece the best?
? Take "aaba". Cut off the longest palindrome at the front, then do
? the same with the rest. Is that the fewest cuts?
No. The longest palindrome at the front is "aa", and the rest "ba"
needs a cut of its own: "aa" | "b" | "a", 2 cuts. A shorter first
piece does better: "a" | "aba", 1 cut.

```
"aaba"
first "aa":    "aa" | "b" | "a"     2 cuts
first "a":     "a" | "aba"          1 cut
```

A big first piece can leave a rest that splits badly. You cannot tell
from the first piece alone which choice is best.

## Try every first piece
? Once a first piece is chosen, what is left to work out about the
? rest of the string?
The same question as before, on a shorter string: the fewest cuts
for the rest. So every palindrome the string starts with is a
candidate first piece, and the best one is the one whose rest is
cheapest. A function that calls itself for the rest can find that.

For strings as short as the tests, trying every first piece is fast.
What the call returns for an empty rest, how cuts relate to pieces
along the way, and how you keep the best are yours.
see: recursion

## hints
[empty string]
1: It fails on "". No characters, no cut: the answer is 0.
2: No piece means no cut between pieces; check pieces - 1 and s[0].
[default]
1: One too many everywhere, or only on long ones? Try "aab" and "aaba".
2: Count cuts, one fewer than pieces; try every first piece, not the longest.
