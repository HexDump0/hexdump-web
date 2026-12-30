+++
title = "Entropy"
date = 2026-12-29
draft = false
description = "Rebuilding a dataset from a packet capture for idktheCTF 2026, and how we managed to lose five bytes after recovering 768 MiB."
[taxonomies]
tags = ["ctf", "forensics"]
+++

> Information cannot be destroyed.
>
> The original dataset is gone. The compression dictionary is gone. The storage nodes are no longer operational. All that remains is an incomplete network capture.

Entropy is another chall from idktheCTF by Zemi. Again all we got was `entropy.pcapng` and the description.

## Where do we even start?

Opening it up in Wireshark we get 370,067 packets, thats quite alot of packets so ofc lets try figuring out the ones that actually matter. Sorting them by bytes shows us these 4 interesting connections
{% set streams_image = resize_image(path="content/blog/entropy/images/streams.png", width=900, height=500, op="fit") %}
<div style="position:relative;max-width:480px;margin-inline:auto">
<img style="display:block;width:100%;height:auto;margin:0" src="{{ streams_image.url }}" alt="Wireshark TCP conversations sorted by size. Streams 11 to 14 each carry about 75 MB on port 4600.">
<svg aria-hidden="true" viewBox="0 0 480 163" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
<rect x="289" y="58" width="39" height="73" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="418" y="58" width="56" height="73" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
</svg>
</div>

Each roughly 75 MB and on port `4600`. Lets pick stream 11 and see whats in it.

Applying the display filter `tcp.stream == 11 && tcp.len > 0`, the first packet we get is frame 602

{% set header_image = resize_image(path="content/blog/entropy/images/header.png", width=900, height=500, op="fit") %}
<div style="position:relative;max-width:773px;margin-inline:auto">
<img style="display:block;width:100%;height:auto;margin:0" src="{{ header_image.url }}" alt="Frame 602 in Show Packet Bytes with the 14-byte EA header selected, ending in 04 93.">
<svg aria-hidden="true" viewBox="0 0 773 287" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
<rect x="396" y="16" width="44" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="127" y="165" width="30" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
</svg>
</div>

And yep, it looks like JSON data sent as just plaintext(`{"block_size":8192,"canonical":...`)

So whats the stuff before the JSON?

<img src="images/ea-header.svg" width="890" style="width:100%;max-width:890px;height:auto;margin-inline:auto" alt="The 14-byte header of frame 602. Magic 45 41 (EA), version 01, type 21, identifier 00 00 10 00, index 00 00 00 00 and payload length 04 93.">

The last four bytes are `1e 29 72 68`. We can check if that's a CRC32 by taking the entire TCP payload (`data`) minus those four bytes.

```python
>>> import zlib
>>> hex(zlib.crc32(data[:-4]))
'0x1e297268'
```

So far so good. Let's try the same thing on frame 616.

{% set manifest_image = resize_image(path="content/blog/entropy/images/manifest.png", width=900, height=500, op="fit") %}
<div style="position:relative;max-width:773px;margin-inline:auto">
<img style="display:block;width:100%;height:auto;margin:0" src="{{ manifest_image.url }}" alt="Frame 616 has a 7,240-byte TCP payload. The EA header declares 60,008 bytes and the highlighted fragment count is 00 42.">
<svg aria-hidden="true" viewBox="0 0 773 287" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
<rect x="348" y="12" width="44" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="127" y="165" width="30" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
</svg>
</div>

The length is `ea 68`, or 60,008 bytes. Wireshark says the entire TCP payload is 7,240 bytes.

Welp, where the rest of the data?

Remember TCP can just split up data into multiple packets (hope you already know what TCP is). Frame 602 just happened to have one complete record in it.

For each of the four connections we sort the data going **to** port 4600 by TCP sequence number, skip any bytes we've already seen and append the rest to get the full records

```python
i = 0
while i < len(buf):
    assert buf[i:i+3] == b"EA\x01"
    size = int.from_bytes(buf[i+12:i+14], "big")
    end = i + 14 + size
    crc = int.from_bytes(buf[end:end+4], "big")
    assert zlib.crc32(buf[i:end]) == crc
    kind, payload = buf[i+3], buf[i+14:end]
    i = end + 4
```


