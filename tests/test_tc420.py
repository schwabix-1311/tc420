"""
Tests with a simulated USB device, no TC420 needed:
    python3 -m unittest discover -s tests
"""
import unittest
from datetime import datetime
from unittest import mock

import usb.core
from click.testing import CliRunner

from tc420.__main__ import cmd_group
from tc420.tc420 import NoDeviceFoundError, PlayInitPacket, TC420

TIME_SYNC, MODE_INIT, MODE_STEP = 0x11, 0x12, 0x13
MODE_STEPS_STOP, MODE_STOP, MODE_CLEAR_ALL = 0x01, 0x02, 0x03
PLAY_INIT, PLAY_SET = 0x15, 0x16

STEPS = ["-s", "08:00", "0", "0", "0", "0", "0",
         "-s", "09:00", "100", "50", "0", "-1", "-71"]


class FakeDevice:
    """ Records the packets it receives """

    def __init__(self, port_number):
        self.port_number = port_number
        self.sent = []
        self.claimed_by = None

    def commands(self):
        return [p[2] for p in self.sent]


class FakeHandle:
    """
    What usb.core.find() returns: one connection to a device, answers each packet with OK.
    Like pyusb, it claims the device on first use and keeps it until disposed.
    """
    bus = 1
    parent = None

    def __init__(self, device):
        self.device = device
        self.port_number = device.port_number

    def dispose(self):
        if self.device.claimed_by is self:
            self.device.claimed_by = None

    def is_kernel_driver_active(self, _):
        return False

    def __getitem__(self, _):
        return {(0, 0): [self, self]}  # config -> interface -> in/out endpoint

    def write(self, packet, timeout=None):
        if self.device.claimed_by not in (None, self):
            raise usb.core.USBError("Resource busy", errno=16)
        self.device.claimed_by = self
        self.device.sent.append(bytes(packet))
        # A real TC420 answers with 2 if play mode's data is longer than 8 bytes
        self.status = 2 if packet[2] == PLAY_INIT and packet[4] > 8 else 1

    def read(self, size, timeout=None):
        return bytearray([0, 0, 0, 0, self.status] + [0] * (size - 5))


