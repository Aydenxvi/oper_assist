#include "../native/matcher.h"
#include <assert.h>
#include <stddef.h>

int main(void) {
    const uint8_t requests[] = {1, 2, 4}, slots[] = {5, 3, 2};
    const uint8_t bad[] = {0, 32};
    int result[3];
    assert(oper_match(NULL, 0, NULL, 0, NULL) == 0);
    assert(oper_match(requests, 3, slots, 3, result) == 3);
    assert(result[0] == 1 && result[1] == 2 && result[2] == 0);
    assert(oper_match(requests, 3, NULL, 0, result) == 0);
    assert(result[0] == -1 && result[1] == -1 && result[2] == -1);
    assert(oper_match(NULL, 3, slots, 3, result) == -1);
    assert(oper_match(requests, 3, slots, 3, NULL) == -1);
    assert(oper_match(requests, -1, slots, 3, result) == -1);
    assert(oper_match(slots, 3, slots, 3, result) == -1);
    assert(oper_match(requests, 3, bad, 2, result) == -1);
    assert(oper_match(requests, 3, slots, OPER_MAX_SLOTS + 1, result) == -1);
    return 0;
}
