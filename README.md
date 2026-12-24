# bytebudget

**Where did your flash and RAM go?** bytebudget reads the files SDCC already
writes and turns them into one offline HTML report: every function, variable
and string by name, what each costs, and the worst-case stack depth, proven
from the machine code. English and Persian (فارسی), light and dark.

English | [فارسی](README.fa.md)

![The overview: flash and RAM address rulers, findings, and the biggest symbols](docs/images/overview-en.png)

Nothing here is guessed. A number is either exact, or it is labelled as an
upper bound, a lower bound, or unknown, and the report says why.

**[Open the live example report](https://imaarov.github.io/Bytebudget/example-report.html)**
to click through it before you install anything. It is one file with no network
use, so you can also [download it](docs/example-report.html) and open it offline.

## Install

```sh
pipx install git+https://github.com/imaarov/Bytebudget
```

On Debian, Ubuntu and Mint, `sudo apt install pipx` first. pipx puts the
`bytebudget` command on your PATH without touching your system Python. Python 3.9
or newer, no other dependencies.

To work on bytebudget itself, clone it and install it into a virtual environment:

```sh
git clone https://github.com/imaarov/Bytebudget && cd Bytebudget
python3 -m venv .venv && . .venv/bin/activate     # needs python3-venv on Debian and Mint
pip install -e .
```

## Use

Build as usual with SDCC, then point bytebudget at the `.map` file. It finds the
`.ihx` and the `.rst` listings next to it.

```sh
bytebudget build/fw.map --chip STM8S103F3 --html report.html
```

That prints a summary in the terminal and writes `report.html`. Open it in any
browser. Add `--lang fa` to open it in Persian (you can switch inside the page).

```
FLASH  2764 bytes of 8192  (33.7%)
STACK  worst case 104 bytes (upper bound)
  main program     90  ... > main 2 (+2 return) > handle 0 > print_status 16 ...
  IRQ18 uart1_rx_isr   14  CPU saves 9 > uart1_rx_isr 3 (+2 return) > _modsint 0
  upper bound because: Call through a function pointer (possible targets: 1) at 17 places
```

| Option | Meaning |
|---|---|
| `--chip NAME` | Flash and RAM sizes of a known chip (see below) |
| `--flash-size N`, `--ram-size N` | Sizes in bytes. They override `--chip`. `--max-flash` and `--max-ram` also work |
| `--ihx FILE` | The `.ihx` file, if it is not next to the `.map`. It is needed for the stack figure |
| `--html FILE` | Write the interactive report |
| `--lang en\|fa` | Language the report opens in |
| `--json FILE` | Everything the report shows, as JSON, for your own scripts |
| `--top N` | Show only the N biggest symbols in the terminal |
| `--why NAME` | Say what pulls this function or variable into the firmware |
| `--no-asm` | Leave the disassembly out of `--html` and `--json` (much smaller files) |

Known chips: STM8S003F3, STM8S103F3, STM8S207 and STM8S208 (C6, C8, CB, K6, R6,
R8, RB variants) and STM8L051F3. The sizes come from the datasheets. A chip that is
missing is one `--flash-size` and `--ram-size` away.

| Exit status | Meaning |
|---|---|
| 0 | no finding at error level |
| 1 | an error-level finding: flash is over its size, the variables do not fit in RAM, or the stack can need more than the free RAM |
| 2 | an input file could not be read |

Use it in CI: the status makes the build fail when the firmware stops fitting.

Keep the `.rst` files SDCC writes. Without them `static` functions and local
variables have no names.

## The report

![The stack view: a tower per entry point, drawn to scale](docs/images/stack-en.png)

- **Overview.** Two address rulers, flash from `0x8000` and RAM from `0x0000`
  with the stack growing down from the top. Hover or select anything and its
  place lights up on both rulers. Below them are the findings, worth reading first.
- **Symbols.** Every function, variable, constant and string, with search,
  filters, sorting, and a treemap grouped by source file. Names come first:
  `static` functions, local `static` variables (`counter` in `isr`), and string
  constants shown as their text.
- **Details of one symbol.** Click anything. You get its address and size, who
  calls it and what it calls, which variables it touches, a hex dump, and the
  disassembly with your C line above each instruction and SDCC's cycle count.
- **Stack.** The worst-case path from each entry point drawn to scale, a call
  tree, and the reasons when the figure is not exact.
- **Source.** The bytes of code each C file produced, and each C line's bytes and SDCC's cycle numbers. Library code has no C source.

![A function in the dark theme: callers, callees, variables, stack](docs/images/drawer-dark.png)

Persian is a full translation, laid out right to left. Names, addresses, hex and
assembly stay left to right. Digits are Latin by default, with a switch for Persian
digits. The page is keyboard-friendly (`/` jumps to search, `Esc` closes details),
works down to phone width, and prints.

## Findings

The report points out what costs you most, for example:

- code from SDCC's **runtime library** and how much of your flash it is (`printf`
  alone can be most of a small chip),
- interrupt handlers that are **never wired** into the vector table. SDCC puts the
  table in the file that contains `main()`, so a handler in another file needs its
  `__interrupt` prototype there, or it silently does nothing,
