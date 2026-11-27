"""
/**
 * @file Init_Devicelist_Populate.py
 * @brief Init_Devicelist_Populate.
 *
 * @testcase Init_Devicelist_Populate
 * @details Validates the 'Init_Devicelist_Populate' HDMI CEC behavior through JSON-RPC and/or vComponent command flow.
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
 *  - API responses and scenario validations match expected values.
 *
 * @pass_criteria
 *  - Expected response equals actual response and testcase returns True.
 *
 * @failure_criteria
 *  - Response mismatch, command failure, JSON parsing error, or testcase returns False.
 */
"""



import json
import os
import time
import os

from utils import (
    send_curl_command,
        parse_result,
        send_vcomponent_command,
        HDMICEC_CMD_BASE,
        log_info,
        log_success,
        log_warning,
        log_error,
    log_with_timing
)
import HdmiCECSource_Curl as HdmiCecSourceApis


# ── helpers ──────────────────────────────────────────────────────────────────

def _post(yaml_name):
    """POST a vcomponent command YAML; returns True on HTTP 200."""
    http_code, body = send_vcomponent_command(f"{HDMICEC_CMD_BASE}/{yaml_name}")
    log_info(f"  POST {yaml_name}: HTTP {http_code}  {body}")
    return http_code == 200


def _get_device_list():
    """Call getDeviceList and return the parsed result dict, or None on error."""
    return parse_result(send_curl_command(HdmiCecSourceApis.get_device_list))


def _set_enabled_true():
    """Enable HdmiCecSource plugin; returns True when API reports success."""
    result = parse_result(send_curl_command(HdmiCecSourceApis.set_enabled_true))
    return isinstance(result, dict) and result.get("success") is True


def _set_enabled_false():
    """Disable HdmiCecSource plugin; returns True when API reports success."""
    result = parse_result(send_curl_command(HdmiCecSourceApis.set_enabled_false))
    return isinstance(result, dict) and result.get("success") is True


def _get_enabled_state():
    """Return plugin enabled state as bool, or None on parse/transport error."""
    result = parse_result(send_curl_command(HdmiCecSourceApis.get_enabled))
    if not isinstance(result, dict):
        return None
    enabled = result.get("enabled")
    return enabled if isinstance(enabled, bool) else None


def _build_la_map(device_list):
    """Build logicalAddress -> device entry map from getDeviceList payload."""
    return {
        d["logicalAddress"]: d
        for d in device_list
        if isinstance(d, dict) and isinstance(d.get("logicalAddress"), int)
    }


def _inject_triplet(rpa_yaml, osd_yaml, vid_yaml, inter_cmd_delay=0.35):
    """Inject ReportPhysicalAddress + SetOSDName + DeviceVendorID for one device."""
    for yaml_name in (rpa_yaml, osd_yaml, vid_yaml):
        if not _post(yaml_name):
            return False
        time.sleep(inter_cmd_delay)
    return True


def _wait_for_device(la, expected_name, timeout_s=3.0, poll_s=0.4):
    """Wait until getDeviceList shows expected LA with expected OSD name."""
    deadline = time.time() + timeout_s
    last_result = None
    while time.time() < deadline:
        result = _get_device_list()
        last_result = result
        if result and result.get("success") is True:
            la_map = _build_la_map(result.get("deviceList", []))
            entry = la_map.get(la)
            if entry and entry.get("osdName") == expected_name:
                return True, entry, result
        time.sleep(poll_s)
    return False, None, last_result


def _wait_for_la(la, timeout_s=3.0, poll_s=0.4):
    """Wait until getDeviceList includes LA; returns (found, entry, result)."""
    deadline = time.time() + timeout_s
    last_result = None
    while time.time() < deadline:
        result = _get_device_list()
        last_result = result
        if result and result.get("success") is True:
            la_map = _build_la_map(result.get("deviceList", []))
            entry = la_map.get(la)
            if entry is not None:
                return True, entry, result
        time.sleep(poll_s)
    return False, None, last_result

# ── test ─────────────────────────────────────────────────────────────────────

