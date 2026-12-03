#!/usr/bin/env python3
import socket
import threading

SERVER_IP = "127.0.0.1"
SERVER_PORT = 5000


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
    connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connection.connect((SERVER_IP, SERVER_PORT))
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
