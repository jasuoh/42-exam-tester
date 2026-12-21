concepts: counting-with-dicts, character-tests

## What may differ?
? "Dormitory" and "Dirty Room" are anagrams. They differ in case and in
? a space. What else may differ between two anagrams, and what must be
? the same?
Only the order of the letters. Case and spaces are ignored, nothing
else is: what is left must be the same letters, each one as often on
both sides.

```
"Listen" / "Silent"             True    once case is gone
"a gentleman" / "elegant man"   True    once spaces are gone
"aabb" / "ab"                   False   same letters, other amounts
```

## Every space, not only the outer ones
? strip() removes spaces. Does it remove the one in "Moon starer"?
predict: "a b c".strip() == "abc" = False
No: strip() only looks at the two ends, a space in the middle stays.
replace() changes every occurrence, wherever it is.

```
" ab ".strip()                "ab"
"Moon starer".strip()         "Moon starer"    unchanged
"a b c".replace(" ", "")      "abc"
"Moon".lower()                "moon"
```

Clean both strings the same way: the spaces out, the case the same.
see: character-tests

## Why not a set?
? set("abc") and set("abcc") are equal. Does that make "abc" and "abcc"
? anagrams?
predict: set("abc") == set("abcc") = True
No. A set keeps each letter once and forgets how often it came.
"abcc" has two c's and "abc" one, so they are not anagrams, yet their
sets are equal. The tests check exactly that. Same letters is not
enough; same letters in the same amounts is the rule.

## Keeping the amounts
? What can hold each letter together with how often it occurs? And is
? there a way to keep every copy without counting at all?
predict: sorted("cab") == ["a", "b", "c"] = True
A dict from letter to count holds exactly that: count each side, and
the amounts can be compared. Or sort: sorting keeps every copy, and
puts the letters in one fixed order, so the order they came in no
longer matters.

```
sorted("banana")     ['a', 'a', 'a', 'b', 'n', 'n']    all six kept
set("banana")        {'a', 'b', 'n'}                   three left
```

Two empty strings leave nothing on either side: zero of every letter
on both, so they are anagrams. Which way you choose, and how you
compare the two sides, is yours.
see: counting-with-dicts

## hints
[empty string]
1: It fails on two empty strings. They are anagrams: the answer is True.
2: Nothing on both sides is the same letters, zero of each.
[leading/trailing whitespace]
1: It fails on strings with a space at one end. Spaces never count.
2: Drop every space, at the ends and inside, before you compare.
[default]
1: Look at the failing pair: same letters, but one used more often?
2: The idea: case and spaces go, then every letter counts, copies too.
