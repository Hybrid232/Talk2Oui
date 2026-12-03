# Talk2Oui

A chat room that runs in the Linux terminal. One computer runs the **server**. Everyone else runs the **client** and connects to it. Messages you type show up for everyone in the room.

## What you need

- A Linux computer with a terminal
- Python 3 (most Linux systems already have it)

Check that Python is installed:

```bash
python3 --version
```

If that prints a version number, you're ready. Nothing else needs to be installed.

## Get the code

```bash
git clone https://github.com/Hybrid232/Talk2Oui.git
cd Talk2Oui
```

## Run it

You'll need at least two terminal windows: one for the server and one for each person chatting.

**1. Start the server** (in the first terminal):

```bash
python3 chat_server.py
```

You should see `Chat server listening on 0.0.0.0:5000`. Leave this window open. The chat room stays up as long as the server is running.

**2. Join the chat** (in a new terminal, once per person):

```bash
python3 test_client.py
```

Type a username when asked. Usernames must be 3–20 characters long and use only letters, numbers, or underscores. Two people can't use the same name.

**3. Chat.** Type a message and press Enter. Everyone in the room will see it.

**4. Leave.** Type `/quit` and press Enter.

**5. Stop the server.** In the server's terminal, press `Ctrl+C`.

## What the messages mean

The client currently shows messages the way the server sends them:

| You see | It means |
| --- | --- |
| `SUCCESS\|You joined as Ava` | Your username was accepted |
| `NOTICE\|Jordan joined the chat room` | Someone entered or left |
| `MESSAGE\|Ava\|Hello everyone!` | Ava sent "Hello everyone!" |
| `ERROR\|That username is already taken.` | Your username was rejected; run the client again with a different name |

## Chatting from different computers

By default, the client connects to the same computer it's running on (`127.0.0.1`). To chat across computers on the same network:

1. On the server computer, find its IP address with `hostname -I`.
2. On each client computer, open `test_client.py` and change `SERVER_IP = "127.0.0.1"` to the server's IP address.
3. Make sure port `5000` isn't blocked by a firewall.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Connection refused` | The server isn't running. Start it first. |
| `Address already in use` | The server is already running in another window, or another program is using port 5000. |
| The client hangs after an `ERROR` | Press `Ctrl+C` and run the client again with a different username. |

## Team

ITM 112 final project. See [CLAUDE.md](CLAUDE.md) for the full project plan, team roles, and message format.
