# Comparing tuples

Python compares two tuples item by item, from the left. The first pair
of items that differs decides the whole comparison; the items after it
are never looked at. If every item is equal, the tuples are equal.

```
(1, 99) < (2, 0)        True     1 < 2 decides
(2, 5) < (2, 7)         True     tie on 2, then 5 < 7
(2, 7) < (2, 7)         False    equal is not smaller
(2,) < (2, 0)           True     a shorter prefix comes first
("b", 1) < ("a", 9)     False    "b" > "a" decides
```

That is a list of rules in priority order: put the most important
value first, the tie-breaker second, and so on. One `<` between two
tuples then applies every rule, in order, with no if/elif chain.

Strings inside a tuple compare the same way, character by character,
by their code. Uppercase letters come before lowercase ones in ASCII,
so `"B" < "a"`. When case must not matter, the value you compare has
to be one in which case is gone.

```
"B" < "a"               True
"b" < "a"               False
```

Lists compare like tuples. Values that cannot be compared with each
other, such as a number and a string, raise TypeError, so keep the
same kind of value at the same position in every tuple.
