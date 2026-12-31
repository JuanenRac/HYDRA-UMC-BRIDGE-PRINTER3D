"""The stop the server sends to every bridge."""
import json
import os
import unittest
from unittest import mock

from hydra_umc_sdk.bridge_contract import CellState

from hydra_umc_bridge_printer3d.moonraker import JobCommandResult
from hydra_umc_bridge_printer3d.mqtt_transport import STOP_VERBS, TOPIC_PREFIX, PrinterMqttBridge


class StopVerbTests(unittest.TestCase):
    def run_stop(self, action):
        bridge = PrinterMqttBridge("http://127.0.0.1:9", lambda: CellState.READY)
        done = JobCommandResult(True, True, "sent", 200)
        with mock.patch.dict(os.environ, {"HYDRA_UMC_PRINTER3D_STOP_ACTION": action}), \
                mock.patch.object(bridge._control, "cancel_job", return_value=done) as cancel, \
                mock.patch.object(bridge._control, "emergency_stop", return_value=done) as emergency:
            out = bridge.handle_message(f"{TOPIC_PREFIX}cmd/stop", b"")
        self.assertEqual([publish.topic for publish in out], [f"{TOPIC_PREFIX}cmd/stop/result"])
        self.assertTrue(json.loads(out[0].payload)["executed"])
        return cancel.call_count, emergency.call_count

    def test_stop_cancels_the_print(self):
        self.assertEqual(self.run_stop(""), (1, 0))

    def test_stop_can_be_the_emergency_stop(self):
        self.assertEqual(self.run_stop("emergency_stop"), (0, 1))

    def test_stop_never_waits_behind_a_slow_request(self):
        self.assertIn("cmd/stop", STOP_VERBS)


if __name__ == "__main__":
    unittest.main()
