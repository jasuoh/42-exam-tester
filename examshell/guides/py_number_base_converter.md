concepts: base-conversion, character-tests

## What does it really ask?
? To go from base 16 to base 2, do you have to pass through base 10
? on the way?
No. You pass through an int, and an int has no base: base 10 is only
how Python prints it. The task is two halves and a gate in front:
check the input, read the string in from_base into an int, write the
int out in to_base.

```
"1F" in base 16   ->   the int 31   ->   "11111" in base 2
```
see: base-conversion

## What is a digit worth?
? In base 8, what is "8" worth? In base 16, is "f" a digit? And "g"?
predict: "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ".find("K") = 20
A character's value is its place in the table of all 36 digits. It is
a digit of from_base only if that value is smaller than from_base: "8"
is worth 8, so base 8 has no such digit, and "G" is worth 16, too much
for base 16. Input may be lower case, the table is not: bring each
character to upper case before you look it up. A character that is
not in the table at all, like "_" or a space, finds -1.

```
base 2     "0" "1"                   "2" is not a digit
base 10    "0" ... "9"               "A" is not a digit
base 36    "0" ... "9" "A" ... "Z"   every letter is one
```

## Why not int()?
? int(text, base) reads any base from 2 to 36 already. What does it
? accept that the subject calls "ERROR"?
predict: int("1_0", 2) = 2
More than the subject allows. int() skips spaces around the number,
takes a "+" sign and "_" between digits, and in base 16 even a "0x"
in front. The subject wants "ERROR" for all of those. And where the
input is bad, int() raises ValueError instead of returning a string.

```
int(" 10")         10
int("+10")         10
int("0x1f", 16)    31
```

So either you check every character yourself before you trust int(),
or you read the digits yourself: with the table and the
multiply-and-add rule, that is only a few lines.

## Writing it out
? Dividing again and again gives the digits. In which order do they
? come out? And what happens to 0?
predict: divmod(82, 5) = (16, 2)
The last digit comes first: the remainder of the first division is
the rightmost digit, so each new digit goes in front. Use the same
table backwards: the value 20 is written "K", always in upper case.

A loop that divides while the number is above 0 never runs for 0 and
writes nothing. The answer for zero is "0", in every base.

## The sign and the errors
? "-1010" is fine. What about "-", "-0", "+10"? And which base must
? be checked: from_base, to_base, or both?
A "-" is allowed only as the very first character. What follows it
must be a non-empty number: "" and a lone "-" are both "ERROR". "+"
is never allowed. Both bases must lie in 2..36, whatever the number:
"0" is a fine digit, but base 1 still makes it "ERROR".

Zero has no sign: "-0" comes back as "0", not "-0". Work out the
value first, then decide whether the "-" goes back on.

```
"-7" in base 8 to base 2     "-111"
"-00" in base 10             "0"
"7", base 10 to base 40      "ERROR"
```

In which order you run the checks, and how the halves fit together,
is yours.

## hints
[empty string]
1: It fails on "", a number with no digits. The answer is "ERROR".
2: An empty body is invalid, and so is a lone "-" with nothing after it.
[leading/trailing whitespace]
1: It fails on a number with a space around it. The answer is "ERROR".
2: Only digits and one leading "-" are allowed; int() accepts far more.
[default]
1: "ERROR" for a good number, or a value for a bad one? Try "-0", "+1", base 37.
2: Check digits, bases yourself (int() allows "+", "_", "0x"); then 0, the sign.
