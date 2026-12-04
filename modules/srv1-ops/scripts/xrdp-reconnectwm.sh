#!/bin/sh
# xrdp-reconnectwm.sh - Auto-cura de reconnect XRDP para ATIUS-SRV-1
# Restaura decorators do Openbox e recarrega a barra do LXPanel sem perder janelas abertas

export DISPLAY="${DISPLAY:-:1}"

# Auto-cura do Openbox (restaura bordas, títulos e atalhos de teclado)
if pgrep -x openbox >/dev/null 2>&1; then
    openbox --restart >/dev/null 2>&1 &
fi

# Auto-cura do LXPanel (restaura plugins, relógio, menu e taskbar)
if pgrep -x lxpanel >/dev/null 2>&1; then
    lxpanelctl restart >/dev/null 2>&1 &
fi

exit 0
