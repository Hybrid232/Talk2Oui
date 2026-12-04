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

## Running the server on AWS EC2

<details>
<summary><strong>Click to show the steps for hosting Talk2Oui on an AWS EC2 instance</strong></summary>

<br>

Running the server on EC2 puts the chat room on the internet, so people can join from any network, not just the same Wi-Fi. The server runs in the cloud; everyone else runs the client on their own computer.

### 1. Launch the instance

1. Sign in to the AWS Console and open **EC2**. (If your class uses AWS Academy, start the Learner Lab first and open the console from there.)
2. Click **Launch instance**.
3. **Name:** `talk2oui-server`
4. **Application and OS image:** choose **Ubuntu** (the latest LTS version).
5. **Instance type:** `t2.micro` or `t3.micro`. Either is free-tier eligible and is plenty for a chat room.
6. **Key pair:** click **Create new key pair**, name it `talk2oui-key`, keep the type **RSA** and format **.pem**, and create it. Your browser downloads `talk2oui-key.pem`. Keep this file safe; you can't download it again.

### 2. Open the chat port (security group)

The security group is AWS's firewall. By default it only allows SSH, so the chat port has to be opened.

Under **Network settings**, click **Edit**, then set these inbound rules:

| Type | Port | Source | Why |
| --- | --- | --- | --- |
| SSH | 22 | **My IP** | Lets you log in to the server |
| Custom TCP | 5000 | **Anywhere (0.0.0.0/0)** | Lets clients join the chat |

Then click **Launch instance**.

### 3. Connect to the instance

In the EC2 console, open the instance and copy its **Public IPv4 address** (for example `3.85.120.44`).

On your computer, open a terminal in the folder where `talk2oui-key.pem` was downloaded.

**Linux or Mac:**

```bash
chmod 400 talk2oui-key.pem
ssh -i talk2oui-key.pem ubuntu@3.85.120.44
```

**Windows (PowerShell):**

```powershell
ssh -i talk2oui-key.pem ubuntu@3.85.120.44
```

Type `yes` the first time it asks about the host's fingerprint. You're now in a terminal on the EC2 server.

Another option is to click **Connect > EC2 Instance Connect > Connect** in the console, which opens a terminal in your browser with no key file needed.

### 4. Install and start Talk2Oui

On the EC2 instance:

```bash
sudo apt update
sudo apt install -y python3 git
git clone https://github.com/Hybrid232/Talk2Oui.git
cd Talk2Oui
sudo bash install.sh --service
```

`--service` runs the server in the background, so it keeps going after you close SSH and starts again if the instance reboots. Check it with:

```bash
systemctl status talk2oui
```

### 5. Join the chat

On each person's own computer (with the Talk2Oui files or the `talk2oui` command), join using the instance's **public** IP address:

```bash
talk2oui 3.85.120.44
```

or, without installing:

```bash
python3 test_client.py 3.85.120.44
```

Always type the address. Auto-discovery only works on a local network, not over the internet.

### Things to know

- **Use the public IP, not the one the server prints.** On EC2, the server prints a private address (it starts with `172.31.`). That address only works inside AWS.
- **The public IP changes** if you stop and start the instance. Check the console for the new one, or attach an **Elastic IP** (EC2 > Elastic IPs > Allocate, then Associate it with the instance) to keep one fixed address.
- **Watch who's joining** from the SSH session with `journalctl -u talk2oui -f`.
- **Stop the instance when you're done** (Instance state > Stop) so it doesn't use up free-tier hours or lab credits. Terminate it once the project is over.
- **Security:** chat messages are sent as plain text and anyone with the address can join. That's fine for a class demo, but don't send anything private. To limit who can join, change the port 5000 rule's source from **Anywhere** to specific IP addresses.

### EC2 troubleshooting

| Problem | Fix |
| --- | --- |
| `ssh` says `Permission denied (publickey)` | Use the user name `ubuntu` and the right `.pem` file. On Linux or Mac, run `chmod 400` on the key first. |
| `ssh` times out | The SSH rule's source is set to **My IP**, and your IP may have changed (for example, you switched Wi-Fi). Update the rule in the security group. |
| The client times out | Port 5000 isn't open. Check the security group's inbound rules, and make sure you used the **public** IP. |
| `Connection refused` | The server isn't running. Run `sudo systemctl start talk2oui` on the instance. |

</details>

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
