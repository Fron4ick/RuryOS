#include "clamp.h"
#include <cstdio>

int main() {
    std::printf("volume=%d\n", clamp_int(125, 0, 100));
    return 0;
}
