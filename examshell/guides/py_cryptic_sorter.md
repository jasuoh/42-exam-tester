concepts: tuple-comparison, stable-sort, sorting-by-hand

## What does it really ask?
? Four rules. Which one decides first, and when do the others even
? get a say?
Length decides first. Only words of the same length go on to the
second rule. Only words still tied after that reach the third, and
only words tied on everything fall back to rule 4: they stay in input
order.

```
"fig" vs "melon"     length decides
"fig" vs "Ant"       same length, the word decides
"kiwi" vs "KIWI"     tied on every rule: input order decides
```

## One comparison instead of three
? You could write an if/elif chain: length, then the word, then the
? vowels. Is there a way to compare two words with a single `<`?
predict: (3, "b") < (3, "a") = False
Python compares tuples item by item, from the left. The first pair
that differs decides; later items only count on a tie.

```
(2, 9) < (3, 0)        True    2 < 3 decides, 9 is never looked at
(3, "b") < (3, "a")    False   tie on 3, then "b" > "a"
(3, "a") < (3, "a")    False   equal is not smaller
```

One tuple per word, the rules in order, and a single `<` applies them
all. Which values go into it, and how do you get each one from a word?
see: tuple-comparison

## Is the third key needed?
? Two words are equal once case is ignored. Can they have a different
? number of vowels?
predict: "Kiwi".lower() == "kIWI".lower() = True
No. Equal ignoring case means the same letters in the same places, so
the same vowels too. Whenever the second rule ties, the vowel count
ties as well: it can never decide anything. Counting vowels does no
harm, but it changes no result.

So words that tie on the first two rules are the same word up to
case, like "kiwi" and "KIWI": exactly the ones rule 4 is about.

## Sorting without sorted()
? sorted() and .sort() are forbidden. Which sort can you write from
? memory, and does it keep tied words in their input order?
Bubble sort and insertion sort are short, and both are stable if they
move a word only past a neighbour that is strictly greater. Move it
past an equal one too and tied words swap places: rule 4 breaks.
Selection sort, as usually written, is not stable.

Name your own helper anything but sort: the forbidden-call check
rejects every call named sort, yours included.
see: sorting-by-hand
see: stable-sort

## hints
[empty list]
1: It fails on an empty list. The answer is an empty list, not an error.
2: A loop over no words never runs; check code that reads the first word.
[single element]
1: It fails on a list with one word in it, maybe the empty string.
2: One word is sorted already; an empty word has no first letter to read.
[default]
1: Find the first two words out of order. Which rule should decide them?
2: The ideas here: comparing tuples, and a sort that never swaps equals.
