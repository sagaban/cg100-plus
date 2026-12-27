/* glibc's <malloc.h> on macOS, as far as the simulator and the tests use it (build.sh, tests: -Isim/mac) */
#ifndef MAC_MALLOC_H
#define MAC_MALLOC_H
#include <stdlib.h>
#include <malloc/malloc.h>
#define malloc_usable_size malloc_size
struct mallinfo2 { size_t uordblks; };
static inline struct mallinfo2 mallinfo2(void)
{
    malloc_statistics_t s;
    malloc_zone_statistics(NULL, &s);          /* (all zones) */
    return (struct mallinfo2){ s.size_in_use };
}
#endif
