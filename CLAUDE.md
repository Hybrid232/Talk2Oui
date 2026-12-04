# Linux Chat Room — Claude Code Project Prompt

Dec 3, 2026 · @Emmitt

## Project brief

You are helping a 6-person student team build a **terminal chat room for Linux**: one server program and one client program. Several users run the client, connect to the server, and chat in real time. It is a class final project with a 5–7 minute team presentation.

**How to use this doc:** paste it into Claude Code at the start of a session, or save it in the repo as `CLAUDE.md`. Each team member adds their research section. Treat everything here as the team's agreed plan. If a request conflicts with this doc, point out the conflict before writing code.

**Repo:** [github.com/Hybrid232/Talk2Oui](https://github.com/Hybrid232/Talk2Oui) (managed by Role 1).

**Team roles**

| # | Role | Owns |
| --- | --- | --- |
| 1 | Project lead and integration (Emmitt) | Repo, shared message format, merging, check-ins |
| 2 | Server: connections (Ava) | Listening socket, accepting many users, disconnects |
| 3 | Server: message routing (Ava) | Usernames, broadcast, join and leave notices |
| 4 | Client app | Terminal client that sends and receives at the same time |
| 5 | Commands and features (Ava) | Slash commands (see Commands) |
| 6 | Testing and docs | Test plan, multi-user tests, README |

## Tech stack and working rules

**Stack (as used in the Role 3 code; team to confirm):**

- Python 3, standard library only: `socket`, `threading`, `re`
- TCP sockets, one thread per connected client
- Server listens on `0.0.0.0`, port `5000`
- Runs on Linux in a terminal; no GUI

**Rules for Claude Code:**

1. Keep the message format in *Architecture and message protocol* exactly as written. If a change is needed, say so and update this doc in the same change.
2. Stay within the role being worked on. Don't rewrite another role's code unless asked.
3. Prefer simple, readable code a student can explain in a 1-minute presentation. Add short docstrings like the existing code.
4. Don't add third-party packages without asking.
5. After a change, list how to test it with the three-terminal test in Role 3.

## Architecture and message protocol

Every message goes from one client to the server, and the server sends it on to the other clients. Clients never talk to each other directly.

```text
Ava's client
     |  "Hello everyone!"
     v
Chat server  (looks up Ava's username, adds it to the message)
     |  MESSAGE|Ava|Hello everyone!
     v
Jordan's client and Taylor's client
```

**Format:** UTF-8 text, one message per line, ending in `\n`. Fields are separated by `|`.

**Client to server:** plain text lines. The first line is the username. After that, a line starting with `/` is a command; anything else is a chat message.

**Server to client:**

| Type | Format | When it's sent |
| --- | --- | --- |
| WELCOME | `WELCOME\|Enter your username:` | Right after a client connects |
| ERROR | `ERROR\|<reason>` | Bad or duplicate username (the connection then closes) |
| SUCCESS | `SUCCESS\|You joined as <username>` | Username accepted |
| NOTICE | `NOTICE\|<username> joined the chat room` / `NOTICE\|<username> left the chat room` | Someone joins or leaves |
| MESSAGE | `MESSAGE\|<username>\|<text>` | A regular chat message, sent to everyone |
| HISTORY | `HISTORY\|<HH:MM>\|<username>\|<text>` | Sent only to a client right after it joins, once per saved message, so it can see what was said before it connected. `<HH:MM>` is always UTC; the client converts it to its own local time (clarified Dec 4, 2026, after an EC2 server in UTC showed history 7 hours off from live messages) |

**Username rule:** 3–20 characters, letters, numbers and underscores only (`[A-Za-z0-9_]{3,20}`), and not already in use.

**Chat history on join (added Dec 3, 2026):** `chat_server.py` keeps the last `MAX_HISTORY` (20) chat messages in memory (`message_history`), added to right after each one is broadcast. Right after a client's username is accepted (`SUCCESS`, before the join `NOTICE` goes out to everyone else), the server sends that client a `NOTICE|-- last N message(s) --` line followed by one `HISTORY` line per saved message, oldest first. History is in-memory only — it resets when the server restarts, and a brand-new server with nothing said yet sends no history lines at all.

**Server discovery (added Dec 3, 2026):** this is a separate helper step, not part of the TCP chat protocol above, and doesn't change it. Before asking the user for a server address, `test_client.py` broadcasts the text `TALK2OUI_DISCOVER` over UDP to `255.255.255.255:5001`. `chat_server.py` listens for that on UDP port 5001 (started as a background thread in `start_server()`) and replies directly to the sender with `TALK2OUI_HERE|<hostname>|<tcp port>`. If exactly one server answers within 1.5 seconds, the client connects to it with no typing needed; if several answer, the client lists them and asks which one; if none answer (different subnet, firewall, etc.), the client falls back to asking for an address like before. `install.sh` opens UDP port 5001 in `ufw` alongside TCP port 5000.

## Role 3: Message routing (Ava)

Status: working first version of the server and a test client. `/list` and `/msg <user>` are left for Role 5.

### Requirements

- [ ] Create and validate usernames when users connect
- [ ] Prevent two users from using the same username
- [ ] Store the usernames of currently connected users
- [ ] Broadcast regular messages to everyone in the chat room
- [ ] Send "user joined" notices when someone enters
- [ ] Send "user left" notices when someone disconnects or uses `/quit`
- [ ] Test message routing with at least three users
- [ ] Explain in the presentation how one message travels from a client to the server and then to the other clients

### chat\_server.py

```python
#!/usr/bin/env python3
import socket
import threading
import re

HOST = "0.0.0.0"
PORT = 5000

# Stores each connected socket and its username
clients = {}
# Prevents multiple threads from changing clients at the same time
clients_lock = threading.Lock()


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
            # Broadcast a normal message to everyone
            broadcast(f"MESSAGE|{username}|{message}")
    except (ConnectionResetError, BrokenPipeError, OSError):
        pass
    finally:
        remove_client(connection)


def start_server():
    """Start the chat server and accept multiple users."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Allows the server to restart quickly after being stopped
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    print(f"Chat server listening on {HOST}:{PORT}")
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
```

### test\_client.py

A simple client for testing the server from three terminal windows.

```python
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
```

### Three-user test

1. Terminal 1: `python3 chat_server.py`
2. Terminals 2–4: `python3 test_client.py`, with usernames Ava, Jordan and Taylor.
3. Check each case:

| Do this | Expect this |
| --- | --- |
| Send a message from Ava | Jordan and Taylor receive it |
| Connect another user named Ava | Server rejects the duplicate username |
| Type `/quit` as Jordan | Ava and Taylor see that Jordan left |
| Close a client without `/quit` | Server still sends a leave notice |
| Run `python3 test_client.py` with no arguments while the server is running | Client finds the server automatically and connects with no IP typed |
| Run two servers on the same network, then `python3 test_client.py` with no arguments | Client lists both servers and asks which one to join |
| Run `python3 test_client.py` with no server reachable | Client says none was found and asks for an address, as before |
| Connect, send and receive a few messages | Each message shows a timestamp and a username colored consistently; notices and errors are styled too |
| Connect with a username that's already taken | Client prints the `ERROR` line and exits immediately instead of waiting on the next line typed |
| Ava and Jordan chat a bit, then Taylor connects | Taylor sees "-- last N message(s) --" followed by Ava and Jordan's recent messages, each with its original timestamp, before any new live messages |
| Restart the server, then connect a client | No history is shown — it's cleared on restart |

### Presentation explanation

When Ava types a message, her client sends it through a socket to the chat server. The server identifies Ava by looking up her stored username, adds her name to the message, and broadcasts it to every other connected client. The same routing process is used for join notices, leave notices, and regular chat messages. The server also checks usernames before adding users to prevent duplicates.

### Known issues to fix later (not yet changed in the code above)

1. **Message framing.** `recv(1024)` can return half a line or several lines at once, because TCP doesn't keep message boundaries. **Fixed client-side** (Dec 3, 2026): `test_client.py` now reads with `connection.makefile()` instead of raw `recv`. Still open server-side: `chat_server.py` still reads the username line with raw `recv(1024)`, which matters most right at sign-in.
2. **Overlapping sends.** Two threads can call `sendall` on the same socket at once and mix their bytes. A small lock per connection fixes it.
3. **`|` inside messages.** A chat message can contain `|`. Clients should split `MESSAGE` lines with `split("|", 2)`.
4. ~~**Rejected test client.** If the server rejects the username, `test_client.py` keeps waiting for input. It should exit when it receives `ERROR`.~~ **Fixed** (Dec 3, 2026): the client now exits as soon as it reads an `ERROR` line, instead of waiting on the next `input()`.

## Commands

Ava (Role 5) proposed 27 commands. The descriptions are as submitted. The build notes say what each command needs from the current code and flag anything unclear. The team still has to decide what's in scope (see Open questions). Claude Code: don't build a command marked *unclear* until the team settles it.

| Command | What it does (as submitted) | Build note |
| --- | --- | --- |
| `/help` | Displays a list of available chat commands and what they do. | Ready to build |
| `/list` | Requests a list of active chat rooms. | Needs multiple rooms; the server has one room today |
| `/msg <user>` | Sends a private message to a specific user that only they can see. | Look up the user in `clients`; ready to build |
| `/quit` | Disconnects you from the chat room or server. | Done in Role 3 code |
| `/history` | Shows chat history over the past week. | Needs messages saved to a file with timestamps |
| `/search <user>` | Display what a certain user has sent over the past week. | Needs saved history. *Unclear:* same name as keyword search |
| `/search <keyword>` | Control F. | Needs saved history. *Unclear:* same name as user search |
| `/group` | Creates a temporary group chat. | Needs multiple rooms |
| `/hide` | Hides a message you don't want to see. | *Unclear:* how a user picks which message (message IDs?) |
| `/zout` & `/zin` | Zoom out and zoom in. | *Unclear:* text size is set by the terminal app, not by our program |
| `/archive` | Archive the current chat. | *Unclear:* what archiving does here |
| `/chat` | Choose a chat without a project before starting a new chat. | *Unclear:* projects aren't part of this app |
| `/cloud` | Run the chat in the cloud when available. | *Unclear:* no cloud part in the plan |
| `/available` | Sets your status to Available. | Needs a status stored per user |
| `/away` | Sets your status to Away. | Needs a status stored per user |
| `/busy` | Sets your status to Busy. | Needs a status stored per user |
| `/brb` | Sets your status to Be right back. | Needs a status stored per user |
| `/dnd` | Sets your status to Do not disturb. | Needs a status stored per user |
| `/offline` | Sets your status to Appear offline. | Needs status; hide the user from `/people` |
| `/set` | Sets your status to automatically update based on your calendar and activity. | *Unclear:* the app has no calendar |
| `/goto` | Jumps directly to a specific team, channel, or chat. | Needs multiple rooms; teams aren't in the plan |
| `/mute` | Silences notifications for the current chat. | *Unclear:* the terminal client has no notifications yet |
| `/unmute` | Turns notifications back on for a muted chat. | Same as `/mute` |
| `/people` | Shows the list of people currently in the chat. | Read usernames from `clients`; ready to build |
| `/record` | Starts recording the current meeting. | *Unclear:* the app has no meetings or audio |
| `/set_msg` | Lets you pick a specific date and time to send your message. | Needs a server-side timer and a date format |

## Project pitch: Why Linux? Why us?

This is presentation context only; it doesn't change the code. These are the team's points as submitted:

- Slack, Discord and Zoom are, in the team's words, "GARBAGE". Their premium plans are overpriced, and their apps are full of fluff.
- Linux is a streamlined, very fast way to communicate, and it doesn't crash. It keeps bugs and glitches to a minimum.
- It's available to anyone running a Linux OS, and the download is small.
- Premium costs one dollar.
- We have more commands.

## Other roles

Each teammate adds their research here using the same layout as Role 3: Requirements, Code, How to test, Presentation explanation, Known issues.

### Role 1: Project lead and integration (Emmitt)

Responsibilities: sets up the GitHub repo, writes the shared message format, merges everyone's work, and runs the check-ins.

**Repo:** [Hybrid232/Talk2Oui](https://github.com/Hybrid232/Talk2Oui). It was still empty on Dec 3, 2026.

```bash
git clone https://github.com/Hybrid232/Talk2Oui.git
cd Talk2Oui
```

**Workflow**

1. Each role works on its own branch (for example `routing`, `commands`, `client`).
2. When a piece works, the owner opens a pull request.
3. Role 1 reviews it and merges it into `main`.

**Shared message format:** the format in *Architecture and message protocol* is the team's shared format. Role 1 approves any change to it, and the change gets added to this doc at the same time.

**Linux install and multi-computer use (added Dec 3, 2026)**

The message format did not change. What was added:

- `test_client.py` takes the server address as an argument (`python3 test_client.py 192.168.1.20`), or asks for it, defaulting to `127.0.0.1`. A wrong address fails after 5 seconds with a clear message.
- `chat_server.py` prints its network address at startup so others know what to connect to (`local_ip()`).
- `install.sh` / `uninstall.sh`: installs to `/opt/talk2oui`, adds the `talk2oui` and `talk2oui-server` commands, an app-menu launcher (`linux/talk2oui.desktop`), and opens port 5000 if `ufw` is on. `--service` also installs `linux/talk2oui.service` (systemd) so the server runs in the background.
- `.gitattributes` keeps Linux line endings for scripts committed from Windows.
- If the team picks Role 4's `client.py` as the final client, point the `talk2oui` command in `install.sh` at it and give it the same server-address argument.

**Check-ins:** two a week, 10–15 minutes. Each person answers: What did I finish? What's next? Am I stuck?

**Setup tasks**

- [ ] Add all five teammates as collaborators on the repo
- [ ] First commit: this doc as `CLAUDE.md`, plus Ava's `chat_server.py` and `test_client.py`
- [ ] Ask each teammate to work on their own branch

### Role 2: Server connections (Ava)

Role 2 creates the server and lets several clients connect at the same time. It opens a network port, waits for incoming connections, accepts each client, and hands each connection to its own thread, so users don't wait on one another. Role 2 manages the connections; Role 3 manages usernames, messages, and join and leave notices.

**Requirements**

- [ ] Create the server socket
- [ ] Assign the server an IP address and port
- [ ] Listen for incoming clients
- [ ] Accept multiple users
- [ ] Start a separate thread for each client
- [ ] Pass each client connection to the message-routing code
- [ ] Detect when a client disconnects
- [ ] Close connections safely
- [ ] Prevent the server from crashing when one user leaves

**server\_connections.py**

```python
#!/usr/bin/env python3
import socket
import threading

# Listen on all available network interfaces
HOST = "0.0.0.0"
# The port clients will use to connect
PORT = 5000


def handle_client(connection, address):
    """
    This function handles one connected client.
    Role 3 can add the username and message-routing code here.
    """
    print(f"Client connected from {address}")
    try:
        # Temporary test message
        connection.sendall(
            b"Connected to the Linux chat room server!\n"
        )
        # Keep the connection open while the client is connected
        while True:
            data = connection.recv(1024)
            # An empty response means the client disconnected
            if not data:
                break
            message = data.decode("utf-8").strip()
            if message == "/quit":
                break
            print(f"Message from {address}: {message}")
    except ConnectionResetError:
        print(f"Client connection was unexpectedly lost: {address}")
    except OSError as error:
        print(f"Connection error with {address}: {error}")
    finally:
        connection.close()
        print(f"Connection closed: {address}")


def start_server():
    """
    Creates the server, listens for clients, and starts a thread
    for every new connection.
    """
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Allows the server to restart quickly after being stopped
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # Assign the server's address and port
    server.bind((HOST, PORT))
    # Begin listening for incoming connections
    server.listen()
    print(f"Server is listening on port {PORT}")
    print("Waiting for clients to connect...")
    try:
        while True:
            # Wait for a new client
            connection, address = server.accept()
            print(f"Accepted connection from {address}")
            # Create a separate thread for this client
            client_thread = threading.Thread(
                target=handle_client,
                args=(connection, address),
                daemon=True
            )
            # Start handling the client
            client_thread.start()
            print("A client-handling thread has started.")
    except KeyboardInterrupt:
        print("\nServer stopped by administrator.")
    finally:
        server.close()
        print("Server socket closed.")


if __name__ == "__main__":
    start_server()
```

**What the important lines do**

| Line | What it does |
| --- | --- |
| `socket.socket(socket.AF_INET, socket.SOCK_STREAM)` | Creates a TCP socket, a reliable connection between client and server |
| `server.bind((HOST, PORT))` | Assigns the server an address and port; clients use port 5000 |
| `server.listen()` | Tells the server to wait for incoming connections |
| `connection, address = server.accept()` | Accepts one client; the server keeps waiting for more afterward |
| `threading.Thread(...)` | Creates a separate thread per client, so several users can chat at once |
| `if not data: break` | Detects that a client disconnected |
| `connection.close()` | Closes the client's connection safely |

**How Role 2 connects to Role 3:** Role 2 starts a thread with `target=handle_client` and passes `(connection, address)`. Role 3's `handle_client()` then handles sign-in, duplicate usernames, broadcasting, and join and leave notices.

```text
Server starts
     ↓
Server listens on port 5000
     ↓
Client connects
     ↓
Server accepts the connection
     ↓
A thread handles that client
     ↓
Role 3 routes usernames and messages
```

**How to test Role 2**

1. Start the server: `python3 server_connections.py`
2. In two to four other terminals, run `nc 127.0.0.1 5000`.
3. The server should show a separate connection for each terminal. Type messages, then `/quit` to disconnect.

**Presentation explanation:** My role creates the server socket, listens for incoming clients, and accepts multiple connections. Each client receives its own thread, which allows several users to connect at the same time. After a connection is accepted, my code passes it to Role 3, which handles usernames and message routing.

**Integration notes (not yet changed in the code)**

1. **Two servers, one port.** `server_connections.py` and Role 3's `chat_server.py` both define `start_server()` and `handle_client()`, and both bind port 5000. They can't run at the same time. Role 3's file already has Role 2's accept loop built in. The team needs to choose one layout: one combined `chat_server.py`, or `server_connections.py` importing `handle_client` from a Role 3 module.
2. **Logging and shutdown differ.** Role 2's version prints connection events (accepted, closed, errors). Role 3's version closes every client socket on shutdown. A merged server should keep both.
3. **Same framing issue as Role 3:** `recv(1024)` doesn't guarantee one whole line per read.

### Role 4: Client app (research received)

Role 4 builds the terminal program the user runs.

**Requirements**

- [ ] Connect to the chat server using its IP address and port
- [ ] Ask the user for a username
- [ ] Let the user type and send messages
- [ ] Receive messages from other users at the same time
- [ ] Show those incoming messages in the terminal
- [ ] Disconnect cleanly when the user quits

**client.py**

```python
import socket
import threading

SERVER_IP = "127.0.0.1"
PORT = 5000

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect((SERVER_IP, PORT))

username = input("Enter your username: ")
client.send(username.encode())

def receive_messages():
    while True:
        try:
            message = client.recv(1024).decode()
            print(message)
        except:
            print("Disconnected from server.")
            client.close()
            break

thread = threading.Thread(target=receive_messages)
thread.daemon = True
thread.start()

while True:
    message = input()

    if message == "/quit":
        client.send(message.encode())
        client.close()
        break

    client.send(message.encode())
```

**Why the thread matters:** without it, the client would have trouble receiving messages while the user is typing. One part of the program listens for incoming messages while the main part lets the user type.

**Target terminal output**

```text
Enter your username: Manish
Connected to chat room.

Sarah joined the chat.
Sarah: Hello everyone!
Manish: Hi Sarah!
John: What's up?
```

**Presentation explanation:** The client is what the user sees and uses in the Linux terminal. It connects to our chat server and allows the user to enter their username and send messages. It also receives messages from other users at the same time. I used Python sockets for the connection and a thread so the client can listen for messages while the user is typing.

**Integration notes against the server protocol (not yet changed in the code)**

1. **Raw protocol lines.** The server sends lines like `MESSAGE|Sarah|Hello everyone!`, but the client prints them as-is. To get the target output, split each line with `split("|", 2)` and format by type: `MESSAGE` as `user: text`, `NOTICE` and `SUCCESS` as plain text, `ERROR` printed and then exit.
2. **WELCOME line.** The server sends `WELCOME|Enter your username:` first. The client asks for the username without reading it, so the receive thread later prints that raw line.
3. **Endless loop on disconnect.** When the server closes, `recv` returns empty bytes instead of raising an error, so the loop prints blank lines forever. Add `if not data: break` (as in Role 3's `test_client.py`).
4. **No line endings.** Sends should end in `\n` and use `sendall`, matching the one-message-per-line protocol. Otherwise the username and first message can arrive merged.
5. **Bare `except:`.** Catch `OSError` instead, so real bugs aren't hidden.
6. **Own messages show twice.** The server broadcasts to everyone, including the sender, so the user sees their typed line and then the echoed `Manish: Hi Sarah!`. Decide whether that's wanted. **Handled in `test_client.py`** (Dec 4, 2026): the client shows a `> ` prompt, erases the typed line after Enter, and lets the server's echo take its place. Incoming messages print above the prompt instead of in the middle of what's being typed.
7. **Overlap with `test_client.py`.** Role 3's test client already handles several of these. Pick one client file for the final repo.

### Role 5: Commands and features (Ava)

Command list received (see Commands). Code not yet submitted.

### Role 6: Testing and docs (research received)

Testing makes sure the app works the same way every time it's used. Documentation makes sure every change and feature is written down for future reuse and study.

**Test areas:** 1. Startup and connection · 2. Users and authentication · 3. Messaging · 4. Rooms and joining · 5. Private messages · 6. Files and persistence · 7. Error handling · 8. Security · 9. Performance · 10. Linux processes · 11. End-to-end

**1. Startup and connection**

- [ ] Start the server successfully
- [ ] Connect one client
- [ ] Connect multiple clients at the same time
- [ ] Try connecting when the server is not running
- [ ] Try connecting with an invalid IP address or port
- [ ] Verify the server handles a client disconnecting unexpectedly
- [ ] Restart the server and confirm it can accept connections again

```bash
ss -tuln
ps aux | grep chat
```

**2. Users and authentication**

- [ ] Register a new username
- [ ] Log in with valid credentials
- [ ] Reject an incorrect password
- [ ] Reject duplicate usernames
- [ ] Reject empty usernames or passwords
- [ ] Test unusually long usernames and messages
- [ ] Log out and verify the session ends
- [ ] Try logging in from two clients using the same account

**3. Messaging**

- [ ] Send a message from one client to another
- [ ] Send messages between several clients
- [ ] Confirm messages appear in the correct order
- [ ] Test empty messages
- [ ] Test very long messages
- [ ] Test spaces, punctuation, numbers, and symbols
- [ ] Test messages containing newlines, if supported
- [ ] Verify a user cannot see private messages meant for someone else
- [ ] Confirm messages aren't lost when several are sent quickly

```text
Client 1: Hello
Client 2: Hello back
Client 1: Is everyone here?
Client 3: Yes
```

**4. Rooms and joining (if the app supports rooms or channels)**

- [ ] Create a room
- [ ] Join an existing room
- [ ] Leave a room
- [ ] Try to join a room that doesn't exist
- [ ] Send a message to one room and verify users in other rooms don't receive it
- [ ] Join multiple rooms, if supported
- [ ] Verify room membership updates correctly
- [ ] Delete or close a room, if that feature exists

**5. Private messages**

- [ ] Send a private message to an online user
- [ ] Send one to an offline user
- [ ] Send one to a username that doesn't exist
- [ ] Confirm other users can't see private messages
- [ ] Test private messages between multiple pairs of users

**6. Files and persistence (if messages or accounts are saved)**

- [ ] Stop and restart the server
- [ ] Confirm user accounts remain available
- [ ] Confirm chat history is kept, if supported
- [ ] Test what happens if the storage file is missing
- [ ] Test what happens if the storage file has invalid or corrupted data
- [ ] Check file permissions with `ls -l`

**7. Error handling**

Try invalid commands such as `/join`, `/private` and `/unknowncommand`. Also test:

- [ ] A command with missing arguments
- [ ] Malformed data sent directly to the server
- [ ] Disconnecting in the middle of a message
- [ ] Closing the client while the server is sending data
- [ ] Sending messages rapidly
- [ ] Connecting many clients

The app should show a useful error or safely ignore bad input, never crash.

**8. Security**

- [ ] Confirm passwords aren't shown in terminal output or logs
- [ ] Test usernames containing spaces or special characters
- [ ] Enter shell commands as chat messages; they must be treated as plain text, never run
- [ ] Verify users can't impersonate another username
- [ ] Check that only authorized users can run admin commands
- [ ] Inspect logs for exposed passwords or private messages

```text
; rm testfile
$(whoami)
../../etc/passwd
```

**9. Performance**

- [ ] 2 clients
- [ ] 10 clients
- [ ] 50 or more clients, if practical
- [ ] Many messages sent rapidly
- [ ] A slow or idle client
- [ ] A client that disconnects repeatedly

```bash
time ./chat_client
top
htop
free -h
ss -tan   # network activity
```

**10. Linux processes**

- [ ] Start the server in the foreground
- [ ] Start it in the background: `./chat_server &`
- [ ] Stop it normally: `kill PID`
- [ ] Check that it closes its ports after stopping: `ss -tuln`
- [ ] Check there are no zombie or duplicate processes: `ps aux | grep chat`

**11. End-to-end**

1. Start the server.
2. Connect Client 1 and Client 2.
3. Register or log in both users.
4. Client 1 sends a public message; confirm Client 2 receives it.
5. Client 1 sends a private message to Client 2; confirm a third client can't see it.
6. Disconnect Client 2 unexpectedly; confirm the server keeps running.
7. Reconnect Client 2.
8. Stop and restart the server; confirm saved data behaves correctly.

A successful chat room keeps running when users enter bad input, disconnect unexpectedly, reconnect, or chat at the same time.

**How this maps to the current code (notes, not changes)**

1. **No passwords or accounts yet.** The current design signs in with a username only. Password, register, log-in and log-out tests apply only if the team adds accounts.
2. **Python, not compiled binaries.** Run `python3 chat_server.py &` instead of `./chat_server &`, and `python3 test_client.py` instead of `./chat_client`. `pgrep -f chat_server.py` finds the PID for `kill`.
3. **Expected results under current rules:** usernames with spaces or special characters, and usernames over 20 characters, should be rejected. A newline inside a message arrives as two separate messages, because the protocol is one message per line.
4. **Rooms (4), persistence (6) and admin commands (8)** depend on the open questions about rooms and saved history.

## Open questions for the team

- [ ] **Language:** confirm Python 3, standard library only (the Role 3 code already uses it).
- [ ] **Command scope:** which of the 27 commands must work for the presentation, and which are extras?
- [ ] **One room or many?** `/list`, `/group` and `/goto` all need multiple rooms.
- [ ] **Saved history?** `/history`, both `/search` commands and `/set_msg` need messages stored with timestamps.
- [ ] **`/search` naming:** give user search and keyword search different names, or use one command with an option.
- [ ] **Unclear commands:** decide what `/hide`, `/zout`/`/zin`, `/archive`, `/chat`, `/cloud`, `/set`, `/mute`/`/unmute` and `/record` should do, or cut them.
- [ ] **Pitch wording:** the pitch claims the app "doesn't crash", and premium costs $1. Decide whether to keep these as written for the presentation.

* [ ] **Server file layout:** merge Role 2 and Role 3 into one `chat_server.py`, or keep `server_connections.py` and import Role 3's `handle_client`? (Role 1 decides when merging.)

- [ ] **Accounts and passwords?** Role 6's tests cover registering, passwords and logging out, but the current design uses usernames only. Add accounts, or drop those tests?
