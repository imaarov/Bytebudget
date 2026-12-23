# Report design

The report is one HTML file with no network access. It is for people who read linker maps and
datasheets and want to know three things within ten seconds: does it fit, what costs the most,
and is the stack safe. After that it lets them go down to the line of C.

## Decisions

- **Chrome is ink on paper; colour only ever means data.** Five data colours, one per kind of
  thing, the same everywhere: your code (blue), the runtime library (orange), read-only data
  (aqua), RAM variables (violet), the stack (magenta). Grey is for startup code, vectors and
  bytes without a label. They are checked with the data-visualisation validator on both surfaces.
  Orange, aqua and magenta are under 3:1 on white, so every mark has a visible name or a table
  next to it, and text never uses these colours.
- **One memorable thing: the address rulers.** Flash is drawn as the real address range
  0x8000..end, RAM as 0x0000..end with the stack growing down from the top towards the
  variables. The gap in between is the margin that matters. The rulers stay in view while you
  scroll, and anything you point at in a table, tree or treemap lights up where it sits on them.
- **Uncertainty is drawn, not hidden.** An exact figure is solid. An upper bound is hatched, a
  lower bound is solid with an open end. Nothing the tool cannot prove is shown as a number
  without saying what kind of number it is.
- **Names first.** C names, not linker labels. String constants show their text, a function's
  `static` variable shows as `digits` in `uart_put_hex8`, library routines without a public
  label are marked as such.
- **Everything leads to the same drawer.** Function, variable, constant: one place to see
  size, callers, callees, who touches a variable, the C lines and the assembly.
- **Every chart has a table.** The treemap is a toggle of the symbols table; the bars are
  legends with the numbers in them.
- **English and Persian are equal.** Persian is right to left, with addresses, hex, assembly and
  symbol names kept left to right. Digits stay Latin unless you choose Persian digits.

## Type

Vazirmatn (SIL OFL 1.1, subset and embedded) for all text, in Latin and Persian, tabular figures
for numbers. The system monospace font for addresses, hex, assembly and symbol names only.

## Layout

    +--------------------------------------------------------------+
    | bytebudget  uart_logger.map, STM8S103F3         [EN|FA] [theme]
    | Flash  0x8000 [#######..................] 0x9FFF  2,764 / 8,192
    | RAM    0x0000 [#.....................////] 0x03FF  61 + <=104 stack
    +--------------------------------------------------------------+
    | Overview | Symbols | Stack | Source                          |
    |                                                  +-----------+
    |   content                                        | drawer    |
    |                                                  +-----------+

## Reviewed against the defaults

The first sketch was cards with a donut and a hero number. That is what every size report
looks like, so it was dropped for rulers and ranked tables. A separate accent colour was dropped
too: selection and focus use ink, so colour stays reserved for data. Monospace is only for
things that are code.
