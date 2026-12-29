"""Reconstruct M1cro$oft from the XLSX. Python 3.10+ and the z3 executable."""
import argparse
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile


def extract(book):
    with ZipFile(book) as z:
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    cells = {c.get("r"): c.findtext("{*}f") or c.findtext("{*}v")
             for c in sheet.findall(".//{*}c")}
    symbols = [int(cells[f"J{i}"]) for i in range(22, 3704)]
    sources = [int(re.search(r">=83\),B(\d+),", cells[f"B{i}"])[1])
               for i in range(29, 721)]
    gates = []
    for i in range(1413, 15679):
        formula = cells[f"B{i}"]
        refs = [int(x) for x in re.findall(r"B(\d+)", formula)]
        assert max(refs) < i and formula.startswith("--NOT(")
        # NOT(a) is NAND(a, a).
        gates.append((refs[0], refs[-1], "OR(" in formula))
    return symbols, sources, gates


def crc8(data):
    reg = 0
    for byte in data:
        reg ^= byte
        for _ in range(8):
            reg = ((reg << 1) ^ (7 if reg & 128 else 0)) & 255
    return reg


def packets(symbols):
    assert symbols[64 * 57:] == [0] * 34
    for i in range(64):
        zero, *data = symbols[57*i:57*(i+1)]
        assert zero == 0 and all(4 <= s <= 7 for s in data)
        for shift, lane in [(1, "A"), (0, "B")]:
            bits = "".join(str((s >> shift) & 1) for s in data)
            packet = int(bits, 2).to_bytes(7, "big")
            if i == 0:
                print(lane, packet.hex(" "))
            assert packet[5] == i and crc8(packet[:6]) == packet[6]
    print("128 packets passed the counter and CRC checks")


def replay(circuit, route):
    symbols, sources, gates = circuit
    v = [0] * 15679
    output = bytearray()
    first_error = None
    acks = 0
    for n, s in enumerate([0] + symbols + [0]):
        lane = route[max(0, min(63, (n-1)//57))] == "B"
        v[24:29] = [int(n == 0), s >> 2, (s >> 1) & 1, s & 1, int(lane)]
        acks += v[722]
        if v[1411] and first_error is None:
            first_error = acks
        if 3650 <= n <= 3683 and v[724]:
            output.append(sum(v[725+k] << k for k in range(8)))
        for row, (a, b, nor) in enumerate(gates, 1413):
            v[row] = 1 - ((v[a] | v[b]) if nor else (v[a] & v[b]))
        v[721:1413] = [v[r] for r in sources]
    print(f"{acks} ACKs, first B1411 failure {first_error}, {len(output)} captures")
    return output


def symbolic(circuit):
    symbols, sources, gates = circuit
    nodes = [None] * 66  # 1 is true, 2 through 65 are route variables.
    memo = {}

    def land(a, b):
        if a == -1 or b == -1 or a == -b:
            return -1
        if a == 1 or a == b:
            return b
        if b == 1:
            return a
        key = (a, b) if a < b else (b, a)
        if key not in memo:
            memo[key] = len(nodes)
            nodes.append(key)
        return memo[key]

    v = [-1] * 15679
    valid = []
    for n, s in enumerate([0] + symbols + [0]):
        v[24] = 1 if n == 0 else -1
        for k in range(3):
            v[27-k] = 1 if s & (1 << k) else -1
        v[28] = 2 + max(0, min(63, (n-1)//57))
        if n >= 3650:
            valid.append(v[724])
        for row, (a, b, nor) in enumerate(gates, 1413):
            v[row] = land(-v[a], -v[b]) if nor else -land(v[a], v[b])
        v[721:1413] = [v[r] for r in sources]
    root = valid[0]
    assert valid == [root] * 32 + [-1, -1]
    return nodes, root


def solve(nodes, root, path):
    # Assign consecutive variable numbers only to the reachable network.
    ids = {i: i for i in range(1, 66)}
    pending = [abs(root)]
    while pending:
        i = pending.pop()
        if i not in ids:
            ids[i] = len(ids) + 1
            pending.extend(map(abs, nodes[i]))

    def lit(i):
        return ids[i] if i > 0 else -ids[-i]

    count = len(ids) - 65
    print(count, "AND gates feeding B724")
    with path.open("w") as f:
        print("p cnf", len(ids), 3*count+1, file=f)
        for i in sorted(ids):
            if i <= 65:
                continue
            a, b = map(lit, nodes[i])
            t = ids[i]
            print(-t, a, 0, file=f)
            print(-t, b, 0, file=f)
            print(t, -a, -b, 0, file=f)
        print(lit(root), 0, file=f)

    def query():
        return subprocess.check_output(["z3", str(path)], text=True)

    answer = query()
    assert "s SATISFIABLE" in answer
    model = {int(x) for line in answer.splitlines() if line.startswith("v ")
             for x in line.split()[1:]}
    assert all(i in model or -i in model for i in range(2, 66))
    route = "".join("B" if i in model else "A" for i in range(2, 66))
    print(route, flush=True)
    body = path.read_text().split("\n", 1)[1]
    block = " ".join(str(-i if i in model else i) for i in range(2, 66))
    path = path.with_name("other.cnf")
    path.write_text(f"p cnf {len(ids)} {3*count+2}\n{body}{block} 0\n")
    second = query()
    assert "s UNSATISFIABLE" in second
    print("Second route: UNSAT")
    return route


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("book", type=Path)
    parser.add_argument("--inspect", action="store_true", help="stop before SAT")
    parser.add_argument("--cnf", type=Path, metavar="DIR",
                        help="save both SAT queries in a new directory")
    args = parser.parse_args()
    if args.inspect and args.cnf:
        parser.error("--inspect stops before CNF generation")
    if args.cnf:
        args.cnf.mkdir()
    circuit = extract(args.book)
    packets(circuit[0])
    for lane in "AB":
        print("All", lane, flush=True)
        replay(circuit, lane*64)
    if args.inspect:
        return
    with tempfile.TemporaryDirectory() as folder:
        route = solve(*symbolic(circuit), (args.cnf or Path(folder)) / "route.cnf")
    result = replay(circuit, route)
    assert len(result) == 32
    print("idk{" + result.hex() + "}")


if __name__ == "__main__":
    main()
