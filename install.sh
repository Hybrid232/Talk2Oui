#!/usr/bin/env bash
# Installs Talk2Oui on Linux.
#   sudo bash install.sh            -> adds the talk2oui and talk2oui-server commands
#   sudo bash install.sh --service  -> also runs the server in the background at startup
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run with sudo: sudo bash install.sh"
    exit 1
fi

if ! command -v python3 > /dev/null; then
    echo "python3 is not installed. Install it with: sudo apt install python3"
    exit 1
fi

SOURCE_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="/opt/talk2oui"

# Copy the program files
mkdir -p "$INSTALL_DIR"
install -m 755 "$SOURCE_DIR/chat_server.py" "$SOURCE_DIR/test_client.py" "$INSTALL_DIR/"

# Create the two commands
cat > /usr/local/bin/talk2oui << 'EOF'
#!/bin/sh
exec python3 /opt/talk2oui/test_client.py "$@"
EOF
cat > /usr/local/bin/talk2oui-server << 'EOF'
#!/bin/sh
exec python3 -u /opt/talk2oui/chat_server.py "$@"
EOF
chmod 755 /usr/local/bin/talk2oui /usr/local/bin/talk2oui-server

# Add Talk2Oui to the app menu
install -m 644 "$SOURCE_DIR/linux/talk2oui.desktop" /usr/share/applications/talk2oui.desktop

# Open the chat port and the server-discovery port if the Ubuntu firewall is turned on
if command -v ufw > /dev/null && ufw status | grep -q "Status: active"; then
    ufw allow 5000/tcp
    ufw allow 5001/udp
fi

# Optional: run the server as a background service
if [ "$1" = "--service" ]; then
    install -m 644 "$SOURCE_DIR/linux/talk2oui.service" /etc/systemd/system/talk2oui.service
    systemctl daemon-reload
    systemctl enable --now talk2oui
    echo "Server is running in the background. Check it with: systemctl status talk2oui"
fi

echo "Talk2Oui installed."
echo "  Start a server:  talk2oui-server"
echo "  Join a chat:     talk2oui <server address>"
