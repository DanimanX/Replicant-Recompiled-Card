#!/bin/sh
# RR_TITLE: Hello Recompiled (Template)
# RR_GENRE: Demo / Template
# RR_DESC: Example PortMaster-style .sh launcher for ARM64 recompiled games on RR Card.

controlfolder="${RR_PORTS_DIR:-/ports}"
[ -f "$controlfolder/control.txt" ] && . "$controlfolder/control.txt"

GAMEDIR="$controlfolder/hellorecomp"
cd "$GAMEDIR" || exit 1

# Example: launch your native ARM64 recompiled binary (SDL2/GLES/Vulkan on Mali-G52)
# exec ./game_arm64 --width 640 --height 480
echo "RR Card template port running from $GAMEDIR (Pocket controller ready via uinput)"
sleep 2