The fourth byte tells us what kind of record it is. Here are the ones we care about

| Kind | Whats inside |
|---|---|
| `0x20` | Transaction log |
| `0x21` | Archive settings, including how the data was encoded |
| `0x31` | Part of a JSON file listing where each object goes |
| `0x40` | A piece of an object, called a shard |

## Which snapshot do we want?

Lets view the TCP stream of frame 602 and see what it has to offer 

{% set transactions_image = resize_image(path="content/blog/entropy/images/transactions.png", width=900, height=500, op="fit") %}
<div style="position:relative;max-width:821px;margin-inline:auto">
<img style="display:block;width:100%;height:auto;margin:0" src="{{ transactions_image.url }}" alt="Follow TCP Stream for stream 11 showing the commit, attempted deletion, abort and replica acknowledgement.">
<svg aria-hidden="true" viewBox="0 0 821 321" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
<rect x="370" y="66" width="50" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="370" y="130" width="113" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="370" y="194" width="42" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="386" y="258" width="72" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
</svg>
</div>

Theres a `snap-17` and a `snap-18`. You would think we want the latest one, but look at transactions 102 and 103.

102 starts a deletion. The very next transaction aborts it because there wasnt enough replicas available. So the last snapshot that actually got committed was `snap-17`

There are two things worth saving here. The `root` in transaction 101, its a SHA-256 hash we can compare our file against later. The other is that slightly seemingly random list of nodes(?) in transaction 104

```text
[0, 1, 4, 5]
```

## Where did shards 2 and 3 go?

Lets go back to that JSON in frame 602. Here is the the relevant bit.

```json
{
  "block_size": 8192,
  "k": 4,
  "n": 6,
  "sent_shards": [0, 1, 4, 5],
  "parity_rows": [[1, 1, 1, 1], [1, 2, 3, 4]],
  "polynomial": "0x11d"
}
```

The file is split into 8,192 byte blocks. Each full block is split again into four equal pieces of 2,048 bytes each. We'll call those A, B, C and D. The storage system also calculates two extra pieces, P and Q using the four original ones. These are called parity shards.

Now look at frame 829. The first four bytes are `45 41 01 40`. The fourth byte is `40` which means this record carries a shard.

{% set shard_image = resize_image(path="content/blog/entropy/images/shard.png", width=900, height=500, op="fit") %}
<div style="position:relative;max-width:773px;margin-inline:auto">
<img style="display:block;width:100%;height:auto;margin:0" src="{{ shard_image.url }}" alt="Frame 829. Record type 40 is highlighted at offset 3. Wireshark shows EFC1 selected at offset 28.">
<svg aria-hidden="true" viewBox="0 0 773 287" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
<rect x="130" y="12" width="22" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
</svg>
</div>

There are two headers here. Skip the 14 byte EA header and we get another 14 bytes header for the shard. That puts us at offset 28, those four bytes are `45 46 43 31`, or `EFC1`

Counting from zero inside the EA payload, bytes 1 and 2 give us the object ID, byte 3 gives us the shard number and the actual data starts at byte 14.

```python
oid = int.from_bytes(payload[1:3], "big")
shards[oid][payload[3]] = payload[14:]
```

Group them by object ID and all 30,702 objects have the exact same four shards. Thats why the list in transaction 104 looked familiar

<img src="images/shards.svg" width="640" style="width:100%;max-width:640px;height:auto;margin-inline:auto" alt="Object zero has data shards A and B and parity shards P and Q. The first bytes of missing shards C and D are recovered as 7d and 12.">

We have A, B, P and Q. To recover C and D, we get two equations from `parity_rows` for each byte position.

```text
P = A +  B +  C +  D
Q = A + 2B + 3C + 4D
```

We're working in `GF(2^8)` so both addition and subtraction are XOR. That means we can cancel A and B out of P, then substitute `D = V + C` into Q.

```text
V  = P + A + B = C + D
Q  = A + 2B + 3C + 4(V + C)
7C = Q + A + 2B + 4V
```

The 7 comes from `3 XOR 4`. Since C is just one byte we can precompute all 256 possible values of 7C and use each one as a key to look up C.

