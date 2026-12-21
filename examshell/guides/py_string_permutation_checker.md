concepts: counting-with-dicts

## Nothing is cleaned away
? "Abc" and "abc": are they permutations of each other here? And
? "a b" and "ab"?
Neither. The check is case-sensitive: "A" and "a" are two different
characters. Spaces and punctuation count like any other character:
"a b" has three of them, "ab" two. A permutation is the same
characters, each as often, in any order, with nothing dropped first.

```
"abc" / "bca"      True     same three, another order
"Abc" / "abc"      False    "A" is not "a"
"a b" / "b a"      True     one space on each side
"!@#" / "#@!"      True
```

That is the trap if you know the anagram check: lowering both strings
there is right, here it turns "Abc" and "abc" into a match.

## Is every character in the other?
? For each character of s1 you check that s2 has it. What does that
? say for "" and "a"? For "aab" and "abb"?
predict: all(c in "abb" for c in "aab") = True
True both times, and both are wrong. An empty s1 has nothing to
check, so it passes against any s2. And "is it there?" never asks
how often: "aab" has two a's, "abb" only one. A set comparison has the same
blind spot: `set("aab") == set("abb")` is True.

Equal lengths catch the first case, not the second. The rule is the
same characters in the same amounts.

## Same characters, same amounts
? What can hold each character together with how often it occurs?
? And is there a way to keep every copy without counting at all?
predict: sorted("b!a") == ["!", "a", "b"] = True
A dict from character to count: count each side, and the amounts can
be compared. Or sort: sorting keeps every copy, puts the characters in
one fixed order, and treats a space or a "!" like any letter.

```
sorted("noon")     ['n', 'n', 'o', 'o']    all four kept
sorted("No")       ['N', 'o']              "N" sorts before "o"
```

Two empty strings are permutations of each other, the subject says,
and zero of every character on both sides agrees. Which way you
choose, and how you compare the two sides, is yours.
see: counting-with-dicts

## hints
[empty string]
1: It fails when a string is empty. "" and "" are True, "a" and "" False.
2: Each character as often on both sides: "a" once against zero times.
[default]
1: Does your check treat "A" and "a", or a space, as anything but itself?
2: Case counts, spaces count, and each character as often on both sides.
