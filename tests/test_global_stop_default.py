# =============================================================================
# HYDRA-UMC-BRIDGE-PRINTER3D - Regression: obeying the global stop is the factory setting
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""With nothing configured the bridge follows the announcement of the global stop; 0, false, no or off switches it off; starting while the stop is already announced is safe.

Run against stand-ins only: no machine, broker or vehicle is involved.
"""

import copy
import logging
import os
import unittest
from unittest import mock

from hydra_umc_sdk.global_stop import DEFAULT_TOPIC

from hydra_umc_bridge_printer3d.mqtt_transport import global_stop_settings_from_environment
from hydra_umc_sdk.bridge_contract import JobPhase
from hydra_umc_bridge_printer3d.mqtt_transport import MessageDispatcher
from hydra_umc_bridge_printer3d.service import parse_config
from test_global_stop import FakeMessage, SAFE_STOP, answer, job, make_bridge, stopped_by_the_guard
from test_service import MINIMAL

ENVIRONMENT = "HYDRA_UMC_PRINTER3D_GLOBAL_STOP"


def from_environment(value):
    with mock.patch.dict(os.environ):
        for name in (ENVIRONMENT, ENVIRONMENT + "_STRICT", ENVIRONMENT + "_TOPIC"):
            os.environ.pop(name, None)
        if value is not None:
            os.environ[ENVIRONMENT] = value
        return global_stop_settings_from_environment()


class FactorySwitchTests(unittest.TestCase):
    def test_nothing_set_or_not_a_word_for_off_obeys_the_stop(self) -> None:
        for value in (None, "", "1", "true", "yes", "on", "offf"):
            with self.subTest(value=value):
                settings = from_environment(value)
                self.assertTrue(settings.enabled)
                self.assertFalse(settings.strict)
                self.assertEqual(settings.topic, DEFAULT_TOPIC)

    def test_the_words_for_off_switch_it_off(self) -> None:
        for value in ("0", "false", "no", "off", " OFF ", "False"):
            with self.subTest(value=value):
                self.assertFalse(from_environment(value).enabled)


def default_bridge():
    with mock.patch.dict(os.environ):
        os.environ.pop(ENVIRONMENT, None)
        return make_bridge(None)


class FactoryBridgeTests(unittest.TestCase):
    def test_a_bridge_built_with_nothing_set_refuses_during_a_stop_that_was_already_there(self) -> None:
        bridge = default_bridge()
        self.assertTrue(bridge.global_stop.enabled)
        dispatcher = MessageDispatcher(bridge)
        self.addCleanup(dispatcher.close)
        dispatcher.on_message(None, None, FakeMessage(DEFAULT_TOPIC, SAFE_STOP, True))  # the retained announcement at start
        refused = answer(bridge, "job", job(JobPhase.LOAD))
        self.assertTrue(stopped_by_the_guard(refused), refused)

    def test_where_nobody_announces_a_stop_nothing_is_refused_by_it(self) -> None:
        bridge = default_bridge()
        self.assertFalse(stopped_by_the_guard(answer(bridge, "job", job(JobPhase.LOAD))))

    def test_hearing_the_stop_sends_no_request_to_the_printer(self) -> None:
        bridge = default_bridge()
        dispatcher = MessageDispatcher(bridge)
        self.addCleanup(dispatcher.close)
        with mock.patch("socket.create_connection", side_effect=AssertionError("the printer was contacted")) as connect:
            dispatcher.on_message(None, None, FakeMessage(DEFAULT_TOPIC, SAFE_STOP, True))
        connect.assert_not_called()
        self.assertTrue(bridge.global_stop.blocks())


class ServiceFileTests(unittest.TestCase):
    def test_a_file_that_does_not_name_the_stop_obeys_it(self) -> None:
        self.assertTrue(parse_config(copy.deepcopy(MINIMAL)).global_stop.enabled)

    def test_a_file_can_switch_it_off(self) -> None:
        data = copy.deepcopy(MINIMAL)
        data["global_stop"] = {"enabled": False}
        self.assertFalse(parse_config(data).global_stop.enabled)


class SwitchedOffWarningTests(unittest.TestCase):
    def start(self, value: str) -> list[str]:
        with mock.patch.dict(os.environ, {ENVIRONMENT: value}):
            with self.assertLogs("hydra_umc_bridge_printer3d.mqtt_transport", "WARNING") as logs:
                logging.getLogger("hydra_umc_bridge_printer3d.mqtt_transport").warning("marker")  # assertLogs needs one record when nothing else is said
                make_bridge(None)
        return [line for line in logs.output if "global stop is switched off" in line]

    def test_a_start_with_the_stop_switched_off_says_so_once_and_leaves_it_off(self) -> None:
        lines = self.start("0")
        self.assertEqual(len(lines), 1, lines)
        self.assertIn(ENVIRONMENT, lines[0])

    def test_a_start_that_obeys_the_stop_says_nothing_of_it(self) -> None:
        self.assertEqual(self.start("1"), [])


if __name__ == "__main__":
    unittest.main()
