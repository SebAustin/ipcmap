/*
 * logger: a low-priority Server that records readings.
 *
 * With --no-inherit its channel is created with _NTO_CHF_FIXED_PRIORITY,
 * which turns Inheritance off: the receiving thread stays at its own low
 * priority while it serves a high-priority Client. That is what lets the
 * planner run in between and cause the Inversion.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/neutrino.h>

#include "common.h"

#define WRITE_COST_MS 2

static int inheritance_is_off(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--no-inherit") == 0) {
            return 1;
        }
    }
    return 0;
}

int main(int argc, char **argv)
{
    int no_inherit = inheritance_is_off(argc, argv);
    demo_stop_after(demo_run_seconds(argc, argv) + 1);
    demo_name_thread("receive");
    demo_pin_to_cpu0();

    int chid = ChannelCreate(no_inherit ? _NTO_CHF_FIXED_PRIORITY : 0);
    if (chid == -1) {
        perror("logger: ChannelCreate");
        return EXIT_FAILURE;
    }
    if (demo_set_priority(PRIO_LOGGER) == -1) {
        perror("logger: set priority");
        return EXIT_FAILURE;
    }
    if (demo_publish_channel(CHANNEL_LOGGER, chid) == -1) {
        perror("logger: publish channel");
        return EXIT_FAILURE;
    }
    printf("logger: ready, Inheritance %s\n", no_inherit ? "off" : "on");
    fflush(stdout);

    for (;;) {
        demo_msg_t msg;
        rcvid_t rcvid = MsgReceive(chid, &msg, sizeof(msg), NULL);
        if (rcvid == -1) {
            perror("logger: MsgReceive");
            return EXIT_FAILURE;
        }
        if (rcvid == 0) {
            continue; /* a pulse: nothing to reply to */
        }
        demo_burn_ms(WRITE_COST_MS); /* stands in for writing the reading */
        demo_reply_t reply = {.status = 0};
        MsgReply(rcvid, 0, &reply, sizeof(reply));
    }
}
