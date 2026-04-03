# Vesp

Vesp Programming Language, read likes English, run as fast as C. 

This project was done by Jason Phan, Shawn Le, and Max Zhou for CSC488.

## examples

basic addition:
```
function take add(a: int, b: int) return int
    return a + b

display add(3, 4)
```

variables and operators:
```
set a to 10 + 5
set b to 20 - 3
set c to 4 * 2
set d to 9 / 3
set e to 10 % 3
```

arrays:
```
set n to 5
set arr[1..n] to new int array
set arr[1] to 10
set arr[2] to 20
set x to arr[1] + arr[2]
display x
```

conditionals:
```
if arr[2] > arr[1] then
    display arr[2]
else
    display arr[1]
```

loops and functions:
```
function isPrime take(num: int) return bool
    if num <= 1 then
        return false
    set i to 2
    while i < num do
        if num % i is 0 then
            return false
        set i to i + 1
    return true
```

comments:
```
comment: this entire line is ignored
set x to 1
set y to 2 note: inline comment here
```
