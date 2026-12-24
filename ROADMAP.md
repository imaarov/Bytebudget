# Roadmap

## Done

- **0.1** Flash and RAM per function and variable, from the `.map` and `.rst` files.
- **0.2** Worst-case stack depth, decoded from the machine code and labelled exact,
  upper bound or lower bound. Checked against the uCsim simulator.
- **0.3** The interactive report in English and Persian, names for `static`
  functions, local variables and strings, findings (runtime library, unwired
  interrupts, unreferenced functions).
- **0.4** `bytebudget diff` between two builds, the call chain that pulls each
  function in (`--why`), and tests on three SDCC versions.

## Next

**Measure the stack on a real chip.** bytebudget proves a figure from the code. A
small C snippet that fills the unused RAM with `0xAA` at start-up and reports how
much was overwritten would let you check the figure on your own board. The
measured value must never be above an exact or upper-bound figure.

**More chips.** Only chips whose sizes were checked against a datasheet are in
`chips.py`. STM8S105 and the other families are missing for that reason, not because
they do not work: pass `--flash-size` and `--ram-size`. Adding a chip is one line
and a datasheet page number in the commit message.

**Register names.** Peripheral registers are shown by address. A name table needs
the vendor's register list for each chip, checked, not recalled.

**Names for library helpers.** Routines such as `sub_84cb` are SDCC library code
with no label in the listing. The library's own symbols could name them.

**The large memory model and SDCC 4.3 and 4.4.** The tests run on 4.0.0, 4.2.0 and
4.5.0. Reports of listings that parse wrongly are the most useful contribution.

**Comparison in the report.** `diff` prints text, Markdown and JSON. A third view
in the HTML report would show the change on the same rulers.

## Maybe

- Writes to the interrupt priority registers through a computed pointer are not
  detected. A conservative rule (any store through a pointer might do it) would
  turn many exact results into upper bounds, so it needs a measured trade-off first.
- Removing functions nobody calls is a different job:
  [stm8dce](https://github.com/CTXz/STM8-DCE) already exists. bytebudget only reports them.

Prior art for the stack figure:
[stm8-stack-usage](https://github.com/basilhussain/stm8-stack-usage) reports each
function on its own, without following the call graph.
