#include "uart.h"
#include "clock.h"
#include "stm8s103.h"

#define RX_SIZE 32
static uint8_t rx_buf[RX_SIZE];
static volatile uint8_t rx_head, rx_tail;

void uart_init(uint32_t baud)
{
    uint16_t div = (uint16_t)(F_CPU / baud);
    /* BRR2 must be written before BRR1. */
    UART1_BRR2 = (uint8_t)(((div >> 8) & 0xF0) | (div & 0x0F));
    UART1_BRR1 = (uint8_t)((div >> 4) & 0xFF);
    UART1_CR2 = 0x2C;   /* TEN | REN | RIEN */
}

void uart1_rx_isr(void) __interrupt(18)
{
    uint8_t byte = UART1_DR;
    uint8_t next = (uint8_t)((rx_head + 1) % RX_SIZE);
    if (next != rx_tail) {
        rx_buf[rx_head] = byte;
        rx_head = next;
    }
}

void uart_put(char c)
{
    while (!(UART1_SR & 0x80)) ;
    UART1_DR = (uint8_t)c;
}

void uart_puts(const char *s)
{
    while (*s) uart_put(*s++);
}

void uart_put_hex8(uint8_t value)
{
    static const char digits[] = "0123456789ABCDEF";
    uart_put(digits[value >> 4]);
    uart_put(digits[value & 15]);
}

int16_t uart_get(void)
{
    uint8_t byte;
    if (rx_head == rx_tail) return -1;
    byte = rx_buf[rx_tail];
    rx_tail = (uint8_t)((rx_tail + 1) % RX_SIZE);
    return byte;
}