```python
def twice(x):
    return (x << 1) ^ (0x11d if x & 0x80 else 0)

div7 = {}
for x in range(256):
    div7[x ^ twice(x) ^ twice(twice(x))] = x

def recover(a, b, p, q):
    v = p ^ a ^ b
    c = div7[q ^ a ^ twice(b) ^ twice(twice(v))]
    return c, v ^ c
```

For object 0, the first bytes of A, B, P and Q are `45 51 7b 28` in hex. Plug those into `recover()` and we get `7d` for C and `12` for D.

Just repeat that for all 2,048 byte positions using NumPy then concatenate A, B, C and D in order

## Putting the file back together

So we've got 30702 objects and no idea what order to put them in. This is where frame 616 comes in handy again.

Right after the EA header we saw these eight bytes

```text
00 3b 97 6f    total length of the manifest
00 00          index of this fragment
00 42          number of fragments (66)
```

Join the data after these eight bytes from all 66 fragments in index order and we get one big JSON file. Its basically a list of instructions for putting `series.bin` back together.

Each entry in `extents` gives us an object ID, a file offset and a length. Write the objects in offset order and trim each one to that length. The last block only contributes 7,728 bytes.

That accounts for 30,701 objects. We have one left over.

Remember the missing dictionary? The archive settings literally have a field called `dictionary_object_id`. Its 65535 and its first two bytes are `00 40` followed by 64 pairs of bytes

<img src="images/manifest-map.svg" width="888" style="width:100%;max-width:888px;height:auto;margin-inline:auto" alt="Joining 66 fragments gives the manifest. Its extents place 30,701 objects in series.bin, with 7,728 bytes from the last object. The archive settings point separately to object 65535 for the 64 dictionary pairs.">

At this point `series.bin` is 251,502,128 bytes long. Its SHA-256 matches both hashes in the manifest and the commit from transaction 101.

```text
d2c1f3edee8ab6a6dc2bf483b31a3f3779966604cbc2032cd2ef6ab6c590085f
```

## Getting the first byte out of rANS

Remember the `EFC1` we saw in frame 829? Here it is again, right at the start of `series.bin`.

```python
>>> import struct
>>> f = open("series.bin", "rb")
>>> struct.unpack(">4sIII", f.read(16))
(b'EFC1', 805306373, 813431010, 251501600)
```

Reading those lengths from right to left, we have 251,501,600 bytes of compressed data. The rANS decoder expands that into 813,431,010 bytes of tokens which on expanding gives us 805,306,373 bytes

Yes, the second step actually makes the file smaller. Each token takes two bytes and can represent either one or two bytes.

So what even is rANS?

rANS (range Asymmetric Numeral Systems) packs a sequence of bytes into a number called the *state* and a stream of extra bytes. Each time we decode a byte we change the state. When it gets too small we read more bytes from the stream.

Lets say we only had two possible bytes, A and B and A shows up three times as often as B. We could give them four numbered slots like this.

```text
Slot    0   1   2   3
Byte    A   A   A   B
```

If the decoder lands on slot 2, we know the byte is A. We also know which of the three A slots we landed on. The decoder then uses that position to work out where to land next.

Now in the actual file we are working in

After the lengths we get 256 big endian 16-bit counts, one for each possible byte value. They add up to 4,096

```python
freq = struct.unpack(">256H", f.read(512))
slots = []
start = []
for byte, count in enumerate(freq):
    start.append(len(slots))
    slots.extend([byte] * count)
assert len(slots) == 4096
```

The next four bytes give us the initial state, `466829079`. The low 12 bits tell us which slot to read. That's `466829079 & 4095 = 3863`.

Byte 24 owns slots 3862 through 3871. We landed in its second slot so our first decoded byte is 24, or `0x18`.

To get the next one keep the upper bits of the state, multiply by the number of slots our byte owns and add our position within that range

```python
x = int.from_bytes(f.read(4), "big")
packed = iter(f.read())

# Repeat from here for each output byte
slot = x & 4095
byte = slots[slot]
x = freq[byte] * (x >> 12) + slot - start[byte]

while x < (1 << 23):
    x = (x << 8) | next(packed)
```

Our new state is `10 * 113971 + 1 = 1139711`. Thats below the lower bound so we pull in the next byte, `0x69` giving us `291766121`. Now we can look up another slot.


Ofc since we have to do this around 800 million times, lets move everything over to C, here is the final output of the decoder

