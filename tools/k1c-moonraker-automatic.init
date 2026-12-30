#!/bin/sh
# Start the separately installed Moonraker offer service on supported K1C firmware.

case "$1" in
    start|stop|status)
        exec /usr/bin/python3.8 -I -B /usr/data/k1c-moonraker-tool/v0.2.1/tools/automatic_offer_service.py "$1"
        ;;
    *)
        echo 'Usage: k1c-moonraker-automatic start|stop|status' >&2
        exit 2
        ;;
esac
