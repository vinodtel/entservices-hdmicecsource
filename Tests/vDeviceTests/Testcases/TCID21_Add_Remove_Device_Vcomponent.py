"""
/**
 * @file TCID21_Add_Remove_Device_Vcomponent.py
 * @brief L2 HDMI CEC functional testcase.
 *
 * @testcase TCID21_Add_Remove_Device_Vcomponent
 * @details Validates the 'TCID21_Add_Remove_Device_Vcomponent' HDMI CEC behavior through JSON-RPC and/or vComponent command flow.
 *          Adds devices (ROKU, FireTV, Stream1, Stream-2) to HDMI ports 0-3 sequentially,
 *          verifying each device appears in getDeviceList response. Then removes each device
 *          and verifies they are no longer in the response.
 *
 * @precondition
 *  - Required plugin is active and reachable via JSON-RPC endpoint.
 *  - Target environment is ready for HDMI CEC emulation/command execution.
 *
 * @dependencies
 *  - utils.py
 *  - HdmiCECSource_Curl.py
 *  - SuiteManager.py
 *  - vcomponent_configurations/hdmicec/commands/*.yaml (for emulation-based scenarios)
 *
 * @expected_result
 *  - Each device is successfully added and reflected in getDeviceList.
 *  - Each device is successfully removed and no longer present in getDeviceList.
 *
 * @pass_criteria
 *  - All devices added/removed and verified in device list responses.
 *
 * @failure_criteria
 *  - Device not reflected after add, device still present after remove, or testcase returns False.
 */
"""


import time
import os
import json
from utils import (
    send_curl_command,
    log_info,
    log_success,
    log_error,
    log_warning,
    add_device,
    report_physical_addr,
    update_device_status,
    remove_device,
    set_OSD,
    LA_DEVICETYPE
)
import HdmiCECSource_Curl as HdmiCecSourceApis


def _get_device_list():
    """Call getDeviceList API and return parsed result dict, or None on error."""
    curl_response = send_curl_command(HdmiCecSourceApis.get_device_list)

    if not curl_response or curl_response.startswith("< No response"):
        log_error("✖ No response from getDeviceList")
        return None

    try:
        body = json.loads(curl_response)
        result = body.get("result", {})
        if result.get("success") is not True:
            log_error("✖ getDeviceList returned unsuccessful result")
            return None
        return result
    except json.JSONDecodeError as exc:
        log_error(f"✖ Invalid JSON response from getDeviceList: {exc}")
        return None


def _device_in_list(device_list, device_name):
    """Check if a device name is present in the device list."""
    if not isinstance(device_list, list):
        return False
    return any(dev.get("osdName") == device_name for dev in device_list)


def run_test():
    start_time = time.perf_counter()

    devices_to_test = [
        {"name": "ROKU", "port": 0, "la_index": 3},
        {"name": "FireTV", "port": 1, "la_index": 4},
        {"name": "Stream1", "port": 2, "la_index": 8},
        {"name": "Stream2", "port": 3, "la_index": 11},
    ]

    # Phase 1: Add devices and verify they appear in getDeviceList
    log_info("=" * 60)
    log_info("Phase 1: Adding devices and verifying in getDeviceList")
    log_info("=" * 60)

    for device in devices_to_test:
        device_name = device["name"]
        port = device["port"]
        la_index = device["la_index"]

        log_info(f"\n[Device {device_name}] Adding to HDMI port {port}...")

        try:
            device_type = LA_DEVICETYPE[la_index]["device_type"]
            la = LA_DEVICETYPE[la_index]["LA"]

            add_success = add_device(device_name, "VTV", device_type, port)
            if not add_success:
                log_error(f"✖ Failed to add device {device_name}")
                return False

            log_success(f"✔ Device {device_name} added successfully")
            report_physical_addr(la, port)
            set_OSD(la, device_name)

        except Exception as exc:
            log_error(f"✖ Exception while adding device {device_name}: {exc}")
            return False

        time.sleep(1)
        update_device_status(device_name, "on")

        log_info(f"[Device {device_name}] Verifying in getDeviceList...")
        result = _get_device_list()
        if result is None:
            log_error(f"✖ Failed to get device list after adding {device_name}")
            return False

        device_list = result.get("deviceList", [])
        if _device_in_list(device_list, device_name):
            log_success(f"✔ Device {device_name} verified in getDeviceList")
            log_warning(f"   Current device count: {result.get('numberofdevices', 'N/A')}")
            log_warning(f"   Device list: {json.dumps(device_list, indent=2)}")
        else:
            log_error(f"✖ Device {device_name} NOT found in getDeviceList after adding")
            log_warning(f"   Device list: {json.dumps(device_list, indent=2)}")
            return False

        time.sleep(1)

    log_success("\n✔ Phase 1 complete: All devices added and verified")

    # Phase 2: Remove devices and verify they are no longer in getDeviceList
    log_info("\n" + "=" * 60)
    log_info("Phase 2: Removing devices and verifying NOT in getDeviceList")
    log_info("=" * 60)

    for device in devices_to_test:
        device_name = device["name"]

        log_info(f"\n[Device {device_name}] Removing from HDMI...")

        try:
            remove_success = remove_device(device_name)
            if not remove_success:
                log_error(f"✖ Failed to remove device {device_name}")
                return False

            log_success(f"✔ Device {device_name} removed successfully")

        except Exception as exc:
            log_error(f"✖ Exception while removing device {device_name}: {exc}")
            return False

        time.sleep(1)

        log_info(f"[Device {device_name}] Verifying NOT in getDeviceList...")
        result = _get_device_list()
        if result is None:
            log_error(f"✖ Failed to get device list after removing {device_name}")
            return False

        device_list = result.get("deviceList", [])
        if not _device_in_list(device_list, device_name):
            log_success(f"✔ Device {device_name} verified REMOVED from getDeviceList")
            log_warning(f"   Current device count: {result.get('numberofdevices', 'N/A')}")
        else:
            log_error(f"✖ Device {device_name} still found in getDeviceList after removing")
            log_warning(f"   Device list: {json.dumps(device_list, indent=2)}")
            return False

        time.sleep(1)

    log_success("\n✔ Phase 2 complete: All devices removed and verified")

    elapsed_time = time.perf_counter() - start_time
    msg = "TCID21_Add_Remove_Device_Vcomponent: All devices added/removed and verified ✅"
    if os.environ.get("HDMICEC_TIMING_ENABLED"):
        log_success(f"{msg} time consumed: {elapsed_time:.3f}s")
    else:
        log_success(msg)
    return True
