concepts: character-tests, reversing

## Which characters count?
? "No lemon, no melon" is a palindrome, yet read character by character
? it is not: the comma sits on one side only. Which characters take
? part, and is "N" the same as "n"?
predict: "7".isalpha() = False
Only letters. Spaces, punctuation and digits are dropped before
anything is compared, and case is ignored: "N" and "n" count as the
same letter.

Digits are the trap. "12 21" reads the same both ways, but it has no
letter at all, so the subject wants False for it. A test that keeps
digits, like isalnum(), gets that case wrong.

```
"a".isalpha()    True
"Q".isalpha()    True
"7".isalpha()    False
",".isalpha()    False
```
see: character-tests

## Clean first, then compare
? You could compare characters from both ends and skip every non-letter
? on the way. Or you build a string of only the letters first. Which is
? easier to get right?
predict: "drawer"[::-1] == "reward" = True
Cleaning first. Skipping on both ends at once needs two indices that
each jump past punctuation and must never cross: easy to get one step
wrong. A cleaned string of lowercase letters has nothing left to skip.

```
"Hi, Bo!"    keep the letters, lower them    "hibo"
```

What is left is one question: does the cleaned string read the same
backwards? Python can turn a string around in one expression.
see: reversing

## Nothing left
? Clean "!!!" and what is left? Is that the same read backwards?
predict: "" == ""[::-1] = True
The empty string. It reads the same both ways, so a plain comparison
says True, but the subject says False: no letter, no palindrome.

That one rule covers "", "   ", "!!!" and "12 21" at once, as long as
it looks at the cleaned string. "   " is not empty before cleaning.

A single letter is different: "a" has a letter, and reads the same
backwards, so it is True. Where the check goes, and what you compare
otherwise, is yours.

## hints
[empty string]
1: It fails on the empty string. The answer is False, not True.
2: No letter means no palindrome, though "" equals its own reverse.
[only whitespace]
1: It fails on a string of spaces. It has no letter: the answer is False.
2: Check for "no letters" after cleaning, not on the raw text.
[default]
1: Which text fails: mixed case, digits, no letter left? Try "Aa", "a1a".
2: Letters only, any case; no letter left means nothing to compare: False.