```text
state 8388608 bytes 251502128 output 805306373
```

## What do we do with the dictionary?

Heres the start of the decoded stream

```text
18 3d fc 6f    0113  0100  0112  0100  0106  0101 ...
```

We see `18` again. The first four bytes give us the number of tokens

```text
0x183dfc6f = 406715503
4 + 2 * 406715503 = 813431010
```

Read each token as a big endian 16-bit integer. If its below 256, write that byte directly. If not subtract 256 and look up the corresponding pair.

| Token | Dictionary index | Bytes written |
|---|---:|---|
| `0113` | 19 | `04 00` |
| `0100` | 0 | `00 00` |
| `0112` | 18 | `03 00` |
| `0100` | 0 | `00 00` |
| `0106` | 6 | `02 ff` |
| `0101` | 1 | `ff ff` |

Now look at the first five bytes we just wrote.

```text
04 00 00 00  03
```

The first four bytes as big endian gives us 67,108,864. The next byte is 3. Both match the sample count and channel count in the archive settings.

```text
5 + 67108864 * 3 * 4 = 805306373 bytes
```

## Getting the samples back

After the header we have three channels stored one after another. Each entry is a signed 32 bit big endian integer. The first two are `00 00 00 02` and `ff ff ff fd` (2 and -3)

Why would anyone store 2 and -3 if the first two values were actually 2 and 1?

They are actually just storing prediction errors.

```python
actual = 2 * previous - previous_previous + error
```

Both previous values start at 0, so the first coefficient is 2. We predict 4 for the next one add the error of -3 and get 1.

Each error tells us how much the slope changed. So we can just run `cumsum` twice to recover the slope and again to recover the coefficients.

```python
data = np.memmap("transform.bin", dtype=">i4", mode="r", offset=5)
errors = data.reshape(3, -1)[:, :256]
slope = np.cumsum(errors, axis=1, dtype=np.int64)
coeffs = np.cumsum(slope, axis=1, dtype=np.int64)
```

### Why does the first sample come out to 42?

We've recovered the coefficients of a Walsh-Hadamard transform. The archive settings say the chunk size is 256. For each chunk we repeatedly take pairs of values and replace them with their sum and difference.

Heres what it would look like for just four values, using the first four coefficients above

```text
Start                 2    1    0   43
Pair neighbours       3    1   43  -43
Pair two apart       46  -42  -40   44
```

For the first pass we pair 2 with 1, and 0 with 43. For the second pass we pair 3 with 43, and 1 with -43. And we would get the 44 we saw (`1 - (-43)`)

Notice how the first result is the sum of all four inputs. The same thing happens with 256 values. So before implementing the whole transform we can already calculate the first sample of each channel.

```python
>>> coeffs[:, :256].sum(axis=1)
array([42, 22,  9])
```

For the full chunk, the distance between paired values doubles on each pass from 1 to 128.

```python
def hadamard(block):
    a = np.array(block, dtype=np.int64, copy=True)
    for step in (1, 2, 4, 8, 16, 32, 64, 128):
        pairs = a.reshape(-1, 2, step)
        left = pairs[:, 0].copy()
        pairs[:, 0] += pairs[:, 1]
        pairs[:, 1] = left - pairs[:, 1]
    return a

samples = hadamard(coeffs)
assert np.array_equal(hadamard(samples), 256 * coeffs)
```

## Which clock are we using?

We have the samples. To hash them we need to know what order to write them in. The archive settings give us two options

| Profile | Header | Sample format |
|---|---|---|
| cobalt | `ENTROPY1` | Little-endian, channels interleaved |
| amber | `ENTROPY2` | Big-endian, one channel at a time |

The rule in frame 602 is pretty straightforward.

> latest schema activation before snapshot seal

Lets filter for `tcp.dstport == 4601 && tcp.len > 0` and we get exactly three packets.

{% set seal_image = resize_image(path="content/blog/entropy/images/seal.png", width=900, height=500, op="fit") %}
<div style="position:relative;max-width:900px;margin-inline:auto">
<img style="display:block;width:100%;height:auto;margin:0" src="{{ seal_image.url }}" alt="Frames 55, 323 and 446 in Wireshark. Frame 446 contains the seal for snap-17 and shows interface 3.">
<svg aria-hidden="true" viewBox="0 0 1160 253" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
<rect x="39" y="53" width="38" height="48" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="41" y="158" width="123" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="1045" y="202" width="36" height="16" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
</svg>
</div>

