/* One function nobody calls, one called through a pointer, one plain. */
#include <stdint.h>
volatile uint8_t sink;
void never_called(void) { sink = 9; }
void by_pointer(void) { sink = 2; }
void plain(void) { sink = 1; }
void (*volatile hook)(void) = by_pointer;
void main(void) { plain(); hook(); for (;;) ; }
