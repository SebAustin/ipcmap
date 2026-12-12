/*
 * control_loop: the robot arm's real-time loop.
 *
 * The sampler thread runs at the highest priority in the Demo Workload.
 * Every period it sends a reading to the logger and must get its reply
 * within a deadline. The main thread, at low priority, asks the gripper
 * to move from time to time.
 */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>

#include "common.h"

#define SAMPLE_PERIOD_MS 10
#define SAMPLE_DEADLINE_US 5000
#define GRIP_PERIOD_MS 100

static unsigned run_seconds;

static void *sampler(void *arg)
{
    (void)arg;
    demo_name_thread("sampler");
    demo_pin_to_cpu0();
    if (demo_set_priority(PRIO_SAMPLER) == -1) {
        perror("control_loop: set priority");
        exit(EXIT_FAILURE);
    }
    int logger = demo_connect(CHANNEL_LOGGER, CONNECT_TIMEOUT_MS);
    if (logger == -1) {
        perror("control_loop: connect to logger");
        exit(EXIT_FAILURE);
    }

    uint64_t end = demo_now_us() + (uint64_t)run_seconds * 1000000;
    unsigned cycles = 0;
    unsigned misses = 0;
    uint64_t worst_us = 0;

    while (demo_now_us() < end) {
        demo_msg_t msg = {.type = MSG_READING, .value = (int32_t)cycles};
        demo_reply_t reply;
        uint64_t sent = demo_now_us();
        if (MsgSend(logger, &msg, sizeof(msg), &reply, sizeof(reply)) == -1) {
            perror("control_loop: MsgSend to logger");
            exit(EXIT_FAILURE);
        }
        uint64_t took = demo_now_us() - sent;
        cycles++;
        if (took > SAMPLE_DEADLINE_US) {
            misses++;
        }
        if (took > worst_us) {
            worst_us = took;
        }
        demo_sleep_ms(SAMPLE_PERIOD_MS);
    }

    printf("control_loop: %u cycles, %u missed the %u us deadline, worst %llu us\n",
           cycles, misses, SAMPLE_DEADLINE_US, (unsigned long long)worst_us);
    fflush(stdout);
    /* The main thread may be blocked on the gripper for good: end here. */
    exit(EXIT_SUCCESS);
    return NULL;
}

static int wants_gripper(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--grip") == 0) {
            return 1;
        }
    }
    return 0;
}

int main(int argc, char **argv)
{
    run_seconds = demo_run_seconds(argc, argv);
    demo_stop_after(run_seconds + 2);
    demo_name_thread("main");
    demo_pin_to_cpu0();
    demo_set_priority(PRIO_BACKGROUND);

    pthread_t thread;
    int err = pthread_create(&thread, NULL, sampler, NULL);
    if (err != 0) {
        fprintf(stderr, "control_loop: pthread_create failed (%d)\n", err);
        return EXIT_FAILURE;
    }
    if (!wants_gripper(argc, argv)) {
        pthread_join(thread, NULL);
        return EXIT_SUCCESS;
    }

    int gripper = demo_connect(CHANNEL_GRIPPER, CONNECT_TIMEOUT_MS);
    if (gripper == -1) {
        perror("control_loop: connect to gripper_srv");
        return EXIT_FAILURE;
    }
    for (int32_t move = 0;; move++) {
        demo_msg_t msg = {.type = MSG_GRIP, .value = move};
        demo_reply_t reply;
        /* Once the Blocked Cycle forms, this send never returns. */
        if (MsgSend(gripper, &msg, sizeof(msg), &reply, sizeof(reply)) == -1) {
            perror("control_loop: MsgSend to gripper_srv");
            return EXIT_FAILURE;
        }
        demo_sleep_ms(GRIP_PERIOD_MS);
    }
}
