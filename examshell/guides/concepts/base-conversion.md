# Number bases

A number has no base; only its written form has one. 82, 0b1010010
and "312" in base 5 are the same int in Python. Converting between
bases is reading a string into an int, then writing the int out again.

In base b every digit is worth b times the digit on its right. Digits
go from 0 to b - 1; above base 10 letters follow the digits, so in
base 16 "A" is 10 and "F" is 15, and in base 36 "Z" is 35. The
position of a character in one string of all digits is its value:

```
digits = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
digits.find("7")     7
digits.find("K")     20
digits.find("k")     -1      the table is upper-case only
digits[20]           "K"
```

Reading goes from the left: multiply what you have by the base, add
the next digit. No powers needed.

```
"312" in base 5
start             0
3:  0 * 5 + 3     3
1:  3 * 5 + 1     16
2:  16 * 5 + 2    82
```

Writing goes the other way: divide by the base again and again. Each
remainder is a digit, the last digit first, so each new one goes in
front.

```
82 in base 5
divmod(82, 5)     (16, 2)     last digit 2
divmod(16, 5)     (3, 1)      then 1
divmod(3, 5)      (0, 3)      then 3, and nothing is left: "312"
```

The same in base 2:

```python
n = 13
bits = ""
while n > 0:
    n, r = divmod(n, 2)
    bits = str(r) + bits
# bits == "1101"
```

A loop like this never runs for 0, and writes nothing: zero needs to
be thought about on its own.
