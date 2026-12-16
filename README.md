# bytebudget

What does your STM8 code cost? bytebudget reads the files SDCC already writes
and reports the flash and RAM taken by every function and variable, including
`static` and library ones. It can fail your build when a limit is exceeded.

## Install

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e .
```

On Debian, Ubuntu or Mint, `sudo apt install python3-venv` if the first line fails.
Python 3.9 or newer, no other dependencies.

## Use

Build as usual, then point it at the `.map` file next to your `.ihx`:

```sh
bytebudget build/fw.map --max-flash 8192 --max-ram 768
```

| Exit status | Meaning |
|---|---|
| 0 | within limits |
| 1 | over a limit |
| 2 | input could not be read |

Keep the `.rst` files that SDCC writes: that is where `static` functions come from.
A `-` in the module column means the map names no module (typically a library routine).

## Try it

`sh examples/pin_toggle/build.sh` builds one program twice. The only difference
is `inline` against `static inline` (SDCC 4.2.0, `--opt-code-size`):

| | `main` | total flash |
|---|---|---|
| `inline` | 15 | 51 |
| `static inline` | 15 | 81 |

Both are inlined. `static inline` also leaves two unused functions in flash.

## How it works

1. `.map` gives each memory area's size, the public symbols and the linked objects.
2. `.rst` listings give every label, including `static` ones, with full names.
3. A symbol's size is the distance to the next symbol in the same area.

So the rows always add up to the area sizes. The tests check the flash total
against the data bytes in the `.ihx`.

## What it does not tell you

- **Stack depth.** The RAM figure is variables only. See [ROADMAP.md](ROADMAP.md).
- **Exact library sizes.** Private helpers inside a library have no label here,
  so their bytes are counted with the public symbol before them.
- **Variables placed with `__at`**, which live outside the counted areas.
- Tested with STM8 and SDCC 4.2.0 only.

## Develop

```sh
python -m unittest -v          # compiler test is skipped without sdcc
sh tests/fixtures/rebuild.sh   # regenerate the SDCC output used by the tests
```

## License

MIT
