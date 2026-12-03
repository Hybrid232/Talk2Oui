# Talk2Oui

A chat room that runs in the Linux terminal. One computer runs the **server**. Everyone else runs the **client** and connects to it, from the same computer or from other computers on the same network. Messages you type show up for everyone in the room.

## What you need

- A Linux computer with a terminal (Ubuntu works well, including in VirtualBox)
- Python 3 and Git

On Ubuntu, install both with:

```bash
sudo apt install python3 git
```

## Install

```bash
git clone https://github.com/Hybrid232/Talk2Oui.git
cd Talk2Oui
sudo bash install.sh
```

This adds two commands you can run from any folder:

| Command | What it does |
| --- | --- |
| `talk2oui-server` | Starts the chat server |
| `talk2oui` | Joins a chat |

It also adds **Talk2Oui** to the app menu, so you can open the client by clicking its icon.

To remove everything later: `sudo bash uninstall.sh`

## Run it

**1. Start the server** on one computer:

```bash
talk2oui-server
```

It prints something like:

```text
Chat server listening on 0.0.0.0:5000
Other computers can join with server address 192.168.1.20
```

Write down that address. Leave this terminal open; the chat room stays up as long as the server runs.

**2. Join the chat** from any computer on the same network (one terminal per person):

```bash
talk2oui 192.168.1.20
```

Use the address the server printed. On the server's own computer, `talk2oui 127.0.0.1` works too. If you leave the address off, the client asks for it.

Then type a username. Usernames must be 3–20 characters long and use only letters, numbers, or underscores. Two people can't use the same name.

**3. Chat.** Type a message and press Enter. Everyone in the room sees it.

**4. Leave.** Type `/quit` and press Enter.

**5. Stop the server.** In the server's terminal, press `Ctrl+C`.

### Without installing

You can also run the files straight from the `Talk2Oui` folder:

```bash
python3 chat_server.py
python3 test_client.py 192.168.1.20
```

On Windows, type `python` instead of `python3`.

## Run the server in the background (optional)

Instead of keeping a terminal open, the server can run as a Linux service that starts automatically when the computer turns on:

```bash
sudo bash install.sh --service
```

Useful commands:

| Command | What it does |
| --- | --- |
| `systemctl status talk2oui` | Shows whether the server is running |
| `journalctl -u talk2oui -f` | Shows who's joining and leaving, live |
| `sudo systemctl stop talk2oui` | Stops the server |
| `sudo systemctl start talk2oui` | Starts it again |

## Using a VirtualBox VM

By default, VirtualBox hides the VM behind your computer (a setting called NAT), so other computers can't reach a server running inside it. To fix that:

1. Shut down the VM.
2. In VirtualBox, open the VM's **Settings > Network**.
3. Change **Attached to** from **NAT** to **Bridged Adapter**, then start the VM.

The VM now gets its own address on your network, and `talk2oui-server` prints it.

## What the messages mean

The client currently shows messages the way the server sends them:

| You see | It means |
| --- | --- |
| `SUCCESS\|You joined as Ava` | Your username was accepted |
| `NOTICE\|Jordan joined the chat room` | Someone entered or left |
| `MESSAGE\|Ava\|Hello everyone!` | Ava sent "Hello everyone!" |
| `ERROR\|That username is already taken.` | Your username was rejected; join again with a different name |

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Could not connect ... Connection refused` | The server isn't running, or the address is wrong. |
| `Could not connect ... timed out` | The computers can't reach each other. Check they're on the same Wi-Fi, the VM uses Bridged Adapter, and no firewall is blocking port 5000. |
| `Address already in use` | A server is already running (maybe the background service). Check with `systemctl status talk2oui`. |
| The client hangs after an `ERROR` | Press `Ctrl+C` and join again with a different username. |
| Clicking the app icon does nothing | Open a terminal and run `talk2oui` instead. |

School and public Wi-Fi often block computers from talking to each other. A phone hotspot or home network works best for testing.

## Team

ITM 112 final project. See [CLAUDE.md](CLAUDE.md) for the full project plan, team roles, and message format.
