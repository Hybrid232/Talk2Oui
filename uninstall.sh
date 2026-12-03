#!/usr/bin/env bash
# Removes everything install.sh added.
#   sudo bash uninstall.sh

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run with sudo: sudo bash uninstall.sh"
    exit 1
fi

# Stop and remove the background service, if it was installed
if [ -f /etc/systemd/system/talk2oui.service ]; then
    systemctl disable --now talk2oui
    rm -f /etc/systemd/system/talk2oui.service
    systemctl daemon-reload
fi

rm -f /usr/local/bin/talk2oui /usr/local/bin/talk2oui-server
rm -f /usr/share/applications/talk2oui.desktop
rm -rf /opt/talk2oui

echo "Talk2Oui removed."
