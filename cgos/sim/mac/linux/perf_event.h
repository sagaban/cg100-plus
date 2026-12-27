/* macOS has no perf_event: opening the instruction counter fails, as on a Linux that doesn't allow it, and the counts are 0 */
#ifndef MAC_PERF_EVENT_H
#define MAC_PERF_EVENT_H
struct perf_event_attr { unsigned type, size, exclude_kernel, exclude_hv; unsigned long config; };
enum { PERF_TYPE_HARDWARE, PERF_COUNT_HW_INSTRUCTIONS, PERF_EVENT_IOC_RESET, PERF_EVENT_IOC_ENABLE, PERF_EVENT_IOC_DISABLE };
#define syscall(...) (-1)
#endif
