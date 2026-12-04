#!/usr/bin/env python3
import calendar
import os
import shutil
import socket
import sys
import threading
import time

# On Linux and Mac, readline lets us redraw what the user was typing
# after an incoming message prints. Windows doesn't have it, which is fine.
try:
    import readline
except ImportError:
    readline = None

# Old Windows consoles (like Windows PowerShell 5.1) only show colors after
# this call; without it they print codes like ←[32m. It does nothing on Linux.
if os.name == "nt":
    os.system("")

# Used only if auto-discovery finds nothing and the user doesn't type one
DEFAULT_SERVER_IP = "127.0.0.1"
SERVER_PORT = 5000

# Matches the server's discovery responder (chat_server.py)
DISCOVERY_PORT = 5001
DISCOVERY_REQUEST = b"TALK2OUI_DISCOVER"
DISCOVERY_TIMEOUT = 1.5

RESET = "\033[0m"
DIM = "\033[2m"
BOLD = "\033[1m"
CYAN = "\033[36m"
GREEN = "\033[32m"
RED = "\033[31m"
USER_COLORS = ["\033[31m", "\033[32m", "\033[33m", "\033[34m", "\033[35m", "\033[36m"]

# Shown where the user types
PROMPT = "> "
# Keeps the typing thread and the receiving thread from printing at the same time
screen_lock = threading.Lock()
# True while "> " is on screen waiting for the user to type
prompt_showing = False


def show_prompt():
    """Print the "> " prompt where the user types."""
    global prompt_showing
    with screen_lock:
        print(PROMPT, end="", flush=True)
        prompt_showing = True


