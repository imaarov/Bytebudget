#include <stdint.h>
const uint8_t table[4] = {1,2,3,4};
uint16_t counter = 7;
uint8_t buf[16];
static uint8_t helper(uint8_t i) { return table[i & 3]; }
uint32_t scale(uint32_t x) { return x * counter + helper((uint8_t)x); }
