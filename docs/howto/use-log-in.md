# How to log in

The portal has no API key. A person logs in once through a browser window, and the program
keeps that session for later commands. Do this the first time, and again whenever a command
tells you a login is required.

## 1. Check whether you need to

    uv run rack-power-csv auth status

| You see | Meaning |
|---|---|
| `Session is valid.` | You are logged in. Nothing to do |
| `Login required: ...` and exit code 2 | Carry on to section 2 |

## 2. Log in

**1. Be at the machine, with a screen.** A browser window is going to open, and you have five
minutes to finish.

**2. Start the login:**

    uv run rack-power-csv auth login

**3. In the window that opens**, choose your institution and sign in as you normally would,
including any second factor.

**4. Leave the window alone once you have signed in.** When the portal page loads, the window
closes by itself. Closing it yourself before then cancels the login.

You should then see:

    Logged in. Session saved in <the state directory>

## 3. Things to know

- **Where the session is kept.** In the state directory named by `auth.state_dir` in your
  settings file: as shipped, `state/` at the repo root, which git ignores. Nothing is written
  to your home directory. It holds login cookies, so do not share it, and leave it out of any
  copy or archive you make of the repo.
- **How long it lasts.** Not measured. A session has been seen to last at least several hours.
  When it lapses, `probe` and `collect` stop with exit code 2 and tell you to log in.
- **Only this command opens a window.** `probe` and `collect` never do, so they are safe to
  run when nobody is watching.
- **One command at a time.** The session is a single browser profile. Wait for one command to
  finish before starting another.

## 4. If something goes wrong

| You see | Likely cause | Do this |
|---|---|---|
| `Login required: the login was not completed: the browser window was closed or the wait timed out` | The window was closed early, or five minutes passed | Run `auth login` again and leave the window open |
| `could not start the browser ... Executable doesn't exist` | The browser is not installed | `uv run playwright install chromium` |
| `could not start the browser`, and the browser is installed | Another command may be using the session | Wait for it to finish, then retry |
| `... can be read by other users; run: chmod 600 ...` | The cookie file's permissions were loosened | Run the `chmod` command it shows |
| Your institution's sign-in does not work in this window | The window is a plain Chromium without your saved passwords or extensions | Sign in by typing your credentials; if a required method is unavailable, note what failed and see [Fix a problem](use-troubleshoot.md) |
