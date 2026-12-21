# Testing and changing characters

A string's methods answer questions about its characters. On a string
of one character they describe that character; on a longer string
they are True only if every character passes, and an empty string
passes none of them.

```
"q".isalpha()      True      a letter
"Q".isalpha()      True      either case
"7".isalpha()      False     digits are not letters
"7".isdigit()      True
" ".isspace()      True      so are "\t" and "\n"
"A b".isalpha()    False     the space fails
"".isalpha()       False     nothing to test
```

Letters include more than a to z: "é".isalpha() is True as well.

Case is changed, not tested, by lower() and upper(). They return a
new string; characters without case, like digits and punctuation,
come back unchanged.

```
"Hi, Bo!".lower()    "hi, bo!"
"x7".upper()         "X7"
```

To compare letters without caring about case, bring both sides to the
same case first: "N" == "n" is False, but "N".lower() == "n" is True.

Picking characters out of a string is a walk with a test. Here only
the digits of a date are kept:

```python
date = "2026-12-21"
digits = ""
for ch in date:
    if ch.isdigit():
        digits += ch
# digits == "20261221"
```
