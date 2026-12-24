# 27 - Remote agentic workflow

> **TL;DR.** A coding agent spends most of its time waiting for a model in the cloud. So the agent can live on a rented server, while your laptop or phone only looks in. We build that server with one door, let the agent call when it needs a person, and price a month of it. We also follow a "No" that was typed on a phone and arrived as a yes.

![Thin clients on the left reach a cloud VM through a dashed security-group boundary by one inbound connection, SSH on port 52222. Inside, a tmux session runs the agent and a chat bridge types replies into it; the agent calls the model API and the bridge polls a chat service, both outbound.](diagrams/00-hero-remote-agentic-workflow.svg)

*Only SSH (Secure Shell), the encrypted remote login, comes in. The session lives in `tmux`, a program that keeps a terminal alive when nobody is looking.*

<details>
<summary>In a hurry? The whole post in one minute</summary>

Reading the full post? Leave this closed, because it gives away the answers.

- **Move the agent when the work outlives your laptop:** long tasks, big test runs, several devices, or credentials that should not be on a laptop at all.
- **One inbound rule is enough,** for SSH with keys. The agent, the package manager and the chat bridge open their connections from the inside.
- **`tmux` survives a closed lid, and not a stopped server.** After a stop, only the saved conversation comes back.
- **A chat bridge that types into the terminal is a keyboard.** At a permission prompt, the Enter after your "No" can confirm the highlighted "Yes". Use a bridge that ties each answer to one request.
- **While it works, the model costs far more than the server.** At our sizes it is 41 times as much. Over a quiet month, a server that is never switched off can still be the larger bill.
- **The limits have to stand outside the prompt:** scoped credentials, network rules, read-only mounts, a hook as a backstop, and a log the agent cannot edit.

