concepts: character-tests

## Who takes a turn?
? In "ab1cd", is "c" the third letter or the fourth character? Which of
? the two decides its case?
predict: "ab1cd".find("c") = 3
The third letter. Only letters take turns: the first is low, the
second high, and so on. Everything that is not a letter comes back
unchanged and is not counted. Counting positions instead makes the
"c" the fourth character, index 3, and gets it wrong from there on.

```
"ab1cd"     letters a b c d take turns      "aB1cD"
by index    a B 1 C d                       wrong from the c on
```

## Two kinds of non-letters
? A space and a "." are both not letters. Does the letter after each
? of them start low again, or carry on where the turns were?
predict: "\t".isspace() = True
They differ. Whitespace starts the turns over: the next letter is low
again, as at the start of the text. Space, tab and newline all do it,
and isspace() is True for each of them. Every other non-letter,
digits and punctuation, changes nothing: the turn waits across it.

```
"yes no"     "yEs nO"      the space starts over: n is low
"yes.no"     "yEs.No"      the dot does not: n carries on, high
```
see: character-tests

## Set the case, don't flip it
? "AB" must become "aB". Is swapping the case of every second letter
? enough?
predict: "Hi".swapcase() = "hI"
No. swapcase() flips whatever case a letter has, so the result
depends on the input: it turns "ab" into "aB", but a capital first
letter would stay capital. Here the case comes from the turn alone:
the first letter is low, whatever it was. lower() and upper() set a
case and do not care which one the letter had.

```
"Q".lower()        "q"
"q".lower()        "q"      already low: unchanged
"q".swapcase()     "Q"
```

## What do you carry along?
? Walking the text one character at a time, what must you know when
? the next letter comes? And what comes back for "" or "  x"?
predict: " ".join("  x".split()) = "x"
One thing: is the next letter low or high? A letter uses that answer
and turns it over, whitespace sets it back to low, anything else
leaves it alone.

Every character comes back in its place, spaces too: "" gives "", and
"  x" gives "  x". Splitting into words and joining them again loses
some of them, since split() with no argument drops the spaces at both
ends and merges runs of them.

How you keep that one answer from character to character is yours.

## hints
[empty string]
1: It fails on "". The answer is "".
2: No characters, nothing to turn; check code that reads text[0].
[leading/trailing whitespace]
1: It fails on text that starts with spaces. They come back as they were.
2: Keep every character in its place; split() drops outer and double spaces.
[default]
1: Find the first letter with the wrong case. What stands just before it?
2: Only letters take turns, low first; whitespace starts over, the rest waits.
