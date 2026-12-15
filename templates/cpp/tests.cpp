#include "clamp.h"
#include <climits>

int main() {
    if (clamp_int(-1, 0, 100) != 0 || clamp_int(110, 0, 100) != 100) {
        return 1;
    }
    if (clamp_int(50, 100, 0) != 50 || clamp_int(1, 10, 10) != 10) {
        return 2;
    }
    if (clamp_int(INT_MAX, INT_MIN, INT_MAX) != INT_MAX || clamp_int(INT_MIN, 0, INT_MAX) != 0) {
        return 3;
    }
    return 0;
}
