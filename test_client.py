#!/usr/bin/env python3
import socket
import sys
import threading

# Used when no server address is given (the server is on this computer)
DEFAULT_SERVER_IP = "127.0.0.1"
SERVER_PORT = 5000


def get_server_ip():
    """Use the server address from the command line, or ask for one."""
    if len(sys.argv) > 1:
        return sys.argv[1]
    answer = input(f"Server address [{DEFAULT_SERVER_IP}]: ").strip()
    return answer or DEFAULT_SERVER_IP


def receive_messages(connection):
    """Display messages received from the server."""
    while True:
        try:
            data = connection.recv(1024)
            if not data:
                print("Disconnected from the server.")
                break
            print(data.decode("utf-8").strip())
        except OSError:
            break


def start_client():
    server_ip = get_server_ip()
    try:
        # Give up after 5 seconds instead of hanging on a wrong address
        connection = socket.create_connection((server_ip, SERVER_PORT), timeout=5)
        connection.settimeout(None)
    except OSError as error:
        print(f"Could not connect to {server_ip}:{SERVER_PORT} ({error})")
        print("Check that the server is running and the address is correct.")
        sys.exit(1)
    welcome_message = connection.recv(1024).decode("utf-8")
    print(welcome_message.strip())
    username = input("Username: ")
    connection.sendall((username + "\n").encode("utf-8"))

    receiver = threading.Thread(
        target=receive_messages,
        args=(connection,),
        daemon=True
    )
    receiver.start()

    while True:
        message = input()
        connection.sendall((message + "\n").encode("utf-8"))
        if message == "/quit":
            break
    connection.close()


if __name__ == "__main__":
    start_client()