- functions that **nothing calls**,
- the vector table's size and how many slots are in use,
- flash, RAM and stack against your chip's limits.

## Why is it in my flash?

```
$ bytebudget build/uart_logger.map --why strlen
strlen: function, 13 bytes of flash
  main -> handle -> print_status -> printf -> _print_format -> strlen
  (the shortest chain of direct calls; other callers may exist)
```

For a variable or a string it lists the functions that use it. A library function
that nothing calls is explained too: the linker always takes a whole module. The
report shows the same chain when you open a function.

## What did my change cost?

Keep the build from before the change, then compare:

```sh
bytebudget diff before/fw.map build/fw.map --chip STM8S103F3
```

It lists flash, RAM and stack, and every symbol that was added, removed, grown or
shrunk. String constants are matched by their text and local `static`s by function
and name, so SDCC's renumbering is not reported as a change. Two exact stack
figures are subtracted. If either is a bound, it says only what the bounds prove.

| Option of `diff` | Meaning |
|---|---|
| `--fail-flash-growth N`, `--fail-ram-growth N` | Exit 1 if flash or the variables grew by more than N bytes |
| `--markdown FILE` | A summary you can post as a pull request comment |
| `--json FILE` | The comparison as JSON |
| `--old-ihx`, `--new-ihx` | The `.ihx` files, if they are not next to the maps |

`diff` also exits 1 when the new build has an error-level finding.

## How far to trust the numbers

| What | How it is obtained | How sure |
|---|---|---|
| Flash and RAM totals | The linker's `.map`. The flash total is also checked against the data bytes in the `.ihx` | Exact |
| Size of one symbol | The distance to the next label, cut off at the end of its own module. Library bytes with no label are shown as "(no label)" | Exact for labelled symbols, except the case under [limits](#what-it-does-not-tell-you) |
| Names | Labels in the `.rst` listings. SDCC's leading underscore is removed. Library routines the map names are named | Exact. Library helpers that have no name show as `sub_XXXX` |
| Stack | Decoded from the machine code in the `.ihx`: every `call` (2 bytes, 3 for `callf`), `push`, `sub sp`, and 9 bytes for an interrupt | See below |
| Cycle counts | The numbers SDCC prints in the listing | Not measured on a chip |

The stack figure is one of three things, and the report says which:

- **Exact.** Every call is direct, nothing recurses, interrupts cannot nest.
- **Upper bound (`≤`).** There are calls through function pointers, or an interrupt
  may be interrupted. bytebudget counts the worst case it can find. The real
  figure is this or less.
- **Lower bound (`≥`).** Something could not be followed: recursion (one level is
  counted), a jump through a register, a call with no known target, a direct load of
  the stack pointer, or bytes that are not an instruction. The real figure is this or
  more. The reasons are listed.

It is checked against the uCsim simulator: exact results equal the measured stack,
upper bounds are never below it, and lower bounds are never above it
(`tests/test_stack_dynamic.py`, which runs when the simulator is installed:
`sdcc-ucsim` on Debian and Ubuntu).

## What it does not tell you

- **Writes to the interrupt priority registers through a computed pointer** are not
  detected, so nesting that only happens that way is missed.
- **Function pointers are approximated.** The possible targets are the code
  addresses that appear as constants in code and data, or are pushed as two bytes
  before a call.
- **A library routine with no label** can be counted in the size of the symbol in
  front of it (seen with SDCC 4.0.0's `printf`).
- **Variables placed with `__at`** live outside the counted areas.
- **Peripheral registers** are shown by address only.
- Tested with **SDCC 4.0.0, 4.2.0 and 4.5.0** (the Ubuntu packages). If another
  version prints something that is read wrongly, please open an issue with the
  `.map`, `.rst` and `.ihx`.
- The ordinary interrupt frame was not triggered in the simulator, only `trap`,
  which measured the 9 bytes that bytebudget assumes for an interrupt.

## Try it

`examples/uart_logger` is a small realistic firmware: UART logger with `printf`,
an ADC and a clock. `sh examples/uart_logger/build.sh` builds it and writes
`build/uart_logger.html`. It shows what usually surprises people: the runtime library
is 65% of the flash used, and almost all of that is one function, `_print_format`.

`examples/pin_toggle` builds one program twice, differing only in `inline` against
`static inline` (SDCC 4.2.0, `--opt-code-size`):

| | `main` | total flash |
|---|---|---|
| `inline` | 15 | 51 |
| `static inline` | 15 | 81 |

Both are inlined. `static inline` also leaves two unused functions in flash.

## Develop

```sh
python -m unittest -v          # SDCC, the simulator and a browser are used when found
sh tests/fixtures/rebuild.sh   # regenerate the SDCC output used by the tests
```

The browser tests use Playwright and Chromium (`pip install playwright &&
playwright install chromium`). Without them those tests are skipped. Design
decisions of the report are in [docs/DESIGN.md](docs/DESIGN.md), and plans in
[ROADMAP.md](ROADMAP.md). The Persian font is Vazirmatn (SIL OFL 1.1), embedded in
the report; its licence is next to it in `src/bytebudget/report/`.

## License

MIT
