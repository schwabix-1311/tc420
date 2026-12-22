# TC420 LED Controller Python Library and Command Line Interface

The TC420 is an LED dimmer/controller mainly used for aquarium lighting. It comes with a program called PLED, but PLED is not very well written, runs on Windows only and is not suited to automation.
You can find more information about the device in this [archived copy of an unofficial fan site](https://web.archive.org/web/20201111221135/https://www.tc420.net/).

Adam Wallner reverse engineered the USB protocol of the device and wrote this library and CLI tool, which open up endless possibilities for it. All functions of PLED.exe are implemented.

The library is cross-platform and works wherever [libusb](https://github.com/libusb/libusb) works. It has been tested on **Linux** and **Windows** (version 0.5 on Linux only), and it runs on all kinds of Raspberry Pi.
**macOS** is the exception: the TC420 is a HID device, and macOS does not allow detaching the kernel driver of HID devices, so it is extremely hard to get the library working there in its current form. In theory, it could be rewritten to use hidapi, for which a Python library exists, and would then work on macOS as well. Pull requests are welcome.

The full-featured **CLI** can also serve as a reference for using the library. Use it for automation, or just for fun.

This is the continuation of [Adam Wallner's original project](https://github.com/wallneradam/tc420), which has been archived. Please report issues [here](https://github.com/schwabix-1311/tc420/issues).

## Changes in 0.5 (December 2026)

- Works with current versions of `click`; 0.2.1 failed with `'Group' object has no attribute 'resultcallback'`
- Fewer USB timeouts when several commands are sent in a row, e.g. for modes with many steps
- Support for several TC420 devices on one computer: `tc420 device <index> ...`, or `TC420(dev_index=...)` in Python
- Windows: no longer fails when detaching the kernel driver
- The udev rule grants access to all users, not only to the *plugdev* group
- `TC420.time_sync(date)` uses the given date; previously it always sent the current time
- `play`: jump steps reach their exact value; previously a jump to 0 left the channel on at 1%
- `play`: names with 7 or 8 characters work
- `mode`: bank 64 is rejected, as 63 is the highest valid bank
- Requires Python 3.9 or newer

## Possibilities / ideas

- Program your device with shell scripts, batch files or Python programs
- Run scenes immediately, e.g. impress your guests with a sunset or sunrise at the click of a button
- Access the device remotely, e.g. through a Raspberry Pi Zero W
- Write a web or mobile application to start scenes or to modify the programs on the device
- Use different color themes for sunny, rainy or cloudy days, based on online weather data
- Simulate the real sunrise and sunset of each day, using a sunrise/sunset database
- ...

## Installation

### Linux

- Install the library. Recent distributions only allow this inside a virtual environment, see [From source](#from-source) for how to create one:
```bash
pip3 install tc420
```
- Install libusb if it is not installed yet. On Raspberry Pi OS it is installed by default.
- Create a *plugdev* group if it does not exist. All Debian-based distributions have it by default.
- Allow access to the device with this udev rule: [99-tc420.rules](https://raw.githubusercontent.com/schwabix-1311/tc420/main/etc/udev/rules.d/99-tc420.rules).
As root, copy it to */etc/udev/rules.d/*, then unplug the device and plug it in again.
- Add yourself to the *plugdev* group, then log out and back in:
```bash
sudo adduser your_user_name plugdev
```

### Windows

- Install Python 3.9 or newer if it is not installed yet: https://docs.python.org/3/using/windows.html
- Install the library:
```
pip install tc420
```
- Install the latest libusb, which is a bit tricky. [This Stack Overflow answer](https://stackoverflow.com/questions/33972145/pyusb-on-windows-8-1-no-backend-available-how-to-install-libusb/34720024#34720024) worked for Adam.

### From source

These instructions are for Linux. On Windows, you may need to use `python` instead of `python3`, and the environment is activated with `venv\Scripts\activate.bat`.

- Clone the repository from GitHub:
```
git clone https://github.com/schwabix-1311/tc420.git
cd tc420
```
- Create a virtual environment inside the cloned directory:
```
python3 -m venv venv
```
- Activate it:
```
. venv/bin/activate
```
- Install the package and its requirements:
```
pip install -e .
```

The `tc420` command is now available in your virtual environment.

## Usage

Both the library and the CLI tool are documented, and the source code is commented, so you can find all the details there.

### CLI

For a brief overview of all commands, run:
```
tc420 --help
```
For the full description of a command, run `tc420 [command] --help`, e.g.:
```
tc420 mode --help
```
The device must be connected for this.

#### Getting started

To check that everything is working, synchronize the clock:
```
tc420 time-sync
```
Or run the demo, which randomly fades all channels in and out:
```
tc420 demo
```

If something does not work, libusb is probably not installed correctly, or you do not have permission to access the device.
