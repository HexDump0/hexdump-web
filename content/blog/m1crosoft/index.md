+++
title = "Reversing M1cro$oft"
date = 2026-12-29
description = "Why an Excel sheet acknowledges 64 packets and still refuses to print a single byte. A writeup for idktheCTF 2026."

[taxonomies]
tags = ["ctf", "reversing"]
+++

> CTF text: The hardware simulator license has expired, but the spreadsheet still holds a trace of the transmission. Recover it.

I finally decided to do another CTF this year (welp idk somehow the year is already almost over). Anyway, here's a writeup for a pretty cool chall I solved

[`M1cro$oft`](https://ctf.idktheflag.sh/challenges#M1cro$oft-53) was a challenge by Multiflora_Rose at idktheCTF 2026. All we got was a single `.xlsx` file and, ofc, the description above.

Opening it up in Excel (LibreOffice to be exact) we get this
{% set excel_image = resize_image(path="content/blog/m1crosoft/images/excel.png", width=700, height=500, op="fit") %}
<img src="{{ excel_image.url }}" alt="excel">

Doesn't particularly look like your average spreadsheet, and that's because it's an entire digital circuit for a signal receiver built out of Excel formulas... yeah

The spreadsheet contains 64 frames (chunks of data) that the receiver reads and does its circuit stuff with. Each frame contains two signals, A and B. The `ROUTE` cell holds a 64-character string of As and Bs, where each character determines which signal to read from the corresponding frame.

<div class="inline-svg">{{ load_data(path="content/blog/m1crosoft/images/route.svg") | safe }}</div>

Our job is to figure out the right string of A's and B's that will get the receiver to print 64 hex digits under SESSION

Interestingly if we just gave all A's, B's or just a random route, we get nothing in the session cell

<img src="images/results.svg" width="696" style="width:100%;max-width:696px;height:auto;margin-inline:auto" alt="All A, all B and a random route starting ABBBAA each yielded 64 frame acknowledgements and zero SESSION bytes.">

## What's Excel running?

There's one sheet called Terminal. Clicking on the `CLOCK` cell gives us `=B19`, which is one of the 15,660 hidden rows in this spreadsheet

An XLSX is just a ZIP file, so we can skip the unhiding part and mess around with it in code. The two files we care about are `xl/workbook.xml` for the calculation settings and `xl/worksheets/sheet1.xml` for the actual cells. (`<f>` tags contain formulas and `<v>` contain the value at reset)

B19 gets its value from B18, B18 gets its value from... B18.

Here's the relevant bit of the formula, with the stopping point shortened to `limit`.

```vb
=IF(B5=1, 0, IF(B18<limit, B18+1, B18))
```

This works because iterative calculation (`iterate="1"` in workbook.xml) is enabled. Excel can evaluate a circular reference repeatedly using the previous result on the next pass.

B18 is the clock for this circuit. B20 uses it to read the signals.

```vb
=IF(AND(B18>=162,B18<596646),INDEX(J22:J3703,INT(B18/162)),0)
```

For ticks 162-323 we get J22. At tick 324 we get J23, etc. Each number in J is a **symbol**. The 162 ticks we spend on it are a **block**.

## Two signals in one column

Here's the start of J.

```text
0 7 4 4 7 4 7 7 4 ... 0 7 4 4 4 ...
```

The only values in the entire column are 0, 4, 5, 6 and 7. A couple of rows below B20 we find out why.

```vb
B25 = MOD(INT(B20/4),2)
B26 = MOD(INT(B20/2),2)
B27 = MOD(INT(B20/1),2)
```

Take J57, which contains a 5. In binary that's `101`. B25 gets the first bit indicating there is data to be read. B26 gets the middle bit, 0 for A. B27 gets the last bit, 1 for B.

Each frame consists for 56 such symbols (J values) and a zero. Once the receiver starts reading a frame you cant change the lane (a or b) mid way.

<img src="images/frame.svg" width="600" style="width:100%;max-width:600px;height:auto;margin-inline:auto" alt="A zero separator followed by 56 symbols. Each symbol contains a data flag and one bit for each lane, giving seven bytes per lane.">

Here is what the bytes in the frames mean
| Byte | What it contains |
|---|---|
| 1 and 2 | Two memory addresses where the operations will be performed|
| 3 | A check on the values already stored at those addresses in the secondary array. |
| 4 and 5 | Data the receiver uses to update memory |
| 6 | The frame number, starting at `00`. |
| 7 | A CRC-8 checksum of the first six bytes. |

In frames 49 to 52, bytes 3 and 4 hold a saved checkpoint to compare against. In frames 53 to 64, bytes 3 to 5 tell the receiver what it should find when it checks the given two memory locations.

## What did we just send?

The first 48 packets update two 32-byte arrays. I'll call them S and T. S eventually gets printed as SESSION

<img src="images/memory.svg" width="552" style="width:100%;max-width:552px;height:auto;margin-inline:auto" alt="Frame 1 on lane A. Bytes 96 and 42 select addresses 22 and 2. Byte be updates T to be and b3 at those addresses. With offset zero, the new T values and byte 8a give 48 and 39 in S.">

Lets take the first packet on lane A and walkthrough on what it does, `96 42 00 be 8a 00 7a`. The low five bits of `96` and `42` give us addresses 22 and 2. Both addresses are used in both arrays(S and T). S adds a five-bit offset to each address which is initially zero.

Bytes four and five supply the data. Here is what the first frame does (results are in hex)
```text
T[22] = be
T[2]  = rol8(be, 3) + be = f5 + be = b3
S[22] = be + 8a                      = 48
S[2]  = b3 XOR 8a                    = 39
```

The inputs to T are the same on both lanes for all 48 updates.

That's unfortunate because byte three checks the **old** contents of T.

```text
check = ((T[a] + T[b]) & 0xff) XOR rol8(T[b], 3)
```

If you dump the packets you'll see sixteen consecutive `00`s in that column. The first sixteen frames visit every address exactly once, so they're always checking two untouched bytes. Frame 17 finally reads back `ca` and `cc` from positions 13 and 11. Their sum wraps to `96`, rotating `cc` left three bits gives `66`, and `96 XOR 66 = f0`, So sure enough both packets have `f0`.

When does the choice actually matter?

Every 12 updates the receiver saves a 16-bit checkpoint. Frames 49–52 compare those four words against bytes three and four of the incoming packets. Frames 53–64 check pairs of bytes in the final arrays. A mismatch trips B1411.

```text
next B1411 = NOT B24 AND (B1411 OR B14370)
```

B24 is only high during initialization. Once B14370 signals a failure, B1411 keeps itself set until reset which disables output. The all-A route trips it at frame 50. All B trips it at 49. Thus both can keep acknowledging frames with no output.

## SAT Solvers are really cool

It would very nice to convert the circuit into a SAT expression and plop into a SAT solver the get the right session, so thats what we are going to do. Lets start at B10, the empty SESSION cell.

```vb
B10 = IF(COUNTIF(L22:L55,1)=32,TEXTJOIN("",TRUE,K22:K55),"")
```

For SESSION to show up, exactly 32 of the 34 cells in L22:L55 need to be 1

So what makes a byte valid? Here's the check in `L22`.

```vb
AND(D20=1, D19=167)
```

Where did 167 and 1 come from? If we look at the formulas for those two cells and drop the terms that multiply by zero we get

```vb
D20 = B724
D19 = (1 + 2 + 4 + 32 + 128) * B724
    = 167 * B724
```

Both checks just ask whether `B724` is 1. That means we can solve for the route without knowing what any of the bytes should be.

We give each of the 64 route letters its own Boolean variable. A is 0 and B is 1.

```python
route = list(range(2, 66)) 
x_id = route[0]
```

Let's call the first frame's lane choice `x`. We still don't know its value, but we can work out what bit we would read in both lanes

| Symbol | Binary | A (x = 0) | B (x = 1) | Bit we read |
|---|---|---|---|---|
| 4 | `100` | 0 | 0 | `0` |
| 5 | `101` | 0 | 1 | `x` |
| 6 | `110` | 1 | 0 | `NOT x` |
| 7 | `111` | 1 | 1 | `1` |

Here's how we pick the variable for the current frame. `n` is the block number and `v[28]` represents cell B28(the lane selector.)

```python
v[28] = 2 + max(0, min(63, (n-1)//57))
```

Each frame takes 57 blocks, so blocks 1 to 57 use variable 2, blocks 58 to 114 use variable 3, and so on. (fyi we start at 2 because the solver uses `1` for true and `-1` for false)

As we run the circuit, each cell holds a reference to an expression. Starting at block 3650, we save the expression for B724 once per block, one for each row in `L22:L55`.

```python
if n >= 3650:
    valid.append(v[724])
```

Now compare all 34 entries with the first one.

```python
root = valid[0]
assert valid == [root] * 32 + [-1, -1]
```

That assertion passes. The first 32 rows all use the same expression, and the last two are always false. So if the first byte is valid, we get all 32 (thankfully it just simple as that)

That leaves us with one question for the solver, **Which route makes `B724` equal 1 at block 3650 when L22 checks it?**

We turn the expression into the cnf format for z3 and yea thats pretty much it (the final cnf has ~400k rules)

## We got the flag!

Running z3 on it we get this route

```text
AAAAAAABABAAAAABBBABAABBBBBBBBBBABBABABBBBABBAABAAABBAABBBABABBB
```
We can check if this is the only route by adding another clause that needs a different flag than the above and sure enough it returns `UNSAT`

Finally all that needs to be done is to enter the route into the sheet and get the flag

```text
idk{791e4da650212d4b62bcf3e3775643945cfafb0338933f8edae8ba9e83c0034f}
```