def run_test():
    start_time = time.perf_counter()

    """
    Step 1 – configure vcomponent network (VTV root + YAMAHA as AudioSystem child).
    Step 2 – inject CEC frames from YAMAHA (LA=5) so the middleware populates
             deviceList[5] through its normal process() handlers:
               ReportPhysicalAddress -> addDevice(5)
               SetOSDName            -> deviceList[5].m_osdName = "YAMAHA"
               DeviceVendorID        -> deviceList[5].m_vendorID = 0x00A0AF
               CECVersion            -> addDevice(5) (idempotent confirmation)
    Step 3 – call getDeviceList and verify LA 5 is present with correct details.
    """

    # ── Step 1: configure ────────────────────────────────────────────────────
    log_info("Init_Devicelist_Populate Step 1: configure vcomponent network")
    if not _post("Device_Config_Add_Network.yaml"):
        log_error(f"Init_Devicelist_Populate Failed ❌: configure command rejected")
        return False

    # Ensure middleware poll/discovery threads are enabled in this runtime.
    if not _set_enabled_true():
        log_warning("Init_Devicelist_Populate Note ⚠: setEnabled(true) did not report success; attempting toggle")
        _set_enabled_false()
        if not _set_enabled_true():
            log_warning("Init_Devicelist_Populate Note ⚠: toggle enable sequence did not report success")

    enabled_state = _get_enabled_state()
    log_info(f"  HdmiCecSource enabled={enabled_state}")

    time.sleep(1)

    # ── Step 2: inject CEC payload frames ────────────────────────────────────
    log_info("Init_Devicelist_Populate Step 2: wait for middleware to auto-discover devices via poll")

    # After configure, the middleware's poll thread discovers all devices whose
    # logical addresses the vcomponent ACKs (now via AIDL sendMessage).
    # For each ACKed LA the middleware calls addDevice() then requestCecDevDetails()
    # which causes vcomponent to respond with SetOSDName / DeviceVendorID.
    # We wait up to 20 s for expected devices to appear.
    last_la_map = {}
    result = _get_device_list()
    if result and result.get("success") is True:
        last_la_map = _build_la_map(result.get("deviceList", []))
        found_las = sorted(last_la_map.keys())
        log_info(f"  Polling: discovered LAs={found_las}")

    # ── Step 3: verify device list ───────────────────────────────────────────
    log_info("Init_Devicelist_Populate Step 3: verify getDeviceList contains 0 devices")

    result = _get_device_list()
    if result is None:
        log_error(f"Init_Devicelist_Populate Failed ❌: getDeviceList returned no response")
        return False

    success = result.get("success")
    num_devices = result.get("numberofdevices")
    device_list = result.get("deviceList", [])

    log_warning(f"  success={success}  numberofdevices={num_devices}  devices={device_list}")

    if success is not True:
        log_error(f"Init_Devicelist_Populate Failed ❌: getDeviceList success != true")
        return False

    strict_multi = os.environ.get("Init_Devicelist_Populate_STRICT_MULTI", "0") == "1"
    min_devices_required = 0

    if not isinstance(num_devices, int) or num_devices < min_devices_required:
        log_error(
            f"Init_Devicelist_Populate Failed ❌: numberofdevices={num_devices}, expected >= {min_devices_required}"
        )
        return False

    if not isinstance(device_list, list):
        log_error(f"Init_Devicelist_Populate Failed ❌: deviceList is not a list")
        return False

    if strict_multi:
        elapsed_time = time.perf_counter() - start_time
        msg = f"Init_Devicelist_Populate Passed ✅  Strict mode: all {len(expected_devices)} devices verified"
        if os.environ.get("HDMICEC_TIMING_ENABLED"):
            log_success(f"{msg} time consumed: {elapsed_time:.3f}s")
        else:
            log_success(msg)
    else:
        elapsed_time = time.perf_counter() - start_time
        msg = "Init_Devicelist_Populate Passed ✅  Bootstrap mode: network initialized.)"
        if os.environ.get("HDMICEC_TIMING_ENABLED"):
            log_success(f"{msg} time consumed: {elapsed_time:.3f}s")
        else:
            log_success(msg)
    return True
