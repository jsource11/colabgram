"""Primitive specs of the bits engine (manim-free).

Binary numbers as light switches, logic gates with their truth tables, and RSA's modular
arithmetic with small primes. Also hosts the deterministic values the renderer draws (place
value sums, gate outputs, RSA keys and square-and-multiply steps), so they can be tested
without rendering. Every value is a plain Python int.
"""

from __future__ import annotations

import math
from typing import Any

from ..primitives import Param, Primitive

MAX_WIDTH = 8  # switches in one row
MAX_VALUES = 8  # numbers shown one after another
PRIME_RANGE = (2, 97)
MAX_STEPS = 6  # square-and-multiply lines that fit under the exchange
GATES = ("and", "or", "not", "nand")
STEPS = ("keys", "encrypt", "decrypt")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


# -- parameter checks ---------------------------------------------------------------------
def _values(value: Any) -> list[int]:
    if _is_int(value):
        value = [value]
    if (
        not isinstance(value, (list, tuple))
        or not 1 <= len(value) <= MAX_VALUES
        or not all(_is_int(v) and 0 <= v <= 2**MAX_WIDTH - 1 for v in value)
    ):
        raise ValueError(
            f"must be a number or a list of 1 to {MAX_VALUES} numbers, each between 0 and "
            f"{2**MAX_WIDTH - 1}"
        )
    return [int(v) for v in value]


def _width(value: Any) -> int:
    if not _is_int(value) or not 1 <= value <= MAX_WIDTH:
        raise ValueError(f"must be an integer between 1 and {MAX_WIDTH}")
    return int(value)


def _is_prime(n: int) -> bool:
    return n >= 2 and all(n % k for k in range(2, math.isqrt(n) + 1))


def _prime(value: Any) -> int:
    lo, hi = PRIME_RANGE
    if not _is_int(value) or not lo <= value <= hi or not _is_prime(value):
        raise ValueError(f"must be a prime number between {lo} and {hi}")
    return int(value)


def _positive(value: Any) -> int:
    if not _is_int(value) or value < 0:
        raise ValueError("must be an integer >= 0")
    return int(value)


# -- values the renderer draws ------------------------------------------------------------
def place_values(width: int) -> list[int]:
    """Place value of each switch, left to right: [8, 4, 2, 1] for 4 switches."""
    return [2 ** (width - 1 - i) for i in range(width)]


def bit_digits(value: int, width: int) -> list[int]:
    """The switches of ``value``, left to right: 5 on 4 switches -> [0, 1, 0, 1]."""
    return [(value >> (width - 1 - i)) & 1 for i in range(width)]


def place_sum(value: int, width: int) -> str:
    """Place values of the switches that are on, adding up to the decimal: '4 + 1 = 5'."""
    terms = [str(p) for p, bit in zip(place_values(width), bit_digits(value, width)) if bit]
    if not terms:
        return "0"
    if len(terms) == 1:
        return terms[0]
    return " + ".join(terms) + f" = {value}"


def gate_inputs(gate: str) -> list[str]:
    return ["A"] if gate == "not" else ["A", "B"]


def gate_output(gate: str, inputs: tuple[int, ...]) -> int:
    if gate == "not":
        return 1 - inputs[0]
    both = inputs[0] & inputs[1]
    if gate == "and":
        return both
    if gate == "nand":
        return 1 - both
    return inputs[0] | inputs[1]


def truth_table(gate: str) -> list[tuple[tuple[int, ...], int]]:
    """Rows of the gate's truth table in counting order: ((A, B), Q)."""
    count = len(gate_inputs(gate))
    rows = []
    for n in range(2**count):
        inputs = tuple((n >> (count - 1 - i)) & 1 for i in range(count))
        rows.append((inputs, gate_output(gate, inputs)))
    return rows


def rsa_keys(p: int, q: int, e: int) -> dict[str, int]:
    """n, φ(n) and the private exponent d (e·d ≡ 1 mod φ); e must be valid (see the check)."""
    n, phi = p * q, (p - 1) * (q - 1)
    return {"n": n, "phi": phi, "e": e, "d": pow(e, -1, phi)}


def rsa_key_lines(p: int, q: int, e: int) -> list[str]:
    """Key generation, one mathtext line per step."""
    k = rsa_keys(p, q, e)
    return [
        f"n = p \\cdot q = {p} \\cdot {q} = {k['n']}",
        f"\\varphi(n) = (p - 1)(q - 1) = {p - 1} \\cdot {q - 1} = {k['phi']}",
        f"e = {e},\\ \\gcd({e}, {k['phi']}) = 1",
        f"d = {k['d']}:\\ {e} \\cdot {k['d']} = {e * k['d']} \\equiv 1\\ (\\mathrm{{mod}}\\ {k['phi']})",
    ]