def erase_typed_line(message):
    """Remove the "> message" line the user just sent; the server's copy replaces it."""
    global prompt_showing
    columns = shutil.get_terminal_size().columns
    # A long message wraps onto more than one row, so count the rows to erase
    rows = max(1, -(-(len(PROMPT) + len(message)) // columns))
    with screen_lock:
        # Move up to the start of the typed line, then clear everything below it
        print(f"\033[{rows}A\r\033[J", end="", flush=True)
        prompt_showing = False


def show(text, last=False):
    """Print an incoming line above the prompt, so it doesn't mix with what's being typed.

    last=True is for the final line (like a disconnect) and leaves no prompt behind.
    """
    global prompt_showing
    with screen_lock:
        if not prompt_showing:
            print(text)
            return
        if last:
            print(f"\r\033[2K{text}")
            prompt_showing = False
            return
        typed_so_far = readline.get_line_buffer() if readline else ""
        # Clear the prompt line, print the message, then put the prompt back
        print(f"\r\033[2K{text}\n{PROMPT}{typed_so_far}", end="", flush=True)


def color_for_username(username):
    """Pick a consistent color for a username so it's easy to follow who's talking."""
    return USER_COLORS[hash(username) % len(USER_COLORS)]


def discover_servers(timeout=DISCOVERY_TIMEOUT):
    """Broadcast for a Talk2Oui server on the local network.

    Returns a {ip: hostname} map of servers that answered.
    """
    finder = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    finder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    finder.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    finder.settimeout(timeout)
    try:
        finder.sendto(DISCOVERY_REQUEST, ("255.255.255.255", DISCOVERY_PORT))
    except OSError:
        finder.close()
        return {}

    found = {}
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            data, sender_address = finder.recvfrom(1024)
        except socket.timeout:
            break
        parts = data.decode("utf-8", errors="ignore").split("|")
        if parts[0] == "TALK2OUI_HERE":
            hostname = parts[1] if len(parts) > 1 else sender_address[0]
            found[sender_address[0]] = hostname
    finder.close()
    return found


def get_server_ip():
    """Find a server automatically, or fall back to asking for an address."""
    if len(sys.argv) > 1:
        return sys.argv[1]

    print(f"{DIM}Looking for a Talk2Oui server on the local network...{RESET}")
    found = discover_servers()

    if len(found) == 1:
        server_ip, hostname = next(iter(found.items()))
        print(f"{GREEN}Found {hostname} at {server_ip}{RESET}")
        return server_ip

    if len(found) > 1:
        print("Found more than one server:")
        choices = list(found.items())
        for index, (server_ip, hostname) in enumerate(choices, start=1):
            print(f"  {index}. {hostname} ({server_ip})")
        choice = input(f"Pick a server [1-{len(choices)}]: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(choices):
            return choices[int(choice) - 1][0]

    print(f"{DIM}No server found automatically.{RESET}")
    answer = input(f"Server address [{DEFAULT_SERVER_IP}]: ").strip()
    return answer or DEFAULT_SERVER_IP


def utc_to_local(utc_time):
    """Turn the server's HH:MM (always in UTC) into this computer's local time."""
    try:
        hour, minute = (int(part) for part in utc_time.split(":"))
    except ValueError:
        return utc_time
    now = time.time()
    today = time.gmtime(now)
    seconds = calendar.timegm((today.tm_year, today.tm_mon, today.tm_mday, hour, minute, 0))
    # A time later than right now must be from yesterday (sent just before midnight UTC)
    if seconds > now + 60:
        seconds -= 24 * 60 * 60
    return time.strftime("%H:%M", time.localtime(seconds))


def format_incoming(line):
    """Turn a raw protocol line into something friendly to read."""
    message_type = line.split("|", 1)[0]

    if message_type == "HISTORY":
        fields = line.split("|", 3)
        if len(fields) == 4:
            _, utc_time, username, text = fields
            timestamp = utc_to_local(utc_time)
            color = color_for_username(username)
            return f"{DIM}[{timestamp}] {color}{username}{RESET}{DIM}: {text}{RESET}"
        return line

    parts = line.split("|", 2)
    timestamp = time.strftime("%H:%M")

    if message_type == "MESSAGE" and len(parts) == 3:
        username, text = parts[1], parts[2]
        color = color_for_username(username)
        return f"{DIM}[{timestamp}]{RESET} {color}{BOLD}{username}{RESET}: {text}"
    if message_type == "NOTICE" and len(parts) == 2:
        return f"{DIM}[{timestamp}] {parts[1]}{RESET}"
    if message_type == "SUCCESS" and len(parts) == 2:
        return f"{GREEN}{parts[1]}{RESET}"
    if message_type in ("ERROR", "WELCOME") and len(parts) == 2:
        return parts[1]
    return line


def receive_messages(reader, server_ip, username, ready_event, stop_event):
    """Display messages received from the server until the connection closes."""
    try:
        for line in reader:
            line = line.strip()
            if not line:
                continue
            show(format_incoming(line))
            if line.startswith("SUCCESS|"):
                print_banner(server_ip, username)
                ready_event.set()
            elif line.startswith("ERROR|"):
                stop_event.set()
                ready_event.set()
                break
    except OSError:
        pass
    if not stop_event.is_set():
        show(f"{RED}Disconnected from the server. Press Enter to exit.{RESET}", last=True)
    stop_event.set()
    ready_event.set()


def print_banner(server_ip, username):
    width = 44
    print(f"{CYAN}{BOLD}{'=' * width}{RESET}")
    print(f"{CYAN}{BOLD}  Talk2Oui — connected to {server_ip}{RESET}")
    print(f"{DIM}  Signed in as {username}. Type /quit to leave.{RESET}")
    print(f"{CYAN}{BOLD}{'=' * width}{RESET}")


def start_client():
    server_ip = get_server_ip()
    try:
        # Give up after 5 seconds instead of hanging on a wrong address
        connection = socket.create_connection((server_ip, SERVER_PORT), timeout=5)
        connection.settimeout(None)
    except OSError as error:
        print(f"{RED}Could not connect to {server_ip}:{SERVER_PORT} ({error}){RESET}")
        print("Check that the server is running and the address is correct.")
        sys.exit(1)

    reader = connection.makefile("r", encoding="utf-8", newline="\n")
    welcome_line = reader.readline().strip()
    print(format_incoming(welcome_line))
    username = input("Username: ")
    connection.sendall((username + "\n").encode("utf-8"))

    ready_event = threading.Event()
    stop_event = threading.Event()
    receiver = threading.Thread(
        target=receive_messages,
        args=(reader, server_ip, username, ready_event, stop_event),
        daemon=True
    )
    receiver.start()

    # Wait for the server to accept or reject the username before letting
    # the user type, so a rejected user doesn't see a "connected" prompt.
    ready_event.wait(timeout=5)
    if stop_event.is_set():
        connection.close()
        sys.exit(1)

    try:
        while not stop_event.is_set():
            show_prompt()
            message = input()
            # Remove what was typed; the server sends it back as "[time] name: text"
            erase_typed_line(message)
            if stop_event.is_set():
                break
            if message == "/quit":
                # Mark it as on purpose first, so it isn't reported as a lost connection
                stop_event.set()
            connection.sendall((message + "\n").encode("utf-8"))
            if message == "/quit":
                print(f"{DIM}You left the chat room.{RESET}")
                break
    except (EOFError, KeyboardInterrupt):
        stop_event.set()
    connection.close()


if __name__ == "__main__":
    start_client()
