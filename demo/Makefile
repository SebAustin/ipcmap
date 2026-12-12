# Builds the Demo Workload for QNX 8.0 with the QNX toolchain.
#
#   source ~/qnx800/qnxsdp-env.sh
#   make                  # x86_64 Target
#   make ARCH=aarch64le   # ARM Target

ARCH ?= x86_64
CC = qcc -Vgcc_nto$(ARCH)
CFLAGS = -std=gnu11 -Wall -Wextra -Werror -O2
OUT = build/$(ARCH)

PROGRAMS = control_loop logger planner gripper_srv safety_srv
TARGETS = $(addprefix $(OUT)/,$(PROGRAMS))

.PHONY: all clean
all: $(TARGETS)

$(OUT):
	mkdir -p $@

$(OUT)/common.o: common.c common.h | $(OUT)
	$(CC) $(CFLAGS) -c $< -o $@

$(OUT)/control_loop $(OUT)/logger $(OUT)/planner: $(OUT)/%: %.c $(OUT)/common.o common.h
	$(CC) $(CFLAGS) $< $(OUT)/common.o -o $@

$(OUT)/gripper_srv: ring_server.c $(OUT)/common.o common.h
	$(CC) $(CFLAGS) -DROLE_GRIPPER $< $(OUT)/common.o -o $@

$(OUT)/safety_srv: ring_server.c $(OUT)/common.o common.h
	$(CC) $(CFLAGS) -DROLE_SAFETY $< $(OUT)/common.o -o $@

clean:
	rm -rf build
