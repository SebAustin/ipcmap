#include "common.h"

#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>
#include <time.h>
#include <unistd.h>

#define CHANNEL_DIR "/tmp"
#define CONNECT_RETRY_MS 50
#define NS_PER_MS 1000000L
#define NS_PER_US 1000L
#define US_PER_S 1000000ULL
#define SPINS_PER_CLOCK_READ 20000

int demo_set_priority(int priority)
{
    struct sched_param param = {.sched_priority = priority};
    int err = pthread_setschedparam(pthread_self(), SCHED_FIFO, &param);
    if (err != 0) {
        errno = err;
        return -1;
    }
    return 0;
}

int demo_pin_to_cpu0(void)
{
    return ThreadCtl(_NTO_TCTL_RUNMASK, (void *)0x1);
}

void demo_name_thread(const char *name)
{
    pthread_setname_np(pthread_self(), name);
}

static uint64_t clock_us(clockid_t clock)
{
    struct timespec now;
    clock_gettime(clock, &now);
    return (uint64_t)now.tv_sec * US_PER_S + (uint64_t)(now.tv_nsec / NS_PER_US);
}

uint64_t demo_now_us(void)
{
    return clock_us(CLOCK_MONOTONIC);
}

void demo_burn_ms(unsigned milliseconds)
{
    uint64_t end = clock_us(CLOCK_THREAD_CPUTIME_ID) + (uint64_t)milliseconds * 1000;
    volatile unsigned long spin = 0;
    do {
        /* Reading the clock is a kernel call. Doing it on every pass would
         * fill a Trace with nothing else, so spin between readings. */
        for (unsigned i = 0; i < SPINS_PER_CLOCK_READ; i++) {
            spin++;
        }
    } while (clock_us(CLOCK_THREAD_CPUTIME_ID) < end);
}

void demo_sleep_ms(unsigned milliseconds)
{
    struct timespec delay = {
        .tv_sec = milliseconds / 1000,
        .tv_nsec = (long)(milliseconds % 1000) * NS_PER_MS,
    };
    while (nanosleep(&delay, &delay) == -1 && errno == EINTR) {
    }
}

static void channel_path(const char *name, char *path, size_t size)
{
    snprintf(path, size, CHANNEL_DIR "/ipcmap_demo_%s.chan", name);
}

int demo_publish_channel(const char *name, int chid)
{
    char path[128];
    char staging[160];
    channel_path(name, path, sizeof(path));
    snprintf(staging, sizeof(staging), "%s.new", path);

    FILE *file = fopen(staging, "w");
    if (file == NULL) {
        return -1;
    }
    int written = fprintf(file, "%d %d\n", (int)getpid(), chid);
    if (fclose(file) != 0 || written < 0) {
        return -1;
    }
    /* Rename so a Client never reads a half-written file. */
    return rename(staging, path);
}

int demo_connect(const char *name, unsigned timeout_ms)
{
    char path[128];
    channel_path(name, path, sizeof(path));

    for (unsigned waited = 0; waited <= timeout_ms; waited += CONNECT_RETRY_MS) {
        FILE *file = fopen(path, "r");
        if (file != NULL) {
            int pid = 0;
            int chid = 0;
            int fields = fscanf(file, "%d %d", &pid, &chid);
            fclose(file);
            if (fields == 2) {
                int coid = ConnectAttach(0, pid, chid, _NTO_SIDE_CHANNEL, 0);
                if (coid != -1) {
                    return coid;
                }
            }
        }
        demo_sleep_ms(CONNECT_RETRY_MS);
    }
    errno = ETIMEDOUT;
    return -1;
}

unsigned demo_run_seconds(int argc, char **argv)
{
    if (argc < 2) {
        return DEFAULT_RUN_SECONDS;
    }
    char *end = NULL;
    long seconds = strtol(argv[argc - 1], &end, 10);
    if (end == argv[argc - 1] || *end != '\0' || seconds < 1 || seconds > 3600) {
        return DEFAULT_RUN_SECONDS;
    }
    return (unsigned)seconds;
}

void demo_stop_after(unsigned seconds)
{
    /* SIGALRM ends the process by default, blocked threads included. */
    alarm(seconds);
}
