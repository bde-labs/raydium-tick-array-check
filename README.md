# raydium-tick-array-check

Catch off-grid ticks, out-of-range prices and missing tick arrays in a Raydium-style concentrated-liquidity pool snapshot.

[![Checks](https://github.com/bde-labs/raydium-tick-array-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/raydium-tick-array-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/raydium-tick-array-check raydium-tick-array-check snapshot.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/raydium-tick-array-check
raydium-tick-array-check snapshot.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/raydium-tick-array-check.git && cd raydium-tick-array-check
python3 -B -m raydium_tick_array_check samples/array_missing.json
python3 -B -m raydium_tick_array_check samples/clean.json
bash check
```

Output of `python3 -B -m raydium_tick_array_check samples/array_missing.json` (exit code 1):

```text
array-missing p1: tick_lower -100 needs a tick array that starts at -600
findings: 1 (tick-bounds 0, price-bounds 0, array-start 0, array-coverage 0, array-missing 1)
```

A small offline tool that reads one made-up JSON snapshot of a Raydium-style Solana concentrated-liquidity pool (tick spacing, current tick, price, liquidity positions and the tick arrays that store tick data) and lists the entries that break the program's published rules: ticks outside the allowed range or off the spacing grid, a price outside the allowed range, a tick array that starts in the wrong place, and a position whose tick array is missing. It uses exact integers only, reads one file, never talks to a chain and never writes a file.

**Engineering demo on made-up data.** No financial advice, no pool or token recommendations, not an audit. A clean result does not mean any real pool is configured correctly.

## Where the numbers come from

The constants and formulas were taken from Raydium CLMM at commit `6d7a0f82d2f293c553c69aaf943377367c6c4cc6` (Apache-2.0, files `tick_math.rs` and `tick_array.rs`): ticks run from -443636 to 443636, the square-root price must be at least 4295048016 and below 79226673521066979257578248091, and a tick array holds 60 ticks of spacing each. No source text or code is copied, so there is no third-party notice file. Orca Whirlpools is under a non-commercial licence and was not read; its different top price constant (79226673515401279992447579055) appears only as a value the tool must accept.

## Run

From this folder: `python3 -B -m raydium_tick_array_check SNAPSHOT_JSON_FILE` (use `-` to read standard input). `bash check` runs the unit tests and the committed samples, offline.

## Input

A UTF-8 JSON object of at most 1,000,000 bytes: `pool` (`tick_spacing`, `tick_current` as whole numbers, `sqrt_price_x64` as a decimal string or whole number), `positions` (each with `id` text and whole-number `tick_lower` and `tick_upper`) and `tick_arrays` (each with whole-number `start_tick_index` and an `initialized_ticks` array of whole numbers). Numbers are read as exact integers and may have at most 100 digits. A file that cannot be read, is too large, is not JSON, lacks a key or has a value of the wrong type exits 2 with one stderr line and nothing on stdout.

## Output and exit codes

One line per finding, `CHECK-ID WHERE: message` (WHERE is a position id, `pool.tick_spacing`, `pool.tick_current`, `pool.sqrt_price_x64`, `tick_arrays[N]` or `tick_arrays[N].initialized_ticks[M]`), then `findings: N (tick-bounds A, price-bounds B, array-start C, array-coverage D, array-missing E)`. Exit 1 if there is any finding, 0 if none, 2 for unusable input and bad usage.

## Rules

- `tick-bounds`: `tick_spacing` is from 1 to 65535; `tick_current` is within the tick range; each position has `tick_lower` below `tick_upper`, both within the range and both exact multiples of `tick_spacing`.
- `price-bounds`: the price is at least the minimum and below the maximum (the top is exclusive).
- `array-start`: an array span is 60 times `tick_spacing`. A `start_tick_index` must be a multiple of the span (the left-edge start index, the floor of the lowest tick over the span times the span, is one), must not be above 443636 and must not be below the left-edge start index. A repeated start index is reported.
- `array-coverage`: each initialized tick lies inside `[start, start + span)` and is a multiple of `tick_spacing`.
- `array-missing`: each position tick within the tick range needs an array whose start equals the floor-division start index of that tick (negative ticks round down).

If `tick_spacing` is not valid, the array rules are skipped.

## Not checked

Orca Whirlpools and any other program, the tick-array bitmap and its extension account, tick-from-price and price-from-tick conversion, swap and fee math, liquidity amounts, account byte layouts, the allowed spacing values of real pool configs, and fixing snapshots. Whether Raydium's own price at the maximum tick equals its maximum constant by rounding or by design was not checked.

## Contributing

Bug reports and rule corrections are welcome. Open an issue at https://github.com/bde-labs/raydium-tick-array-check/issues, or start a
thread at https://github.com/bde-labs/raydium-tick-array-check/discussions. Run `bash check` before you send a change; it must exit 0.