| Frame | Interface | What happened |
|---|---|---|
| 55 | 1 | Activate cobalt |
| 323 | 0 | Activate amber |
| 446 | 3 | Seal snap-17 |

So amber, right?

But all three packets came from different interfaces with their own clocks. We just compared timestamps from three different clocks and assumed they agreed.

Luckily theres also a bunch of UDP packets on port 4461 starting with `E-SYNC-v1`. They carry a reference timestamp in nanoseconds. We can use it to work out how far off each clock is. The offset actually jumps by about 1.75 seconds during the capture, so using one correction per interface wont work either.

For each event find the closest sync packet on **the same interface**. Work out how far apart they were on that clock then add that difference to the reference time inside the sync packet.

```python
cap, stamp = min(sync[interface], key=lambda p: abs(p[0] - t))
event_time = stamp + (t - cap)
```

Lets do it for the seal, filter for `frame.number in {441, 446, 453}`. Frame 446 is the seal. Frames 441 and 453 are the sync packets immediately before and after it on interface 3.

{% set sync_image = resize_image(path="content/blog/entropy/images/sync.png", width=900, height=500, op="fit") %}
<div style="position:relative;max-width:900px;margin-inline:auto">
<img style="display:block;width:100%;height:auto;margin:0" src="{{ sync_image.url }}" alt="Frame 453 on interface 3 shows E-SYNC-v1 and a displayed time difference of 0.000941568 seconds since frame 446.">
<svg aria-hidden="true" viewBox="0 0 1160 299" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none">
<rect x="1040" y="169" width="49" height="15" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="953" y="184" width="135" height="14" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
<rect x="953" y="199" width="66" height="14" fill="#ffe139" fill-opacity=".58" style="mix-blend-mode:multiply"/>
</svg>
</div>

Frame 441 is about a tenth of a second away. Frame 453 is much closer. Looking at the Delta column (or subtract the two values in the Time column). The sync packet arrived 0.000941568 seconds **after** the seal. That's 941,568 ns. So we take the timestamp from inside that UDP packet and subtract the difference.

```text
1797237722868819132 - 941568 = 1797237722867877564 ns
```

Do the same for the other two events and the order changes

<img src="images/clocks.svg" width="640" style="width:100%;max-width:640px;height:auto;margin-inline:auto" alt="Capture order puts amber before the seal. After aligning the clocks, cobalt activates 303 milliseconds before the seal and amber activates 202 milliseconds after it.">

Amber was about 202 ms too late. That leaves us with cobalt

## The five bytes we left out

Cobalt interleaves the channels. So we take the first value from each channel, then the second value from each channel and so on.

```text
(42, 22, 9), (-22, 50, -7), (-86, 48, 35), (50, 56, -61), ...
```

For each batch, `samples` has one row per channel. Transposing it puts all three readings for a given sample next to each other. 

```python
raw = samples.T.astype("<i4").tobytes()
```

So we prepend `ENTROPY1`, hash the whole thing, wrap it in `idk{}` and submit.

Incorrect.

At this point the archive hash matched, the decoder had consumed every single byte and we had exactly the right number of samples. Turns out we already used the five bytes we needed and then promptly thrown them away.

```text
04 00 00 00 03
```

These were the dimensions at the start of the decompressed file.

Cobalt says to store the *samples* in little endian. It says nothing about converting the dimensions. So we put those five bytes back exactly as we found them right after `ENTROPY1`

```text
45 4e 54 52 4f 50 59 31    ENTROPY1
04 00 00 00                67,108,864 samples per channel
03                         3 channels
2a 00 00 00                42
16 00 00 00                22
09 00 00 00                9
```


With the reconstructed samples in `samples.i32le` and the expanded token stream in `transform.bin` we can hash all 805,306,381 bytes

```sh
(printf ENTROPY1 && head -c 5 transform.bin && cat samples.i32le) | sha256sum
```

Wrap the digest in `idk{}` and we get the flag.

```text
idk{f1ea423f8c85080a7ad882fe6e97bc91772a4953b4193e3779641f66319ac507}
```
