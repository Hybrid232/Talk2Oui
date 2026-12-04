#!/usr/bin/env python3
import socket
import threading
import re
import time

HOST = "0.0.0.0"
PORT = 5000

# A client broadcasts this on the local network to find the server,
# so people don't have to type the server's IP address by hand.
DISCOVERY_PORT = 5001
DISCOVERY_REQUEST = b"TALK2OUI_DISCOVER"

# How many past chat messages a newly joined user gets shown
MAX_HISTORY = 20

# Stores each connected socket and its username
clients = {}
# Prevents multiple threads from changing clients at the same time
clients_lock = threading.Lock()

# Keeps the most recent chat messages so new users can see what they missed
message_history = []
# Prevents multiple threads from changing message_history at the same time
history_lock = threading.Lock()


def send_line(connection, message):
    """Send one complete message to a client."""
    connection.sendall((message + "\n").encode("utf-8"))


def broadcast(message, exclude=None):
    """Send a message to every connected client."""
    with clients_lock:
        connected_clients = list(clients.keys())
    for connection in connected_clients:
        if connection != exclude:
            try:
                send_line(connection, message)
            except OSError:
                remove_client(connection)


def record_history(username, text):
    """Remember a chat message so new users can see it when they join."""
    # Saved in UTC so every client can convert it to its own time zone
    entry = (time.strftime("%H:%M", time.gmtime()), username, text)
    with history_lock:
        message_history.append(entry)
        del message_history[:-MAX_HISTORY]


def send_history(connection):
    """Send a newly joined user the chat messages they missed."""
    with history_lock:
        history_to_send = list(message_history)
    if not history_to_send:
        return
    send_line(connection, f"NOTICE|-- last {len(history_to_send)} message(s) --")
    for timestamp, username, text in history_to_send:
        send_line(connection, f"HISTORY|{timestamp}|{username}|{text}")


def valid_username(username):
    """Check that a username is safe and properly formatted."""
    return bool(re.fullmatch(r"[A-Za-z0-9_]{3,20}", username))


def remove_client(connection):
    """Remove a disconnected user from the client list."""
    with clients_lock:
        username = clients.pop(connection, None)
    try:
        connection.close()
    except OSError:
        pass
    if username:
        broadcast(f"NOTICE|{username} left the chat room")
        print(f"{username} left the chat room")


def handle_client(connection, address):
    """Handle username sign-in and messages for one client."""
    username = None
    try:
        send_line(connection, "WELCOME|Enter your username:")
        username = connection.recv(1024).decode("utf-8").strip()

        if not valid_username(username):
            send_line(
                connection,
                "ERROR|Username must be 3-20 characters and use only letters, numbers, or underscores."
            )
            connection.close()
            return

        # Check for duplicate usernames
        with clients_lock:
            usernames_in_use = set(clients.values())
            if username in usernames_in_use:
                send_line(connection, "ERROR|That username is already taken.")
                connection.close()
                return
            # Store this connected user
            clients[connection] = username

        send_line(connection, f"SUCCESS|You joined as {username}")
        send_history(connection)
        broadcast(f"NOTICE|{username} joined the chat room", exclude=connection)
        print(f"{username} connected from {address}")

        # Receive messages continuously
        while True:
            data = connection.recv(1024)
            if not data:
                break
            message = data.decode("utf-8").strip()
            if not message:
                continue
            # Leave the chat normally
            if message == "/quit":
                break
            # Broadcast a normal message to everyone, and remember it
            # so the next person who joins can see it too
            broadcast(f"MESSAGE|{username}|{message}")
            record_history(username, message)
    except (ConnectionResetError, BrokenPipeError, OSError):
        pass
    finally:
        remove_client(connection)


def local_ip():
    """Find this computer's address on the local network."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Picks the network card used to reach the internet; no data is sent
        probe.connect(("8.8.8.8", 80))
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def run_discovery_responder():
    """Answer clients broadcasting for the server's address, so they
    can connect without being told the IP address ahead of time."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", DISCOVERY_PORT))
    while True:
        try:
            data, sender_address = listener.recvfrom(1024)
        except OSError:
            break
        if data == DISCOVERY_REQUEST:
            reply = f"TALK2OUI_HERE|{socket.gethostname()}|{PORT}"
            listener.sendto(reply.encode("utf-8"), sender_address)


def start_server():
    """Start the chat server and accept multiple users."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Allows the server to restart quickly after being stopped
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print(f"Chat server listening on {HOST}:{PORT}")
    print(f"Other computers can join with server address {local_ip()}")
    threading.Thread(target=run_discovery_responder, daemon=True).start()
    try:
        while True:
            connection, address = server.accept()
            client_thread = threading.Thread(
                target=handle_client,
                args=(connection, address),
                daemon=True
            )
            client_thread.start()
    except KeyboardInterrupt:
        print("\nServer shutting down.")
    finally:
        with clients_lock:
            for connection in clients:
                connection.close()
        server.close()


if __name__ == "__main__":
    start_server()
