#!/bin/sh
# Regenerate the SDCC output the tests read. Made with SDCC 4.2.0.
# If another SDCC version gives other sizes, update the numbers in the tests.
set -eu
cd "$(dirname "$0")"

keep() { rm -f ./*.asm ./*.lst ./*.rel ./*.sym ./*.lk; }

(
  cd probe
  sdcc -mstm8 --opt-code-size -c drv.c
  sdcc -mstm8 --opt-code-size -c main.c
  sdcc -mstm8 main.rel drv.rel -o fw.ihx
  keep
)
(
  cd longnames
  sdcc -mstm8 -c a_very_long_module_name_for_testing.c
  sdcc -mstm8 a_very_long_module_name_for_testing.rel -o fw.ihx
  keep
)
