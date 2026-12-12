/*
 * planner: middle-priority work that uses the CPU in bursts.
 *
 * It has nothing to do with the control loop, yet when Inheritance is off
 * on the logger's channel it is what keeps the control loop waiting.
 */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/neutrino.h>

#include "common.h"

#define SOLVE_BURST_MS 30
#define REST_MS 20

static void *solve(void *arg)
{
    (void)arg;
    demo_name_thread("solve");
    demo_pin_to_cpu0();
    if (demo_set_priority(PRIO_PLANNER) == -1) {
        perror("planner: set priority");
        exit(EXIT_FAILURE);
    }
    int logger = demo_connect(CHANNEL_LOGGER, CONNECT_TIMEOUT_MS);
    if (logger == -1) {
        perror("planner: connect to logger");
        exit(EXIT_FAILURE);
    }

    for (int32_t plan = 0;; plan++) {
        demo_burn_ms(SOLVE_BURST_MS);
        demo_msg_t msg = {.type = MSG_READING, .value = plan};
        demo_reply_t reply;
        if (MsgSend(logger, &msg, sizeof(msg), &reply, sizeof(reply)) == -1) {
            perror("planner: MsgSend to logger");
            exit(EXIT_FAILURE);
        }
        demo_sleep_ms(REST_MS);
    }
    return NULL;
}

int main(int argc, char **argv)
{
    unsigned seconds = demo_run_seconds(argc, argv);
    demo_stop_after(seconds + 1);
    demo_name_thread("main");
    demo_set_priority(PRIO_BACKGROUND);

    pthread_t thread;
    int err = pthread_create(&thread, NULL, solve, NULL);
    if (err != 0) {
        fprintf(stderr, "planner: pthread_create failed (%d)\n", err);
        return EXIT_FAILURE;
    }
    demo_sleep_ms(seconds * 1000);
    printf("planner: done\n");
    return EXIT_SUCCESS;
}
