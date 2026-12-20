/* Calls through a function pointer: the tool cannot know which one, so it takes the deepest. */
#include <stdint.h>
volatile uint8_t sink;
void shallow(void) { sink = 1; }
void deep(void) { volatile uint8_t t[20]; t[0] = 2; sink = t[0]; }
void (*volatile handler)(void) = shallow;
void main(void) {
    handler();
    handler = deep;
    handler();
    for (;;) ;
}
