#ifndef UART_H
#define UART_H
#include <stdint.h>
void uart_init(uint32_t baud);
void uart_put(char c);
void uart_puts(const char *s);
void uart_put_hex8(uint8_t value);
int16_t uart_get(void);
#endif
