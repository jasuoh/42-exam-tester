concepts: two-pointers

## What does it really ask?
? Python already has two checks that look close: `small in big`, and
? "is every character of small somewhere in big?". Is either of them
? the answer?
predict: "ace" in "abcde" = False
Neither. `in` on two strings looks for small as one block, with
nothing in between: too strict. Asking for each character on its own
forgets the order: too loose. A subsequence sits between the two: the
characters in order, with anything allowed in the gaps.

```
"ace" in "abcde"                 False   not one block
set("aec") <= set("abcde")       True    but e comes after c in big
hidden in order?   "ace"         yes     a . c . e
                   "aec"         no      no c after the e
```

## Each character only once
? small is "oo", big is "photo". And small "ooo" in the same big? Can
? one "o" of big stand for two of small?
No. Each character of big can match at most one character of small,
and the next match has to come after it. "photo" has two o's, so "oo"
is hidden in it and "ooo" is not. A check that only asks "is there an
o somewhere?" says yes to both.

## Take the first match
? small is "to", big is "potato". There are two t's in big. Which one
? should the t of small take?
predict: "potato".find("t", 3) = 4
The first one you meet. Taking an earlier match never hurts: it
leaves more of big for the rest of small. Here the first t (index 2)
leaves "ato" to look for the o in; the later t would leave only "o".

So the search in big never goes back: each character of small is
looked for after the place where the one before it was found. find()
can start looking at a given index, and gives -1 when there is
nothing left to find.

```
small "cat", big "chart"
c   found at 0
a   found at 2
t   found at 4    every character found
```

Of the two-pointers page only this part applies: an index that only
moves forward. Nothing here is sorted.
see: two-pointers

## When one side runs out
? What if small is empty? And when big runs out while small still has
? characters left?
An empty small has nothing to find, so nothing can fail: it is hidden
in every big, even in "". A small longer than big runs out of big
before it is done, without any special case. Code that reads small[0]
or big[0] is the one that breaks.

Case counts too: "a" and "A" are two different characters. When is
the answer True, and when do you know it is False? That part is
yours.

## hints
[empty string]
1: It fails on an empty string. "" hides in any string; nothing else in "".
2: Nothing to find cannot fail; check code that reads small[0] or big[0].
[default]
1: Does your check keep the order, and use each character of big once?
2: The idea: one position in big that only moves forward, past each match.
