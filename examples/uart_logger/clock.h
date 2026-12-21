#ifndef CLOCK_H
#define CLOCK_H
#include <stdint.h>
#define F_CPU 16000000UL
void clock_init(void);
void tick_init(void);
uint32_t millis(void);
#endif
