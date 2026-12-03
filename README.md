# Eloqui

An Android app that helps you practise **spoken English** and **mock interviews**.

You speak. Your own server writes down exactly what you said, mistakes included.
Claude points the mistakes out. The app shows how you improve over time.

    Your phone  ──Tailscale──>  Your server  ──>  Your Claude account
                                     └──>  Your private GitHub repo (optional)

Everything is yours: your server, your accounts, your data. Nobody else's.

**What you can do**

- Chat with an English coach or a mock interviewer, by typing or speaking
- See your mistakes sorted by type, revise them as flash cards, and track progress
- Look back at earlier chats and recordings
- Have replies read aloud, and choose from many light and dark themes

---

## Before you start

| You need | Why | Cost |
|---|---|---|
| An Android phone, **version 13 or newer** | runs the app | |
| A computer | to set up the server | |
| A **server** running Ubuntu 24.04 | does the work | depends on the provider |
| A **Claude subscription** | finds mistakes and chats | paid |
| A **Tailscale** account | private link between phone and server | free for personal use |
| A **GitHub** account | only if you want a backup | free |

A "server" is a computer that stays switched on in a data centre. You rent it.

Setting up takes about an hour, much of it waiting.

> **Licence warning.** The speech model Eloqui downloads,
> [CrisperWhisper 2.0 turbo](https://huggingface.co/nyralabs/CrisperWhisper2.0_turbo)
> by nyra health, may only be used for **non-commercial** purposes, and so may the
> text it produces ([read its licence](https://huggingface.co/nyralabs/CrisperWhisper2.0_turbo/blob/main/LICENSE.md)).

> **This is a personal project.** It has been used with one phone (Samsung,
> Android 16) and one server (AWS `t3.small`). The one-command installer is new and
> has not been run from start to finish on a brand-new server. If a step fails,
> please open an issue with the error message (never include your token or key).

---

## Step 1: Rent a server

Any provider works if the server has:

- **Ubuntu 24.04**, 64-bit **x86** (not ARM)
- at least **2 GB of memory**
- at least **20 GB of disk**

**Example with Amazon (AWS EC2):**

1. Sign in at https://console.aws.amazon.com and open **EC2**.
2. Click **Launch instance** and give it a name.
3. Choose **Ubuntu Server 24.04 LTS**, architecture **64-bit (x86)**.
4. Instance type: **t3.small**.
5. **Key pair:** create a new one and download the `.pem` file. Keep it safe; it is
   the key to your server.
6. **Network settings:** allow **SSH** from **My IP** only.
7. **Storage:** 20 GB or more.
8. Click **Launch instance**, then copy its **Public IPv4 address**.

Check the provider's prices first, and set a spending alert.

## Step 2: Connect to your server

On your computer, open a terminal (on Windows, use PowerShell). Replace the file
name and address with yours:

```bash
chmod 400 my-key.pem                       # Mac and Linux only
ssh -i my-key.pem ubuntu@YOUR_SERVER_IP
```

Type `yes` if it asks whether to continue. You are connected when the line starts
with something like `ubuntu@ip-...`.

**All commands in steps 3 to 5 are typed here, on the server.**

## Step 3: Install Tailscale on the server

Tailscale makes a private network between your devices, so your server is never
open to the whole internet.

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

The second command shows a link. Open it in your browser and sign in. Remember
which account you used; your phone must use the **same one**.

In the [Tailscale admin page](https://login.tailscale.com/admin/machines), open the
menu next to your server and choose **Disable key expiry**, so it does not drop off
your network later.

## Step 4: Install Claude Code and give it your token

1. Install it:

   ```bash
   curl -fsSL https://claude.ai/install.sh | bash
   ```

2. Create a token:

   ```bash
   ~/.local/bin/claude setup-token
   ```

   Open the link it shows, approve, and paste the code back if asked. It then
   prints a long **token**. Copy it. It is like a password: do not share it.

3. Save the token. Run this line first:

   ```bash
   read -rsp 'Token: ' T; echo
   ```

   Paste the token and press **Enter**. **Nothing appears while you paste; that is
   normal.** Then run:

   ```bash
   (umask 077; echo "export CLAUDE_CODE_OAUTH_TOKEN=$T" > ~/.claude-token); unset T
   ```

4. Check that it works:

   ```bash
   source ~/.claude-token
   echo 'Say hello.' | ~/.local/bin/claude -p --tools ""
   ```

   A short greeting means all is well.

Do **not** set `ANTHROPIC_API_KEY` on the server, or you may be charged per use.

## Step 5: Install Eloqui

```bash
git clone https://github.com/Sankalprai224/eloqui.git
cd eloqui
server/install.sh
```

The installer will:

1. ask you to type `agree` to accept the speech model's licence,
2. download and prepare the model (**this is the slow part**; leave it running),
3. add extra "swap" memory if your server is small,
4. create a limited user for the chat, and start Eloqui.

When it says **Eloqui is running**, write down the **server address** it shows
(it looks like `100.x.y.z:8765`).

Show your **server key** with:

```bash
cut -d= -f2 ~/.eng-key
```

Keep this key secret. Anyone who has it and can reach your server can use it.

## Step 6: Set up your phone

1. Install **Tailscale** from Google Play, sign in with the **same account** as in
   step 3, and switch it **on**.
2. On your phone, open the
   [latest release](https://github.com/Sankalprai224/eloqui/releases/latest) and
   download **eloqui.apk**.
3. Open the downloaded file. Android asks you to allow installing apps from your
   browser: allow it, then tap **Install**.
   On Samsung phones, **Settings > Security and privacy > Auto Blocker** may block
   this; switch it off while installing, then back on.
4. Open **Eloqui**. Type your **server address** and **server key**, then tap
   **Connect**.

Tip: to avoid typing the long key, send it to your phone in a private way, such as
your password manager.

## Step 7: Your first practice

1. In **Chat**, tap **Practice** and allow the microphone.
2. Speak for 30 seconds or so. Tap the round tick button to finish.
3. Wait. On a small server this takes longer than the recording (about two minutes
   for 90 seconds). Keep the app open while recording.
4. Read what the server heard, then tap **Send for checking**.
5. Claude replies, and your mistakes appear under **Mistakes** and **Progress**.

| In the app | What it does |
|---|---|
| **Practice** | your speech is checked and counts towards progress |
| **Quick talk** | fast dictation into the message box; does not count |
| **English coach / Interviewer** | two separate chats with separate progress |
| **Swipe left or right** | moves between the five sections |
| **History** | earlier chats (you can continue them) and recordings |
| **Settings** | themes, reading voice, server, backup |

## Step 8 (optional): Back up your progress to GitHub

1. On https://github.com/new create a repository, for example `eloqui-progress`.
   Choose **Private**.
2. On your server, run:

   ```bash
   ~/eloqui/server/setup-sync.sh
   ```

   It prints a line starting with `ssh-ed25519`. Copy the whole line.
3. In your new repository, open **Settings > Deploy keys > Add deploy key**. Paste
   the line, tick **Allow write access**, and save.
4. On your server, run this with your GitHub name and repository:

   ```bash
   ~/eloqui/server/setup-sync.sh yourname/eloqui-progress
   ```

Only text is saved, never audio. The server refuses to back up to a public
repository. In the app, **Settings > GitHub backup** shows whether it worked.

---

## If something goes wrong

| Problem | What to try |
|---|---|
| The app cannot reach the server | Is Tailscale **on** on the phone? Same account on both? |
| "The server rejected that key" | Copy the key again, without spaces |
| "Use your server's Tailscale address" | Use the `100.x.y.z` address, not the public one |
| The installer stops with `ERROR:` | Do what the message says, then run `server/install.sh` again |
| A check or chat fails | Repeat step 4, then run `~/eloqui/server/install.sh` again |
| The recording shows "very quiet" | Make sure nothing covers the microphone |
| Anything else | On the server: `journalctl --user -u eng -n 50` |

## Everyday tasks (on the server)

```bash
cd ~/eloqui && git pull && server/install.sh   # update to the newest version
systemctl --user restart eng                   # restart
systemctl --user disable --now eng             # stop and keep it stopped
```

- **New Claude token** (tokens last about a year): repeat step 4, then run
  `~/eloqui/server/install.sh`.
- **New server key** (if yours leaked): `rm ~/.eng-key`, run the installer again,
  and enter the new key in the app under **Settings > Change server**.
- **Your data** is in `~/eng-data/`.

## Choosing the model

Eloqui works with **Claude only**, through Claude Code on your server, using your
own token. The default model is Sonnet. To use another Claude model:

```bash
echo 'ELOQUI_MODEL=opus' > ~/.eloqui.conf
systemctl --user restart eng
```

Bigger models use up your plan's limits faster.

Other AI tools are not supported. Everything specific to Claude Code is in
`server/ai.py` (with the chat's limits in `server/chat.sh`); a connector for
another tool must keep the same limits: no commands, and no access outside the
chat user's folder. The app needs no change.

## Privacy and safety

- Recordings stay on your server. Written transcripts and chats are sent to
  Anthropic (Claude). Check the model-training setting in your Claude privacy
  settings.
- **Quick talk** uses the phone's on-device speech recogniser. Reading voices
  marked **online** send the reply text to Google.
- The chat runs as a separate user, `prep`, which has no administrator rights and
  can only read and edit its own folder. The user who installed Eloqui is allowed
  to act as `prep`.
- The app uses unencrypted `http` only inside Tailscale, which encrypts it.
- Do not open port 8765, or any port besides SSH, to the internet.
- Turn on two-step sign-in for your server provider, Tailscale and GitHub.

## For developers

Building the app needs JDK 17+, Node 20.19+, and an Android SDK with platform 35
and build-tools 35.0.0.

```bash
ANDROID_HOME=~/Android/Sdk app/build.sh          # makes app/build/eloqui.apk
(cd app/web && npm ci && npm run dev)            # screens with made-up data, in a browser
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt -r server/requirements.txt
.venv/bin/python -m pytest -q tests              # server tests
```

An app you build yourself is signed with your own key, so uninstall the released
one before installing it.

The code is under the [MIT licence](LICENSE). The speech model is **not**; see the
warning above.
