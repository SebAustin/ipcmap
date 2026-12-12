/*
 * gripper_srv and safety_srv: two Servers that call each other.
 *
 * Built twice from this one file, with -DROLE_GRIPPER or -DROLE_SAFETY.
 *
 *   gripper_srv  handles MSG_GRIP by asking safety_srv whether the move
 *                is safe (MSG_CHECK) before it replies.
 *   safety_srv   handles MSG_CHECK. On one chosen request it first asks
 *                gripper_srv for its position (MSG_POSITION).
 *
 * Each has a single receiving thread. When safety_srv sends MSG_POSITION,
 * gripper_srv's only thread is still waiting for the reply to MSG_CHECK,
 * so neither can ever answer the other: a Blocked Cycle.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>

#include "common.h"

#if defined(ROLE_GRIPPER)
#define SELF_NAME CHANNEL_GRIPPER
#define PEER_NAME CHANNEL_SAFETY
#elif defined(ROLE_SAFETY)
#define SELF_NAME CHANNEL_SAFETY
#define PEER_NAME CHANNEL_GRIPPER
#else
#error "build with -DROLE_GRIPPER or -DROLE_SAFETY"
#endif

#define WORK_COST_MS 1

static int peer = -1;

static int ask_peer(uint16_t type)
{
    if (peer == -1) {
        peer = demo_connect(PEER_NAME, CONNECT_TIMEOUT_MS);
        if (peer == -1) {
            perror(SELF_NAME ": connect to " PEER_NAME);
            return -1;
        }
    }
    demo_msg_t msg = {.type = type, .value = 0};
    demo_reply_t reply;
    if (MsgSend(peer, &msg, sizeof(msg), &reply, sizeof(reply)) == -1) {
        perror(SELF_NAME ": MsgSend to " PEER_NAME);
        return -1;
    }
    return reply.status;
}

/* Which MSG_CHECK request closes the ring; 0 means never. */
static long cycle_after(int argc, char **argv)
{
    for (int i = 1; i + 1 < argc; i++) {
        if (strcmp(argv[i], "--cycle-after") == 0) {
            long count = strtol(argv[i + 1], NULL, 10);
            return count > 0 ? count : 0;
        }
    }
    return 0;
}

static int handle(const demo_msg_t *msg, long close_ring_on, long *checks)
{
#if defined(ROLE_GRIPPER)
    (void)close_ring_on;
    (void)checks;
    if (msg->type == MSG_GRIP) {
        return ask_peer(MSG_CHECK);
    }
    return 0; /* MSG_POSITION: report where the gripper is */
#else
    if (msg->type == MSG_CHECK) {
        (*checks)++;
        if (close_ring_on != 0 && *checks == close_ring_on) {
            printf(SELF_NAME ": asking " PEER_NAME " for its position\n");
            fflush(stdout);
            return ask_peer(MSG_POSITION);
        }
    }
    return 0;
#endif
}

int main(int argc, char **argv)
{
    long close_ring_on = cycle_after(argc, argv);
    long checks = 0;
    demo_stop_after(demo_run_seconds(argc, argv) + 1);
    demo_name_thread("receive");
    demo_pin_to_cpu0();

    int chid = ChannelCreate(0);
    if (chid == -1) {
        perror(SELF_NAME ": ChannelCreate");
        return EXIT_FAILURE;
    }
    if (demo_set_priority(PRIO_RING_SERVER) == -1) {
        perror(SELF_NAME ": set priority");
        return EXIT_FAILURE;
    }
    if (demo_publish_channel(SELF_NAME, chid) == -1) {
        perror(SELF_NAME ": publish channel");
        return EXIT_FAILURE;
    }
    printf(SELF_NAME ": ready\n");
    fflush(stdout);

    for (;;) {
        demo_msg_t msg;
        rcvid_t rcvid = MsgReceive(chid, &msg, sizeof(msg), NULL);
        if (rcvid == -1) {
            perror(SELF_NAME ": MsgReceive");
            return EXIT_FAILURE;
        }
        if (rcvid == 0) {
            continue;
        }
        demo_burn_ms(WORK_COST_MS);
        demo_reply_t reply = {.status = handle(&msg, close_ring_on, &checks)};
        MsgReply(rcvid, 0, &reply, sizeof(reply));
    }
}
