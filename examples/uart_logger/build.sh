#!/bin/sh
# Build the example for an STM8S103F3 and write the report. Needs sdcc and bytebudget.
set -eu
cd "$(dirname "$0")"
mkdir -p build
for name in main clock uart adc; do
    sdcc -mstm8 --opt-code-size -c "$name.c" -o "build/$name.rel"
done
sdcc -mstm8 build/main.rel build/clock.rel build/uart.rel build/adc.rel -o build/uart_logger.ihx
bytebudget build/uart_logger.map --ihx build/uart_logger.ihx --chip STM8S103F3 \
    --html build/uart_logger.html "$@"
