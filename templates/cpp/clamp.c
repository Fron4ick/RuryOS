#include "clamp.h"

int clamp_int(int value, int lower, int upper) {
    if (lower > upper) {
        int saved = lower;
        lower = upper;
        upper = saved;
    }
    if (value < lower) {
        return lower;
    }
    if (value > upper) {
        return upper;
    }
    return value;
}