class TC420TestCase(unittest.TestCase):
    def setUp(self):
        # deliberately not in the order of their USB ports
        self.devices = [FakeDevice(3), FakeDevice(1)]

        def find(find_all=False, **_):
            if find_all:
                return iter([FakeHandle(d) for d in self.devices])
            return FakeHandle(self.devices[0]) if self.devices else None

        for target, fake in (("usb.core.find", find),
                             ("usb.util.dispose_resources", FakeHandle.dispose)):
            patcher = mock.patch(target, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def cli(self, *args, exit_code=0):
        result = CliRunner().invoke(cmd_group, args)
        self.assertEqual(result.exit_code, exit_code, result.output)
        return result


class TestLibrary(TC420TestCase):
    def test_time_sync_uses_given_date(self):
        self.assertTrue(TC420().time_sync(datetime(2001, 2, 3, 4, 5, 6)))
        packet = self.devices[0].sent[0]
        self.assertEqual(packet[2], TIME_SYNC)
        self.assertEqual(list(packet[5:12]), [0x07, 0xd1, 2, 3, 4, 5, 6])

    def test_time_sync_defaults_to_now(self):
        TC420().time_sync()
        packet = self.devices[0].sent[0]
        self.assertAlmostEqual(packet[5] * 256 + packet[6], datetime.now().year, delta=1)

    def test_device_index_follows_usb_port(self):
        self.assertEqual(TC420(dev_index=0).dev.port_number, 1)
        self.assertEqual(TC420(dev_index=1).dev.port_number, 3)

    def test_missing_device(self):
        with self.assertRaises(NoDeviceFoundError):
            TC420(dev_index=2)
        self.devices.clear()
        with self.assertRaises(NoDeviceFoundError):
            TC420()

    def test_play_jump_ends_at_exact_value(self):
        # jump values are shifted by one: -1 is 0%, -101 is 100%
        steps = [(0.02, -1, -101, 50, 0, -31)]
        reported = []
        TC420().play("test", adapter=lambda i: steps[i] if i < len(steps) else None,
                     onchange_callback=lambda i, t, ch: reported.append(list(ch)))
        self.assertEqual(self.devices[0].sent[-1][2], PLAY_SET)
        self.assertEqual(list(self.devices[0].sent[-1][6:11]), [0, 100, 50, 0, 30])
        self.assertEqual(reported[-1], [0, 100, 50, 0, 30])

    def test_play_fades_from_jump_value(self):
        # after a jump to 100%, the following fade to 100% must not dip
        steps = [(0.02, -101, 0, 0, 0, 0), (0.05, 100, 0, 0, 0, 0)]
        TC420().play("test", adapter=lambda i: steps[i] if i < len(steps) else None)
        values = {p[6] for p in self.devices[0].sent if p[2] == PLAY_SET}
        self.assertEqual(values, {100})


    def test_play_name_length(self):
        for name in ("T", "aquaPi", "Testing", "Testing8"):
            with self.subTest(name=name):
                self.assertTrue(TC420().send(PlayInitPacket(name)))
                packet = self.devices[0].sent[-1]
                self.assertEqual(packet[5:5 + len(name)], name.encode())
                self.devices[0].claimed_by = None
        with self.assertRaises(AssertionError):
            PlayInitPacket("Testing89")

    def test_play_init_packet_of_short_names(self):
        self.assertEqual(PlayInitPacket("aquaPi")()[:14], b"\x55\xaa\x15\x00\x08aquaPi\x00\x7f\x00")


class TestCli(TC420TestCase):
    def test_time_sync(self):
        self.cli("time-sync")
        self.assertEqual(self.devices[0].commands(), [TIME_SYNC])

    def test_select_device(self):
        self.cli("device", "1", "time-sync", "device", "0", "time-sync")
        self.assertEqual(self.devices[0].commands(), [TIME_SYNC])
        self.assertEqual(self.devices[1].commands(), [TIME_SYNC])
        self.cli("device", "5", exit_code=1)

    def test_reselect_device_in_use(self):
        # port 3 is the default device and also has index 1
        self.cli("time-sync", "device", "1", "time-sync", "device", "0", "time-sync",
                 "device", "1", "time-sync")
        self.assertEqual(self.devices[0].commands(), [TIME_SYNC] * 3)
        self.assertEqual(self.devices[1].commands(), [TIME_SYNC])

    def test_chained_modes(self):
        self.cli("time-sync", "mode", "-n", "one", *STEPS, "mode", "-n", "two", *STEPS)
        one_mode = [MODE_INIT, MODE_STEP, MODE_STEP, MODE_STEPS_STOP]
        self.assertEqual(self.devices[0].commands(),
                         [TIME_SYNC] + one_mode + one_mode + [MODE_STOP])
        inits = [p for p in self.devices[0].sent if p[2] == MODE_INIT]
        self.assertEqual([p[5] for p in inits], [0, 1])  # automatic bank numbers
        step = [p for p in self.devices[0].sent if p[2] == MODE_STEP][1]
        # hour, minute, 5 channels, jump flags of CH4 + CH5
        self.assertEqual(list(step[5:13]), [9, 0, 100, 50, 0, 0, 70, 0b11000])

    def test_bank_range(self):
        self.cli("mode", "-n", "x", "-b", "63", *STEPS)
        self.cli("mode", "-n", "x", "-b", "64", *STEPS, exit_code=2)

    def test_clear_all_modes(self):
        self.cli("clear-all-modes")
        self.assertEqual(self.devices[0].commands(), [MODE_CLEAR_ALL])

    def test_play(self):
        self.cli("play", "-n", "x", "-s", "0.02", "10", "20", "30", "40", "50")
        commands = self.devices[0].commands()
        self.assertEqual((commands[0], commands[-1]), (PLAY_INIT, MODE_STOP))
        self.assertEqual(list(self.devices[0].sent[-2][6:11]), [10, 20, 30, 40, 50])


if __name__ == "__main__":
    unittest.main()
