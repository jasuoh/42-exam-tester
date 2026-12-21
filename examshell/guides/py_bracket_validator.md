concepts: stack

## Is counting enough?
? "([)]" has one "(" and one ")", one "[" and one "]". Is it valid?
predict: "([)]".count("(") == "([)]".count(")") = True
No. The counts match, yet the subject says False: the ")" closes
while the "[" opened inside it is still open. ")(" has matching counts
too, and closes before anything is open. Equal amounts are needed but
not enough: the order decides.

```
"([)]"    one of each        False    crossed
")("      one of each        False    closed before opened
"(())"    two of each        True
```

## Which closer may come next?
? After "{[(", only one closing bracket is allowed next. Which one, and
? which after that?
")", the closer of the bracket opened last. Then "]", then "}". The
bracket opened last is always the first to be closed: last in, first
out. That is the shape of a stack.

```
"a{(b)}c["
a    ignored               open: nothing
{    opens                 open: {
(    opens                 open: { (
b    ignored               open: { (
)    closes the (          open: {
}    closes the {          open: nothing
c    ignored               open: nothing
[    opens                 open: [
end                        still open: [
```
see: stack

## Two ways to go wrong
? A closer arrives that does not belong to the last bracket opened, or
? arrives when nothing is open. And if the walk ends with no such
? problem, is that enough?
predict: bool([]) = False
A wrong closer, or a closer with nothing open, makes the string
invalid at once. Mind the empty stack there: pop() on an empty list
raises IndexError, so ask whether anything is open first.

Reaching the end is not enough: "((" never closes a bracket wrongly,
and never closes one at all. Only when nothing is left open at the end
is the string valid. The trace above ends with "[" open: False.

## Everything else
? What about letters? And "" or "abc", with no bracket at all?
Letters and every other character are ignored. A string without a
bracket opens nothing and leaves nothing open: "" and "abc" are True.

How you tell which closer belongs to which opener, a dict or two
strings in the same order, and how the checks fit together, is yours.

## hints
[empty string]
1: It fails on "". No bracket at all is valid: the answer is True.
2: Nothing opened, nothing left open; check code that reads s[0].
[default]
1: Crossed pairs, a closer first, one left open? Try "(]", ")(" and "((".
2: The last bracket opened must close first; at the end none may be open.
