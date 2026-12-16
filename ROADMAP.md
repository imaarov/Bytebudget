# Roadmap

## v0.2: worst-case stack depth

**Do it by hand before writing any code.** Use `tests/fixtures/probe`:

1. Draw the call graph starting at `main`, plus the interrupt handler.
2. In the `.rst` files, find what moves the stack pointer in each function:
   `push`, `pushw`, `pop`, `popw`, `sub sp`, `addw sp`, and `call`
   (2 bytes of return address).
3. Find the deepest point of the deepest path. Then add the interrupt: the
   STM8 pushes 9 bytes on entry, before the handler's own use.
4. Check on a real chip: at startup, fill the unused RAM below the stack
   pointer with `0xAA`, run, count how much was overwritten, print it on UART.

Then automate it. Rules to keep:

- Recursion or a call through a function pointer: print `unknown`, never guess.
- Library routines have no listing: show them as `unknown` until there is a
  trustworthy number for them.
- Interrupts with different priorities can nest, and their costs add up.

Prior art: [stm8-stack-usage](https://github.com/basilhussain/stm8-stack-usage)
reports each function on its own, without following the call graph.

## v0.3: compare two builds

`bytebudget diff old.map new.map`: what did this change cost?

## Later

Point out functions nobody calls. For removing them,
[stm8dce](https://github.com/CTXz/STM8-DCE) already exists.