def modpow_steps(base: int, exp: int, mod: int) -> tuple[list[str], int]:
    """Square-and-multiply for ``base^exp mod mod``, one mathtext line per step (every number
    reduced mod ``mod`` as soon as it is computed). Returns (lines, result)."""
    powers = [base % mod]  # base^(2^k) mod n
    lines = []
    for k in range(1, exp.bit_length()):
        prev = powers[-1]
        square = prev * prev
        powers.append(square % mod)
        head = f"{base}^{{{2**k}}}"
        line = f"{head} = {square}" if k == 1 and prev == base else f"{head} \\equiv {prev}^{{2}} = {square}"
        lines.append(line + (f" \\equiv {square % mod}" if square % mod != square else ""))
    used = [k for k in range(exp.bit_length()) if exp >> k & 1]
    top = used[-1]
    acc, acc_exp = powers[top], 2**top
    for k in reversed(used[:-1]):
        product = acc * powers[k]
        acc_exp += 2**k
        line = f"{base}^{{{acc_exp}}} \\equiv {acc} \\cdot {powers[k]} = {product}"
        acc = product % mod
        lines.append(line + (f" \\equiv {acc}" if acc != product else ""))
    return lines, acc


def step_count(exp: int) -> int:
    """Lines ``modpow_steps`` draws for ``exp``: squarings plus multiplications."""
    return exp.bit_length() - 1 + bin(exp).count("1") - 1


def rsa_exchange(step: str, p: int, q: int, e: int, message: int) -> dict[str, Any]:
    """What the encrypt/decrypt step shows: header, lines, input and output chips."""
    k = rsa_keys(p, q, e)
    n, d = k["n"], k["d"]
    cipher = pow(message, e, n)
    if step == "encrypt":
        lines, out = modpow_steps(message, e, n)
        head = f"c = m^{{e}}\\ \\mathrm{{mod}}\\ n = {message}^{{{e}}}\\ \\mathrm{{mod}}\\ {n}"
        return {"head": head, "lines": lines, "given": f"m = {message}", "result": f"c = {out}",
                "value": out}
    lines, out = modpow_steps(cipher, d, n)
    head = f"m = c^{{d}}\\ \\mathrm{{mod}}\\ n = {cipher}^{{{d}}}\\ \\mathrm{{mod}}\\ {n}"
    return {"head": head, "lines": lines, "given": f"c = {cipher}", "result": f"m = {out}",
            "value": out}


# -- cross-parameter checks -----------------------------------------------------------------
def _bits_fit(params: dict[str, Any]) -> None:
    top = 2 ** params["width"] - 1
    for v in params["values"]:
        if v > top:
            raise ValueError(f"value {v} needs more than {params['width']} switches (at most {top})")


def _rsa_valid(params: dict[str, Any]) -> None:
    p, q, e, m = params["p"], params["q"], params["e"], params["message"]
    if p == q:
        raise ValueError("'p' and 'q' must be different primes")
    n, phi = p * q, (p - 1) * (q - 1)
    if not 2 <= e < phi:
        raise ValueError(f"'e' {e} must be between 2 and φ(n) - 1 = {phi - 1}")
    if math.gcd(e, phi) != 1:
        raise ValueError(f"'e' {e} shares a factor with φ(n) = {phi}; pick e with gcd(e, {phi}) = 1")
    if m >= n:
        raise ValueError(f"'message' {m} must be smaller than n = {n}")
    if len(params["names"]) != 2:
        raise ValueError("'names' must be two names: the sender and the receiver")
    step = params["step"]
    if step in ("encrypt", "decrypt"):
        name, exp = ("e", e) if step == "encrypt" else ("d", rsa_keys(p, q, e)["d"])
        if step_count(exp) > MAX_STEPS:
            raise ValueError(
                f"exponent {name} = {exp} needs {step_count(exp)} steps; at most {MAX_STEPS} fit "
                "on screen (choose smaller primes or another e)"
            )


_CAPTION = Param("caption", "str", doc="Short line under the stage.")

PRIMITIVES: list[Primitive] = [
    Primitive(
        "bits",
        "values",
        (
            Param("values", "custom", required=True, check=_values,
                  doc=f"A number or up to {MAX_VALUES} numbers shown in turn, e.g. [0, 1, 2, 3]."),
            Param("width", "custom", default=4, check=_width,
                  doc=f"Switches in the row (1-{MAX_WIDTH}); each value must fit."),
            Param("sum", "bool", default=True,
                  doc="Place values of the switches that are on, adding up to the decimal."),
            _CAPTION,
        ),
        "Binary as light switches: each switch lights its place value; the lit ones add up.",
        check=_bits_fit,
    ),
    Primitive(
        "bits_gate",
        "gate",
        (
            Param("gate", "choice", required=True, choices=GATES,
                  doc="and, or, not, or nand (drawn as an AND followed by a NOT)."),
            _CAPTION,
        ),
        "A logic gate symbol and its truth table, row by row; wires light up with 1 and dim with 0.",
    ),
    Primitive(
        "bits_rsa",
        "step",
        (
            Param("step", "choice", required=True, choices=STEPS,
                  doc="keys: n, φ(n), e, d; encrypt: c = m^e mod n; decrypt: m = c^d mod n."),
            Param("p", "custom", default=3, check=_prime, doc="First prime (2-97)."),
            Param("q", "custom", default=11, check=_prime, doc="Second prime (2-97), not p."),
            Param("e", "custom", default=3, check=_positive,
                  doc="Public exponent: 2 <= e < φ(n) with gcd(e, φ(n)) = 1."),
            Param("message", "custom", default=7, check=_positive,
                  doc="The number sent, smaller than n = p·q."),
            Param("names", "str_list", default=["Alice", "Bob"],
                  doc="Sender and receiver (encrypt/decrypt)."),
            _CAPTION,
        ),
        "RSA with small primes: key generation, encryption and decryption step by step.",
        check=_rsa_valid,
    ),
]