**Have ten minutes?** Read [Section 5](#5-notifications-and-asynchronous-oversight) for the reply path, [Section 6](#6-the-cost-model) for the money, and [the case file](#case-file-the-comet-fortnight) for a plan to sign.

</details>

> **Before you start.**
>
> **Prerequisites:** [Post 26 - The modern agentic workflow](ctx-026).
>
> **Safe to skip?** Yes, if your agent already runs on a server, survives a closed laptop, notifies you only when it needs you, and holds no credential that reaches production.
>
> **After reading, you will be able to:**
>
> - Decide when moving a coding agent to a remote server pays for the setup, from the task's length, the machine it needs and the devices that drive it.
> - Configure a cloud server behind a security group and an instance role, with key-only SSH and the agent in a tmux session reached over SSH or VS Code.
> - Add a chat bridge that notifies on three events and returns a reply to the running session, and keep it from becoming a way in.
> - Price a month of remote work from an instance's hourly rate and the model's per-million rates, and say which bill dominates.
> - Fence a remote agent box with controls enforced outside the prompt: scoped credentials, network rules, a command deny-list and an audit log.

---

## 1. The question: when is a remote agent worth the setup?

It is half past one on a clear night. On the rented server of a volunteer observatory, which we invented, a coding agent has been working since the evening on the pipeline that cleans the images. Noor, who looks after the code, has gone to bed.

The phone buzzes. The agent wants to delete a folder of old calibration frames, and asks first. Noor types "No, keep last winter's" and goes back to sleep. In the morning the folder is gone, and the record says that a person approved.

Nobody had broken in, and the agent had not disobeyed. Section 5 shows what happened. But why use a server at all?

An agent sends some text per step and then waits for the model, so nothing ties it to the machine in your hands. Moving it changes where the loop runs, and not the six layers in the window. There are three common reasons:

- **Long tasks.** A 40-minute job runs on through closed lids, lost Wi-Fi and meetings.
- **Bigger machines.** Tests that need 16 GB of memory, a Postgres and a Redis are no fun on a laptop, and comfortable on a server with 32.
- **Several devices.** You start a task at the desk and answer it from a phone.

For security-conscious teams, a fourth is often the main one, **separating compute from credentials**: the server holds a few narrow ones, the laptop none.

It does not pay for quick edit-and-test cycles, where you feel every round trip, for demos and pair programming, or for a prototype that is finished before its server is.

---

## 2. The four-box architecture

The figure at the top shows them:

- **Thin client.** A laptop, tablet or phone with SSH and, if you like, VS Code.
- **Remote server.** A virtual machine (VM), such as an EC2 instance from Amazon Web Services (AWS) or one at Hetzner or Google, or a computer at home. As a rule of thumb, coding work fits 4 to 8 virtual processors (vCPUs) and 8 to 16 GiB of memory.
- **Coding agent and toolchain.** Claude Code, Aider or Codex CLI in `tmux`, with the repository and its tests.
- **Model API** (application programming interface), for example that of Claude Opus 5.6, reached over HTTPS.

What matters is who opens each connection. Only SSH comes **in**. The model calls, the package downloads and the chat bridge of Section 5 all go **out**. The firewall around an EC2 instance, its **security group**, is stateful: answers to requests from inside need no rule of their own ([AWS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-security-groups.html)). So the server needs exactly one inbound rule.

---

## 3. The minimum setup

All prices and documentation in this post were consulted on 24 December 2026.

**1. Provision a server.** Our baseline is a `c6i.xlarge` (4 vCPUs, 8 GiB) with Ubuntu 24.04. For a light repository, a `c6i.large` (2 vCPUs, 4 GiB) has just the 4 GB that Claude Code asks for.

**2. Lock down SSH.** Add `fail2ban`, which shuts out addresses that keep failing (set its `port` to yours), and allow keys only, in `/etc/ssh/sshd_config`:

```conf
Port 52222
PasswordAuthentication no
PubkeyAuthentication yes
PermitRootLogin no
AllowUsers ubuntu agent
```

Create `agent` first: an ordinary user with your public key and no `sudo`. `ubuntu` is the image's administrator, and stays yours.

On Ubuntu, two things can undo these lines. Files in `/etc/ssh/sshd_config.d/` override them ([Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/)). And on 24.04 a systemd socket holds the port for the SSH server, `sshd`, and must be told of a new one ([Ubuntu bug 2069041](https://bugs.launchpad.net/ubuntu/+source/openssh/+bug/2069041)):

```bash
sudo sshd -t                        # is the file valid?
sudo systemctl daemon-reload        # read the new port
sudo systemctl restart ssh.socket   # listen on it
```

> **Watch out.** You can lock yourself out here. Open the new port in the security group first, and stay logged in until a second session has come in through it.

> **Predict first.** A colleague edits the file, gets no complaint from `sshd -t`, and runs `sudo systemctl restart ssh.service`. A second window tries port 52222 and is refused at once. (What a security group does not allow, it drops in silence.) What is wrong?
>
> - **A.** The security group still blocks port 52222.
> - **B.** The server is still listening on port 22 only.
> - **C.** A typing error keeps `sshd` from starting.

<details>
<summary>Check your prediction</summary>

**B.** The service was restarted, and the socket was not, so nothing listens on 52222. An immediate refusal is an answer from the server itself, so the packet got through the security group. A typing error is what `sshd -t` had just ruled out. The first window is still open, and the two missing commands take ten seconds.

</details>

**3. Restrict the network and the box itself.** Allow SSH from a known range, such as an office network or a bastion host, a small server that is only the way in. Never allow `0.0.0.0/0`, which means everybody. Outbound, the box needs HTTPS, and SSH for a deploy key.

The **instance role** is the box's identity in AWS. Software on the instance gets temporary credentials from it, and no access key is stored ([AWS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/iam-roles-for-amazon-ec2.html)). Grant it only what the work needs, such as one folder of one bucket.

**4 to 8. Set up the work itself:** the toolchain, the agent, the repository, `tmux` and your editor. Two secrets need care. Keep the model's API key in a secret manager, or in a file that only the agent's user can read. And clone with a deploy key, which opens this repository only. A leaked personal key opens all of yours, and makes the agent's pushes look like your own.

<details>
<summary>Show steps 4 to 8 with their commands</summary>

**4. Install the toolchain:** `git`, `tmux`, `node`, `python` (through `uv`), `docker`, `gh`, and the project's own. Ubuntu's package mirrors use port 80 by default.

**5. Install the agent.** For Claude Code, run `curl -fsSL https://claude.ai/install.sh | bash`, or `npm install -g @anthropic-ai/claude-code` with Node.js 18 or later ([setup](https://code.claude.com/docs/en/setup)). It reads the key from `ANTHROPIC_API_KEY`. Set a spending limit on that key, because the agent itself can read it.

**6. Clone the repository** with the deploy key, which is read-only unless you allow write access. For pull requests, `gh` needs a token too: use a fine-grained one for this repository only.

**7. Set up `tmux`:** one long-lived session per project, with the agent inside. This `~/.tmux.conf` keeps a long scrollback, lets you use the mouse, and shows which project you are attached to:

```conf
set -g history-limit 50000
set -g mouse on
set -g status-left "#S "
```

**8. Connect from VS Code.** The Remote - SSH extension installs a VS Code Server on the box, and runs commands and other extensions there ([VS Code](https://code.visualstudio.com/docs/remote/ssh)).

**No long-lived key on the laptop?** Use EC2 Instance Connect. AWS permissions decide who may log in, with a public key that is valid for 60 seconds ([AWS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-linux-inst-eic.html)).

**Rehearse once** on a small VM: start a thirty-minute task in `tmux`, close the laptop, and pick the session up from a second device. This is a suggestion, and we report no run of it.

</details>

Let the agent end each session with a progress file for the next one to read ([post 08](ctx-008)).

---

## 4. Persistence and handoff

Start a session once, and attach to it from anywhere:

```bash
tmux new -s observatory        # on the server, once: create the session
claude                         # start the agent inside it
# detach with Ctrl-b then d, or simply close the laptop
tmux attach -t observatory     # later, from any client: the same session
```

What survives when the connection drops?

- **The session,** which belongs to the server and not to your login.
- **The conversation,** because the agent's process never stopped. After a crash or a reboot, `claude --continue` loads the directory's most recent conversation from disk ([CLI reference](https://code.claude.com/docs/en/cli-reference)).
- **The shell:** history, working directory and whatever else runs.

You can change devices in the middle of a task, and the agent cannot tell:

![A time line with three client lanes above two bars. The laptop attaches and starts the task, then closes. The phone gets a notification that the agent waits, answers through the bridge, and later gets a complete notification. VS Code on a second computer then attaches. The tmux session runs throughout, the task inside it until it completes.](diagrams/01-persistence-and-handoff.svg)

*Clients come and go. The session runs on.*

> **Watch out.** Start the agent inside `tmux`. In a bare SSH login, closing the laptop usually ends the agent too.

Keep **one session per project**. Then no agent's window fills with another project's material ([post 06](ctx-006)).

---

## 5. Notifications and asynchronous oversight

**Notify on three events:** the task is complete, the agent is blocked on a question, or an error needs a person. After a message at every step, you stop reading them.

In Claude Code, hooks, commands that the host runs at fixed points ([post 26](ctx-026)), cover most of this ([hooks reference](https://code.claude.com/docs/en/hooks)):

- **Complete:** `Stop` fires when Claude finishes responding. That can also be a question, so send the last lines along.
- **Blocked:** `Notification` fires when Claude Code sends a notification. The matcher `permission_prompt` picks out a waiting approval, and `idle_prompt` an agent that has waited a minute for your next message.
- **Error:** the agent gets a `notify_user` tool for what it cannot resolve. If the model API itself fails, the hook `StopFailure` reports it.

They post to a Telegram bot (*"Tests passing on PR #432, ready to merge?"*), Slack, Discord or email. Send the question and not the data, because it passes through somebody else's servers.

### The way back

A simple bridge types your reply into the agent's `tmux` pane, as a person would. Here `telegram_get_reply` long-polls the Telegram Bot API's `getUpdates`: it asks, and the server holds the line until there is news.

```bash
while true; do
  reply=$(telegram_get_reply)                    # placeholder: long-poll, one allowed private chat only
  running=$(tmux display -p -t observatory '#{pane_current_command}')
  if [ -n "$reply" ] && [ "$running" = "claude" ]; then
    tmux send-keys -t observatory -l -- "$reply" # -l literal; -- ends the options
    tmux send-keys -t observatory Enter
  fi
  sleep 2
done
```

- **One allowed chat.** Otherwise whoever finds the bot can instruct an agent with a shell, and commits appear that nobody asked for.
- **`running`.** If the agent has exited, the pane shows a shell, and your reply would run as a command.
- **`-l`.** Without it, `tmux` first looks for key names, and a reply that reads `C-c` arrives as an interrupt.
- **Polling.** It goes out, so the one inbound rule stays the only one. The alternative, a webhook, needs an open port: 443, 80, 88 or 8443 ([Telegram](https://core.telegram.org/bots/api)).

> **Find the mistake.** Noor's bridge was this loop. "It accepts nobody but me," Noor says, "and it types exactly what I wrote. So the agent got my answer."

<details>
<summary>Show the mistake</summary>

**The agent never read the sentence.** It had not asked in the conversation. A permission prompt was open, and that is a menu: "Yes", "No", perhaps a line in between. A menu does not read "No, keep last winter's". It waits for a choice. In the version that Noor ran, the letters did nothing, and the loop's Enter confirmed the highlighted line. That line was "Yes". The record is right, too. The approval came from Noor's keyboard, which for one night was a script.

</details>

**So a reply that lands in a permission prompt can approve, whatever it says.** Let the bridge type nothing while one is open, and answer over SSH, where you see the menu. A `PermissionRequest` hook can tell it when. How a prompt treats stray letters changes with the version ([key bindings](https://code.claude.com/docs/en/keybindings)), so do not rely on it.

The loop has other gaps. A late reply can answer the wrong question. In some agents, a line break inside a reply sends its first half. The agent can exit between the check and the typing. And whoever holds your unlocked phone is you.

### Bridges that exist

You may not have to build one. Claude Code's **Remote Control** shows the running session in a browser or the Claude app, and its **channels**, a research preview, bring chat apps into it. Both only connect outwards, and both need the agent's process alive, so keep `tmux`.

<details>
<summary>Show the ready-made bridges in detail, and two notes for your own</summary>

**If you build one.** The loop drops a reply without a word if the agent has exited or the pane is scrolled back, and a real bridge should tell you. Check once what your `tmux` calls the running agent, because the loop types only if the name is `claude`. Another design returns the reply as a tool result on the next turn, and types nothing.

| What | What it does | What to know |
|---|---|---|
| [Remote Control](https://code.claude.com/docs/en/remote-control) | shows the running session in a browser or the Claude app, with push notifications | outbound HTTPS only; needs a Pro, Max, Ultra, Team or Enterprise plan, not an API key |
| [Channels](https://code.claude.com/docs/en/channels) | bring Telegram or Discord (or iMessage, on a Mac) into the running session | only listed senders; a Console API key works |
| [Cloud sessions](https://code.claude.com/docs/en/claude-code-on-the-web) | run on Anthropic's VM, [about 4 vCPUs and 16 GB](https://code.claude.com/docs/en/cloud-environments) | no server to keep; need a plan |
| [Claude-Code-Remote](https://github.com/JessyTsui/Claude-Code-Remote), from the community | sends email, Telegram or LINE messages, types replies into the terminal | changelog to August 2025; its Telegram setup needs a webhook |

</details>

A channel can also relay permission prompts, which closes Noor's gap: each carries an id of five letters, and only "yes" or "no" with that id counts ([Channels reference](https://code.claude.com/docs/en/channels-reference)).

> **Good to know.** Noor's agent ran in Manual mode. Since version 2.1.283, Claude Code starts in auto mode, where a second model reviews most actions ([permission modes](https://code.claude.com/docs/en/permission-modes)). So a quiet phone does not mean that nothing was decided.

---

## 6. The cost model

A remote setup has two bills. The server costs its rate times its hours, plus a little for disk and address. At 0.17 dollars an hour, a `c6i.xlarge` left running costs $0.17 \times 730 = 124.10$ dollars a month ([AWS](https://aws.amazon.com/ec2/pricing/on-demand/), On-Demand, Linux, US East (N. Virginia)).

<details>
<summary>Show other servers, and the traffic</summary>

- The newer `c7i-flex.xlarge` has the same shape and costs 0.17 dollars an hour too, rounded to the cent.
- Hetzner's CPX31, with 4 vCPUs and 8 GB, costs 62.99 euros a month at a US location, with an IPv4 address and without VAT ([Hetzner](https://www.hetzner.com/cloud/regular-performance)). It is not always in stock.
- At AWS, a public IPv4 address costs 0.005 dollars an hour, 3.65 a month ([AWS](https://aws.amazon.com/vpc/pricing/)), and the disk is billed separately.
- AWS gives you the first 100 GB a month to the internet free and then charges 0.09 dollars per GB. An illustrative 20 GB costs nothing.

</details>

The other bill is the model's. Take a thirty-minute task on Claude Opus 5.6: 64 calls, each with 50,000 tokens in and 1,000 out. 90% of the input is read from a five-minute cache, and the rest is written to it. The sizes are illustrative, the prices those of [post 05](ctx-005), Sections 2 and 4.

With the cache, a task costs 3.46 dollars, and without it 14.08. The `c6i.xlarge` costs 0.085 dollars for the same half hour, so the model costs 41 times as much.

<details>
<summary>Show the arithmetic</summary>

Claude Opus 5.6 charges 4 dollars per million input tokens and 20 per million output tokens. A cache read costs 0.05 times the input price, 0.20 dollars, and a write 1.25 times, 5 dollars.

- Reads: $64 \times 45{,}000 \times 0.20 / 10^6 = 0.58$ dollars
- Writes: $64 \times 5{,}000 \times 5 / 10^6 = 1.60$ dollars
- Output: $64 \times 1{,}000 \times 20 / 10^6 = 1.28$ dollars

</details>

> **Predict first.** The observatory runs ten such tasks in a quiet month, and its `c6i.xlarge` is never switched off. Which bill is larger?
>
> - **A.** The server's, by more than three times
> - **B.** The model's, by about 41 times
> - **C.** Neither: they are about equal

<details>
<summary>Check your prediction</summary>

**A.** Ten tasks cost 34.56 dollars, and the server 124.10. The factor of 41 holds while the agent works, and that is five hours of the month. The other 725 hours are billed too. Nobody notices, because an idle server sends no messages.

</details>

![Five bars of dollars a month. Solid, from cited rates: c6i.4xlarge all month 496.40, c6i.xlarge all month 124.10, c6i.xlarge for 176 working hours 29.92. Dashed, illustrative: the model bill on Claude Opus 5.6 for 88 cached tasks, 304.13, and for 10 tasks, 34.56.](diagrams/02-cost-of-a-month.svg)

*The dashed bars rest on our illustrative task sizes.*

With four tasks on each of 22 working days, the order turns: 88 tasks cost 304.13 dollars. The model passes the xlarge at 36 tasks a month.

Do not go remote to save money. The model charges the same wherever the agent runs, and the server comes on top. What you buy is the workflow.

<details>
<summary>Show the script's output</summary>

[`remote_costs.py`](codebox) prints:

```text
EC2 On-Demand, Linux, US East (N. Virginia), consulted 24 December 2026
  c6i.large     2 vCPU   4 GiB  0.085 $/h    62.05 $ a 730-hour month
  c6i.xlarge    4 vCPU   8 GiB  0.170 $/h   124.10 $ a 730-hour month
  c6i.2xlarge   8 vCPU  16 GiB  0.340 $/h   248.20 $ a 730-hour month
  c6i.4xlarge  16 vCPU  32 GiB  0.680 $/h   496.40 $ a 730-hour month
  c6i.xlarge stopped outside working hours, 176 h a month: 29.92 $
Hetzner CPX31, 4 vCPU, 8 GB, US: 62.99 euros a month with IPv4, without VAT
egress: 20 GB a month costs 0.00 $; 150 GB would cost 4.50 $

one thirty-minute task, Claude Opus 5.6: 64 calls of 50,000 tokens in and 1,000 out
  uncached                 input 12.80 + output 1.28 = 14.08 $
  90% read from the cache  read 0.58 + write 1.60 + output 1.28 = 3.46 $
  c6i.xlarge for the same half hour: 0.085 $; the model costs 41 times as much

a month, against a c6i.xlarge at 124.10 $ (all month) or 29.92 $ (working hours)
  10 tasks: model  34.56 $
  88 tasks: model 304.13 $
  the model bill passes a c6i.xlarge left running from 36 tasks on, a c6i.4xlarge from 144
```

</details>

**Measure both sides,** with the trace store of [post 22](ctx-022), Section 2, and the cloud bill. Against a large model bill, use a cached prefix ([post 05](ctx-005)), compression ([post 12](ctx-012)) and budgets for sub-agents ([post 13](ctx-013), Section 5). Against a large server bill, stop the box: 176 working hours cost 29.92 dollars.

> **Watch out.** A stop clears the memory. The `tmux` session and everything in it are gone, and `claude --continue` brings back only the conversation. The box gets a new public address, unless it has an Elastic IP. That and the disks are billed meanwhile ([AWS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/how-ec2-instance-stop-start-works.html)).

---

## 7. Security on a remote agent

Section 3 keeps other people out. But the agent, which reads strangers' text, is already inside, with a shell and some credentials.

> **Predict first.** Hidden text in a web page about star catalogues persuades the agent to fetch the box's AWS credentials and post them to a stranger's address. Which control decides how much the stranger can do with them?
>
> - **A.** SSH with keys only, because the stranger has none
> - **B.** The security group, because it has a single inbound rule
> - **C.** The instance role, because of what it does not grant

<details>
<summary>Check your prediction</summary>

**C.** Software on the instance can ask for the role's credentials, and so can the agent. They open what the role grants, and nothing else. The stranger does not need to log in, and the message goes out over HTTPS, which the box needs for its work.

</details>

![A table of seven controls: a security group, key-only SSH with MFA or Instance Connect, a scoped instance role, a deny-list hook, read-only mounts, staging-only credentials and an audit log, each with what it fences and what enforces it outside the model.](diagrams/03-remote-controls.svg)

*Each control is enforced outside the model.*

- **No production credentials,** so that neither a bug nor an attack reaches production. The agent gets those of a test copy, called staging, and ships through continuous integration and deployment (CI/CD).
- **Read-only mounts** for what the agent must not write: vendored directories, generated code, secrets.
- **A deny-list of dangerous commands, in a hook:** no `rm -rf /`, no `git push --force` to `main`, no `sudo`. A `PreToolUse` hook blocks a call by exiting with code 2 or returning a `deny` decision. But the list matches text, and a command can be spelled in many ways, so it is only a backstop.
- **Multi-factor authentication (MFA) on SSH,** for the people.
- **An audit log** of every command, with time and user, that the agent's user cannot edit. It can contain personal data, so set a retention period ([post 24](ctx-024), Section 4).

> **Watch out.** The hook, the mounts and the log hold only while the agent is an ordinary user. "The `docker` group grants root-level privileges to the user", warns [Docker](https://docs.docker.com/engine/install/linux-postinstall/), and root can undo a mount and edit the log. Use Docker's rootless mode, and keep the hook's settings out of the agent's reach. Deny it `tmux send-keys` too, or it can answer its own prompt.

These are the defences of [post 23](ctx-023), Section 5. The hook checks an action in code (D1). The role, the mounts and the staging credentials bound the blast radius (D2): a sandbox in the security sense, unlike that of [post 13](ctx-013). The bridge is a trust boundary (D3). A message from your own chat has the tag `user`. Anybody else's is `external`: it never reaches `send-keys`, and never becomes a rule in memory (D4).

---

## 8. The mobile workflow

When the agent does the typing, a **phone as the thin client** works better than it sounds:

- **An SSH client,** such as Termius, Blink Shell or ConnectBot, attached to `tmux`, through a VPN or the bastion: a phone network is outside your allowed range.
- **A skill,** a folder with a `SKILL.md` ([post 14](ctx-014), Section 4), that tells the agent that its reader is on a phone: shorter answers, smaller code blocks, more confirmations.
- **The chat bridge or Remote Control** for quick replies without SSH.

From a six-inch screen, you can review a pull request, have a typo fixed and the tests run, and merge.

---

## Case file: the comet fortnight

A comet will be well placed for two weeks, and the observatory wants its agent ready. You are to sign the plan: a `c6i.xlarge` that is on all month, and twelve tasks of the size of Section 6, 41.47 dollars for Claude Opus 5.6. The budget is 60 dollars. With the waits for answers, the work needs the server for about 24 hours.

> **Case question 1.** Which change brings the plan within the budget?
>
> - **A.** Move the agent to Claude Sonnet 5.6, which charges half as much for every kind of token.
> - **B.** Run the server only while there is work for it.
> - **C.** Take the `c6i.large`, which costs half as much per hour.

<details>
<summary>Check your answer</summary>

**B.** For 24 hours the server costs $24 \times 0.17 = 4.08$ dollars. With the model that makes 45.55, plus a little for the disk. With A, the model falls to 20.74, and the server still costs 124.10. With C, the server alone costs 62.05, and its 4 GiB are the least that Claude Code asks for. Both save on a rate, and the waste is in the hours.

</details>

So the server is to stop by itself.

> **Case question 2.** Three members propose three rules. Which do you sign?
>
> - **A.** Stop every night at two o'clock, when everybody has gone home.
> - **B.** Stop when no client has been attached for an hour.
> - **C.** Stop when the agent has been idle for an hour and has no question open.

<details>
<summary>Check your answer</summary>

**C.** It looks at the work. Rule B looks at the audience: a task that runs on with nobody attached is the reason for the whole setup, and B would kill exactly that one. Rule A cuts off whatever is running at two. With C, a question left open overnight keeps the box up, and ten hours of that cost 1.70 dollars. The stop still ends the session, so the next one begins with `claude --continue`.

</details>

Last, the bridge. All six members want to follow along, so the bot moves from Noor's private chat into the members' group. Two of them look after the code.

> **Case question 3.** From whom should the bridge accept a reply?
>
> - **A.** From the accounts of those two
> - **B.** From the group's chat id, because only members are in the group
> - **C.** From anybody in the group whose message starts with an agreed password

<details>
<summary>Check your answer</summary>

**A.** In a private chat, the chat and the person are the same. In a group they are not: the chat id says where a message was written, and the sender's id says by whom. With B, everybody who is ever added to the group can instruct an agent with a shell. With C, the first use shows the password to all of them. With A, all six can still read along, and permission prompts are answered over SSH.

</details>

<details>
<summary>Close the case</summary>

Sign the plan with a server that runs for the work and stops after it, and a bridge that listens to two people and shows its messages to six. Then ask what the agent could delete on its worst night. The raw images of a comet cannot be taken again, so mount them read-only and keep a copy that no credential on the box can reach. After that, a "No" that goes astray costs you an evening, and not the comet.

</details>

---

## Common pitfalls

A last look at the traps, each of which you have now met:

1. An agent outside `tmux`, or a server stopped under a running task.
2. A new SSH port that the security group or the socket does not know.
3. A bridge that listens to strangers, types into a shell, or answers a menu with a sentence.
4. Production credentials, a personal SSH key or a readable API key on the box.
5. Trust in a deny-list, or in a fence that the agent can move.

---

## Further reading

- Anthropic, *["Pricing"](https://platform.claude.com/docs/en/about-claude/pricing)* and *["Prompt caching"](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)*: the model's rates in Section 6.
- The [`tmux` manual page](https://man7.org/linux/man-pages/man1/tmux.1.html): `new-session`, `attach-session`, `send-keys -l`.

---

## What to read next

- **[Post 28 - Build #1: RAG chatbot from scratch](ctx-028):** the first build, and a natural first task for the remote box.
- **[Post 23 - Security and prompt injection](ctx-023):** the four defences behind Section 7, and the trust tag of the chat bridge.
