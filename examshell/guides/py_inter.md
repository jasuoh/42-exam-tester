concepts: keep-first-seen

## What does it really ask?
? Three rules hide in one sentence. Which string decides the order of
? the result, and which one only ever answers yes or no?
The first string decides the order: you read it from left to right.
The second string is only asked "do you contain this character?". Its
own order, and how often a character occurs in it, change nothing.

```
s1 = "stone", s2 = "notes"    result in the order s, t, o, n, e
s1 = "notes", s2 = "stone"    result in the order n, o, t, e, s
```

Same letters both times, a different answer: swapping the two strings
is not harmless.

## Why not a set?
? set(s1) & set(s2) is exactly the characters the two strings share.
? What does a set forget?
predict: set("aab") == set("ba") = True
A set forgets how often a value came, which you want here, but also
in which order it came, which you need. It can show its characters in
any order, and for strings that order can even change from one run of
Python to the next. Sorting it gives alphabetical order, and "cab"
does not want its letters as "abc".

A set can still answer "is it in there?". The order has to come from
walking s1.
see: keep-first-seen

## Only the first time
? Walking "mississippi" you meet "s" four times. At the second one, how
? do you know you already have it?
predict: "s" in "mis" = True
The result you are building remembers it: a character is in there
exactly when you kept it before. `in` works on strings, and a single
character is in a string when it occurs anywhere in it.

```
walk "letter", keep each letter once:
l  new        "l"
e  new        "le"
t  new        "let"
t  in "let"   "let"
e  in "let"   "let"
r  new        "letr"
```

In this exercise a character needs two answers before you keep it.
Which two? Their order does not matter: both are plain yes-or-no
questions, and neither changes anything.

## Empty strings and odd characters
? What if s1 is empty? What if s2 is empty? Does either need its own
? if?
predict: "a" in "" = False
An empty s1 means a walk with no steps: nothing is kept. An empty s2
contains no character, so it answers no to everything: nothing is
kept either. Both give "" without a special case. Code that reads
s1[0] or s2[0] is the one that breaks.

Spaces and digits are characters like any other, and case counts:
"A" and "a" are two different characters.

## hints
[empty string]
1: It fails when one of the strings is empty. The answer is "".
2: Walking s1 and asking s2 needs no special case; check code that indexes.
[default]
1: Compare with the expected result: a character missing, doubled or late?
2: The ideas: walk s1 for the order, ask s2 with in, keep only first ones.
