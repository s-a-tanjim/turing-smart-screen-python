# Install

Runs the system monitor as a background service that starts automatically and reconnects when the screen is unplugged and plugged back in.

Before you start: close the vendor's own screen app and remove it from startup, because it holds the screen's port.

## Linux

Commands are for Debian/Ubuntu.

### Install

```bash
sudo apt install git python3-venv python3-tk
sudo usermod -aG dialout $USER      # serial port access (Arch: uucp); log out and back in afterwards

cd ~
git clone https://github.com/s-a-tanjim/turing-smart-screen-python
cd turing-smart-screen-python
python3 -m venv venv
venv/bin/pip install -r requirements.txt

venv/bin/python configure.py        # choose screen model and theme, then "Save settings"
```

Install the service. It starts at boot and is restarted whenever it stops:

```bash
sed -e "s|YOUR_USERNAME_HERE|$USER|" \
    -e "s|/opt/turing-smart-screen-python/|$PWD/|" \
    -e "s|ExecStart=python3 main.py|ExecStart=$PWD/venv/bin/python main.py|" \
    -e "/ProtectHome=read-only/d" \
    tools/turing-smart-screen-python.service | sudo tee /etc/systemd/system/turing-smart-screen-python.service >/dev/null

# Optional: turn the screen off while the computer sleeps
sudo cp tools/turing-smart-screen-python-sleep.service /etc/systemd/system/

sudo systemctl daemon-reload
sudo systemctl enable --now turing-smart-screen-python.service
sudo systemctl enable turing-smart-screen-python-sleep.service    # only if you copied it above
```

To manage it:

- **Status and logs:** `systemctl status turing-smart-screen-python` and `journalctl -u turing-smart-screen-python -f`
- **Stop or restart:** `sudo systemctl stop turing-smart-screen-python` or `sudo systemctl restart turing-smart-screen-python`. Restart it after you change the settings.

### Uninstall

```bash
sudo systemctl disable --now turing-smart-screen-python.service turing-smart-screen-python-sleep.service
sudo rm /etc/systemd/system/turing-smart-screen-python.service /etc/systemd/system/turing-smart-screen-python-sleep.service
sudo systemctl daemon-reload
rm -rf ~/turing-smart-screen-python
```

## Windows

You need Python 3.12 or 3.13 from python.org, with **Add python.exe to PATH** ticked, and [Git for Windows](https://git-scm.com).

### Install

In PowerShell:

```powershell
cd $HOME
git clone https://github.com/s-a-tanjim/turing-smart-screen-python
cd turing-smart-screen-python
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt

.\venv\Scripts\python configure.py   # choose screen model and theme, then "Save settings"
```

Install autostart. Run this in **PowerShell opened as Administrator**, in the same folder:

```powershell
powershell -ExecutionPolicy Bypass -File tools\windows-autostart\install-autostart.ps1
```

After this, the monitor:

- starts at every logon, with admin rights (needed for the CPU temperature and other sensors) and without a window
- is restarted whenever it stops on its own, for example when the screen is unplugged
- stays stopped when you choose **Exit** in its tray icon. Start it again with `Start-ScheduledTask "Turing Smart Screen"`, or by logging on again
- picks up new settings: choose **Configure** in the tray icon, then **Save and run**

Its log is `supervisor.log`, and the program's own log is `log.log`, both in the repository folder.

### Uninstall

First choose **Exit** in the tray icon. Then run this in PowerShell as Administrator:

```powershell
cd $HOME\turing-smart-screen-python
powershell -ExecutionPolicy Bypass -File tools\windows-autostart\install-autostart.ps1 -Uninstall
cd $HOME
Remove-Item -Recurse -Force turing-smart-screen-python
```