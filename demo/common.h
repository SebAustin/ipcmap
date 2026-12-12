/*
 * Shared by every program in the Demo Workload: a small robot arm
 * controller that deliberately produces an Inversion and a Blocked Cycle.
 */
#ifndef IPCMAP_DEMO_COMMON_H
#define IPCMAP_DEMO_COMMON_H

#include <stdint.h>

/* Priorities. The planner sits between the sampler and the logger. */
#define PRIO_SAMPLER 40
#define PRIO_PLANNER 20
#define PRIO_RING_SERVER 15
#define PRIO_BACKGROUND 10
#define PRIO_LOGGER 8

/* Channel names. Each Server publishes its channel under one of these. */
#define CHANNEL_LOGGER "logger"
#define CHANNEL_GRIPPER "gripper_srv"
#define CHANNEL_SAFETY "safety_srv"

#define CONNECT_TIMEOUT_MS 5000
#define DEFAULT_RUN_SECONDS 5

enum demo_msg_type {
    MSG_READING = 1,  /* control_loop or planner -> logger */
    MSG_GRIP = 2,     /* control_loop -> gripper_srv */
    MSG_CHECK = 3,    /* gripper_srv -> safety_srv */
    MSG_POSITION = 4, /* safety_srv -> gripper_srv */
};

typedef struct {
    uint16_t type;
    uint16_t reserved;
    int32_t value;
} demo_msg_t;

typedef struct {
    int32_t status;
} demo_reply_t;

/* Run the calling thread at a fixed priority under FIFO scheduling. */
int demo_set_priority(int priority);

/* Keep the calling thread on CPU 0, so priorities decide who runs. */
int demo_pin_to_cpu0(void);

/* Name the calling thread, so it is readable in a Trace. */
void demo_name_thread(const char *name);

/* Use this much CPU time. Time spent preempted does not count. */
void demo_burn_ms(unsigned milliseconds);

/* Sleep for this long. */
void demo_sleep_ms(unsigned milliseconds);

/* Milliseconds on the monotonic clock. */
uint64_t demo_now_us(void);

/* Make a channel findable by name. Returns 0, or -1 with errno set. */
int demo_publish_channel(const char *name, int chid);

/* Connect to a published channel, waiting for it to appear. Returns a
 * connection id, or -1 with errno set. */
int demo_connect(const char *name, unsigned timeout_ms);

/* Read the run time in seconds from the last argument, or use the default. */
unsigned demo_run_seconds(int argc, char **argv);

/* End the process after this long, even if its threads are blocked. */
void demo_stop_after(unsigned seconds);

#endif
