"""
/**
 * @file HdmiCECSource_Curl.py
 * @brief HdmiCecSource JSON-RPC curl command library.
 *
 * @testcase HdmiCECSource_Curl
 * @details Central library of curl command argument lists for every
 *          org.rdk.HdmiCecSource JSON-RPC method exercised by the test suite.
 *          Each command is a list suitable for subprocess.run() (no shell), built
 *          from a single JSON payload so quoting is always valid.
 *
 * @note Parameter names below follow the HdmiCecSource plugin interface. If a
 *       target build exposes different JSON-RPC parameter spelling, adjust the
 *       commands here (single source of truth) rather than the test cases.
 */
"""

import json

from utils import WPEFRAMEWORK_JSONRPC_URL

CALLSIGN = "org.rdk.HdmiCecSource"


def _curl(method, params=None, timeout=5, request_id=42):
    """Build a curl command list for a HdmiCecSource JSON-RPC method."""
    payload = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": f"{CALLSIGN}.{method}",
    }
    if params is not None:
        payload["params"] = params

    # Use json.dumps to guarantee valid JSON; the list form avoids shell quoting.
    return [
        "curl",
        "--max-time", str(timeout),
        "--header", "Content-Type: application/json",
        "--request", "POST",
        "--data", json.dumps(payload),
        WPEFRAMEWORK_JSONRPC_URL,
    ]


# ---------------------------------------------------------------------------
# Getters (safe, no side effects)
# ---------------------------------------------------------------------------
get_device_list = _curl("getDeviceList")
get_enabled = _curl("getEnabled")
get_osd_name = _curl("getOSDName")
get_otp_enabled = _curl("getOTPEnabled")
get_vendor_id = _curl("getVendorId")
get_active_source_status = _curl("getActiveSourceStatus")


# ---------------------------------------------------------------------------
# Setters / actions
# ---------------------------------------------------------------------------
send_standby_message = _curl("sendStandbyMessage")
perform_otp_action = _curl("performOTPAction", timeout=8)
send_key_press_event = _curl(
    "sendKeyPressEvent",
    params={"logicalAddress": 0, "keyCode": 65},
)
set_enabled_true = _curl("setEnabled", params={"enabled": True})
set_enabled_false = _curl("setEnabled", params={"enabled": False}, timeout=8)
set_osd_name = _curl("setOSDName", params={"name": "Sky TV"})
set_otp_enabled_true = _curl("setOTPEnabled", params={"enabled": True})
set_otp_enabled_false = _curl("setOTPEnabled", params={"enabled": False})
set_vendor_id = _curl("setVendorId", params={"vendorid": "0x0019FB"})


# ---------------------------------------------------------------------------
# Negative / malformed variants (wrong param keys) for robustness tests
# ---------------------------------------------------------------------------
set_vendor_id_invalid = _curl("setVendorId", params={"vllendorid": "0x0019FB"})
set_otp_enabled_invalid = _curl("setOTPEnabled", params={"ennable": True})
set_osd_name_invalid = _curl("setOSDName", params={"nnamme": "Sky TV"})
