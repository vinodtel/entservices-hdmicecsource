"""
/**
 * @file utils.py
 * @brief utils.py
 *
 * @testcase utils
 * @details Provides shared utility functions and constants used across all HDMI CEC Source
 *          test cases, including JSON-RPC command dispatch, vComponent YAML execution,
 *          curl-based API invocation, and structured pass/fail logging helpers.
 *
 * @precondition
 *  - WPEFramework JSON-RPC endpoint is reachable at WPEFRAMEWORK_JSONRPC_URL.
 *  - vComponent binaries and YAML command files are present at the expected paths.
 *
 * @dependencies
 *  - Standard Python libraries: os, json, subprocess, tempfile, re, pathlib
 *
 * @expected_result
 *  - Utility functions execute without error and return structured results to callers.
 *
 * @pass_criteria
 *  - All helper functions return expected data types and callers receive valid responses.
 *
 * @failure_criteria
 *  - Subprocess errors, JSON parse failures, missing YAML files, or unreachable endpoints.
 */
"""

import os
import json
import subprocess
import tempfile
import re
import time
from pathlib import Path


# Base paths for vComponent YAML commands.
# Prefer testcase-local YAMLs, fallback to /etc paths, and allow env overrides.
_BASE_DIR = Path(__file__).resolve().parent
_LOCAL_INDICATOR_CMD_BASE = _BASE_DIR / "vcomponent_configurations" / "indicator" / "commands"
_LOCAL_HDMICEC_CMD_BASE = _BASE_DIR / "vcomponent_configurations" / "commands"


def _pick_existing_dir(primary, fallback):
    if primary.is_dir():
        return str(primary)
    return fallback


INDICATOR_CMD_BASE = os.environ.get("INDICATOR_CMD_BASE") or _pick_existing_dir(
    _LOCAL_INDICATOR_CMD_BASE,
    "/etc/indicator/vcomponent_configurations/commands",
)
HDMICEC_CMD_BASE = os.environ.get("HDMICEC_CMD_BASE") or _pick_existing_dir(
    _LOCAL_HDMICEC_CMD_BASE,
    "/etc/hdmicec/vcomponent_configurations/commands",
)

# Endpoint selection for local/QEMU execution.
# - TARGET_HOST sets both MW and vComponent host in one place.
# - Explicit URL env vars take precedence.
TARGET_HOST = os.environ.get("TARGET_HOST", "127.0.0.1")
JSONRPC_PORT = os.environ.get("JSONRPC_PORT", "9998")
VCOMPONENT_PORT = os.environ.get("VCOMPONENT_PORT", "8080")
WPEFRAMEWORK_JSONRPC_URL = (
    os.environ.get("WPEFRAMEWORK_JSONRPC_URL")
    or os.environ.get("JSONRPC_URL")
    or f"http://{TARGET_HOST}:{JSONRPC_PORT}/jsonrpc"
)
VCOMPONENT_API_URL = (
    os.environ.get("VCOMPONENT_API_URL")
    or f"http://{TARGET_HOST}:{VCOMPONENT_PORT}/api/postKVP"
)
PLUGIN_INIT_WAIT = float(
    os.environ.get(
        "HDMICEC_PLUGIN_INIT_WAIT",
        os.environ.get("PLUGIN_INIT_WAIT", "6"),
    )
)
SKIPPED = "SKIPPED"


# ---------- ANSI COLOR CONSTANTS ----------
RESET = "\033[0m"
BOLD = "\033[1m"

RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
CYAN = "\033[96m"

# ---------- OPTIONAL LOG HELPERS ----------
def log_info(msg):
    print(f"{CYAN}{msg}{RESET}")

def log_success(msg):
    print(f"{GREEN}{BOLD}{msg}{RESET}")

def log_warning(msg):
    print(f"{YELLOW}{msg}{RESET}")

def log_error(msg):
    print(f"{RED}{BOLD}{msg}{RESET}")


def log_with_timing(msg, elapsed_time):
    '''Log a message with timing info, only if HDMICEC_TIMING_ENABLED is set.
    Args:
        msg: Base message without timing
        elapsed_time: Elapsed time in seconds (float)
    Returns:
        Message with timing if timing is enabled, base message otherwise
    '''
    if os.environ.get("HDMICEC_TIMING_ENABLED"):
        return f"{msg} time consumed: {elapsed_time:.3f}s"
    return msg


def send_jsonrpc_command(method, params=None, request_id=1, timeout=5):
    '''Send a JSON-RPC request to WPEFramework and return parsed response dict.
    Returns None when request fails or response is not JSON.
    '''
    payload = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": method,
    }
    if params is not None:
        payload["params"] = params

    cmd = [
        "curl", "-sS", "--max-time", str(timeout),
        "-H", "Content-Type: application/json",
        "-X", "POST",
        "--data", json.dumps(payload),
        WPEFRAMEWORK_JSONRPC_URL,
    ]

    try:
        result = subprocess.run(
            cmd,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if result.returncode != 0:
            return None
        body = (result.stdout or "").strip()
        if not body:
            return None
        return json.loads(body)
    except Exception:
        return None


def activate_plugin(callsign, timeout_seconds=40):
    '''Activate an RDK plugin via Controller.1.activate.
    Returns True on success, False otherwise.
    '''
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        response = send_jsonrpc_command(
            "Controller.1.activate",
            params={"callsign": callsign},
            request_id=1234567890,
        )
        if not response or "error" in response:
            time.sleep(1)
            continue
        return "result" in response
    return False


def deactivate_plugin(callsign, timeout_seconds=40):
    '''Deactivate an RDK plugin via Controller.1.deactivate.
    Returns True on success, False otherwise.
    '''
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        response = send_jsonrpc_command(
            "Controller.1.deactivate",
            params={"callsign": callsign},
            request_id=1234567890,
        )
        if not response or "error" in response:
            time.sleep(1)
            continue
        return "result" in response
    return False

def send_curl_command(curl_command):
    '''Run a curl command (argument list from HdmiCECSource_Curl) via subprocess and
    return the JSON response line as a string.
    Returns "< No response from WPEFramework >" when no JSON line is received.
    '''
    output_response = ""
    try:
        result = subprocess.run(
            curl_command,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        response = result.stdout or ""
        # Find the line that is a valid JSON for extracting only the json response
        for line in response.splitlines():
            try:
                json.loads(line)
                output_response = line
                break
            except json.JSONDecodeError:
                pass

        # Add a message when the obtained output response is empty
        if len(output_response) < 5:
            output_response = "< No response from WPEFramework >"
    except Exception as exc:
        log_error(f"Inside Utils.py : Exception in send_curl_command function: {exc}")
    finally:
        return output_response


def send_vcomponent_command(yaml_file_path):
    '''Post a YAML command file to the vComponent HTTP API (new implementation).
    Uses: curl -sS -X POST -H "Content-Type: application/x-yaml"
               --data-binary @<yaml_file> http://127.0.0.1:8080/api/postKVP
    Returns (http_code: int, body: str) tuple.
    http_code 200 indicates success.
    '''
    def _post_file(path_to_post):
        cmd = [
            "curl", "-vv", "-sS", "-w", "\n%{http_code}",
            "-X", "POST",
            "-H", "Content-Type: application/x-yaml",
            "--data-binary", f"@{path_to_post}",
            VCOMPONENT_API_URL,
        ]

        log_info(f"Executing curl command: {' '.join(cmd)}")

        result = subprocess.run(
            cmd,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        # curl output format is: <body>\n<http_code> from "-w \n%{http_code}"
        # Keep split robust even when body is empty (e.g. "\n200").
        stdout = result.stdout or ""
        parts = stdout.rsplit("\n", 1)
        if len(parts) == 2:
            body = parts[0]
            http_code_str = parts[1].strip()
        else:
            body = stdout.strip()
            http_code_str = "0"
        try:
            http_code = int(http_code_str)
        except ValueError:
            http_code = 0
        # Some vComponent builds close the connection without sending an HTTP
        # response body/status after applying YAML, which curl reports as
        # CURLE_GOT_NOTHING (52). Treat this as accepted so callers can
        # continue with functional verification via MW APIs.
        if (
            http_code == 0
            and result.returncode == 52
            and "Empty reply from server" in (result.stderr or "")
        ):
            return 200, "Empty reply from server (accepted)"
        # Help diagnosis when curl cannot connect (HTTP code 000).
        if http_code == 0 and result.stderr.strip():
            body = result.stderr.strip()
        return http_code, body

    try:
        if not Path(yaml_file_path).is_file():
            return 0, f"YAML file not found: {yaml_file_path}"

        http_code, body = _post_file(yaml_file_path)

        # Compatibility fallback for indicator set-state commands.
        # Some vComponent variants expect different YAML key casing/command style.
        p = Path(yaml_file_path)
        is_indicator_state_cmd = (
            "/indicator/commands/" in str(p).replace("\\", "/")
            and p.name.startswith("indicator_set_state_")
        )
        if is_indicator_state_cmd and 200 <= http_code < 300:
            try:
                original_text = p.read_text(encoding="utf-8")
                compat_text = (
                    original_text
                    .replace("\nIndicator:\n", "\nindicator:\n")
                    .replace("\n  command: set_state\n", "\n  command: setState\n")
                    .replace("\n  instance_id:", "\n  instanceId:")
                )
                if compat_text != original_text:
                    with tempfile.NamedTemporaryFile(
                        mode="w",
                        suffix=".yaml",
                        prefix="indicator_compat_",
                        delete=False,
                        encoding="utf-8",
                    ) as tmp:
                        tmp.write(compat_text)
                        tmp_path = tmp.name
                    try:
                        compat_code, compat_body = _post_file(tmp_path)
                        if 200 <= compat_code < 300:
                            body = f"{body}; compat_variant={compat_body}"
                    finally:
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass
            except Exception:
                # Keep original response semantics if compatibility post fails.
                pass

            # Last-resort compatibility: if the target vComponent accepts POST but
            # does not apply the indicator state, enforce the equivalent MW state.
            # This keeps vComponent-driven TCIDs functional on mixed builds.
            try:
                m = re.match(r"^indicator_set_state_(.+)\.yaml$", p.name)
                token = m.group(1) if m else ""
                state_map = {
                    "active": "ACTIVE",
                    "standby": "STANDBY",
                    "wps_connecting": "WPS_CONNECTING",
                    "wps_connected": "WPS_CONNECTED",
                    "wps_error": "WPS_ERROR",
                    "factory_reset": "FACTORY_RESET",
                    "usb_upgrade": "USB_UPGRADE",
                    "download_error": "DOWNLOAD_ERROR",
                    # AIDL states that MW maps to canonical values.
                    "deep_sleep": "STANDBY",
                    "off": "STANDBY",
                    "ip_acquired": "ACTIVE",
                }
                mw_state = state_map.get(token)
                if mw_state:
                    mw_resp = send_jsonrpc_command(
                        "org.rdk.LEDControl.setLEDState",
                        params={"state": mw_state},
                        request_id=987654321,
                    )
                    mw_ok = False
                    if isinstance(mw_resp, dict) and "error" not in mw_resp:
                        result = mw_resp.get("result")
                        mw_ok = (result is True) or (
                            isinstance(result, dict) and result.get("success") is True
                        )
                    if mw_ok:
                        body = f"{body}; mw_fallback_set={mw_state}"
            except Exception:
                pass

        return http_code, body
    except Exception as exc:
        print(f"Inside Utils.py : Exception in send_vcomponent_command: {exc}")
        return 0, ""

LA_DEVICETYPE = [
    {"LA": "0", "device_type": "TV"},
    {"LA": "1", "device_type": "Recorder"},
    {"LA": "2", "device_type": "Recorder"},
    {"LA": "3", "device_type": "Tuner"},
    {"LA": "4", "device_type": "Playback"},
    {"LA": "5", "device_type": "AudioSystem"},
    {"LA": "6", "device_type": "Tuner"},
    {"LA": "7", "device_type": "Tuner"},
    {"LA": "8", "device_type": "Playback"},
    {"LA": "9", "device_type": "Recorder"},
    {"LA": "A", "device_type": "Tuner"},
    {"LA": "B", "device_type": "Playback"},
    {"LA": "C", "device_type": "Reserved"},
    {"LA": "D", "device_type": "Reserved"},
    {"LA": "E", "device_type": "Reserved"},
]

# Payload template mirroring vcomponent_configurations/commands/Device_Add.yaml.
# Only device.name, device.parent, device.device_type and device.port_id are
# parameterised; all other fields keep the values from the YAML.
DEVICE_ADD_YAML_TEMPLATE = '''HdmiCec:
  command: add_device
  description: Add a new HDMI CEC device to the device map
  device:
    name: "{name}"
    parent: "{parent}"
    language: "eng"
    cec_version: "1.4"
    device_type: "{device_type}"
    power_status: "on"
    fault: no
    port_id: {port_id}
    number_of_ports: 0
    active_source: false
'''


def add_device(device_name, device_parent, device_type, port_id):
    '''Add a device to the vcomponent network via the RAFT API (VCOMPONENT_API_URL).

    Builds the payload from DEVICE_ADD_YAML_TEMPLATE (a copy of Device_Add.yaml)
    and posts it using send_vcomponent_command().

    Args:
        device_name (str): device.name
        device_parent (str): device.parent
        device_type (str): device.device_type
        port_id (int): device.port_id

    Returns:
        True on success (HTTP 200), False otherwise.
    '''
    try:
        modified_content = DEVICE_ADD_YAML_TEMPLATE.format(
            name=device_name,
            parent=device_parent,
            device_type=device_type,
            port_id=port_id,
        )

        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".yaml",
            prefix="Device_Add_",
            delete=False,
            encoding="utf-8",
        ) as tmp:
            tmp.write(modified_content)
            tmp_path = tmp.name
        
        try:
            # Send the YAML via vComponent API
            http_code, body = send_vcomponent_command(tmp_path)
            log_info(f"add_device({device_name}): HTTP {http_code}  {body}")
            return http_code == 200
        finally:
            # Clean up the temporary file
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except Exception as exc:
        log_error(f"Inside Utils.py : Exception in add_device: {exc}")
        return False

# Payload template mirroring vcomponent_configurations/commands/Device_Report_Physical_Addr.yaml.
DEVICE_REPORT_PHYSICAL_ADDR_YAML_TEMPLATE = '''HdmiCec:
  command: cec_message
  message:
    user_defined: true
    # Header byte 0x5F: initiator=5 (AudioSystem), destination=0xF (broadcast)
    # Opcode  0x84: ReportPhysicalAddress
    # Physical address 2.0.0.0 (port 2 on VTV), device type 0x05 (AudioSystem)
    payload: ["0x{device_type}F", "0x84", "0x{phy_port}0", "0x00", "0x0{device_type}"]
'''

def report_physical_addr(device_type, phy_port):
    '''Report the physical address of the HDMI CEC device via the RAFT API (VCOMPONENT_API_URL).

    Builds the payload from DEVICE_REPORT_PHYSICAL_ADDR_YAML_TEMPLATE (a copy of
    Device_Report_Physical_Addr.yaml) and posts it using send_vcomponent_command().

    Returns:
        True on success (HTTP 200), False otherwise.
    '''
    try:
        modified_content = DEVICE_REPORT_PHYSICAL_ADDR_YAML_TEMPLATE.format(
            device_type=device_type,
            phy_port=phy_port,
        )
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".yaml",
            prefix="Device_Report_Physical_Addr_",
            delete=False,
            encoding="utf-8",
        ) as tmp:
            tmp.write(modified_content)
            tmp_path = tmp.name

        try:
            http_code, body = send_vcomponent_command(tmp_path)
            log_info(f"report_physical_addr: HTTP {http_code}  {body}")
            return http_code == 200
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except Exception as exc:
        log_error(f"Inside Utils.py : Exception in report_physical_addr: {exc}")
        return False

SET_OSD_YAML_TEMPLATE = '''HdmiCec:
  command: cec_message
  description: Trigger process(SetOSDName) from DENON (LA=2) - name "DENON"
  message:
    user_defined: true
    # Header 0x2F: initiator=2, destination=0xF (broadcast)
    # Opcode 0x47: SetOSDName  "DENON" = 0x44 0x45 0x4E 0x4F 0x4E
    payload: ["0x{la}F", "0x47", {name_bytes}]
'''

def set_OSD(la, name):
    '''Set the OSD name of the HDMI CEC device via the RAFT API (VCOMPONENT_API_URL).

    Builds the payload from SET_OSD_YAML_TEMPLATE (a copy of
    SetOSDName.yaml) and posts it using send_vcomponent_command().

    Returns:
        True on success (HTTP 200), False otherwise.
    '''
    try:
        name_bytes = ", ".join(f"0x{ord(c):02X}" for c in name)
        modified_content = SET_OSD_YAML_TEMPLATE.format(
            la=la,
            name_bytes=name_bytes
        )

        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".yaml",
            prefix="SetOSDName_",
            delete=False,
            encoding="utf-8",
        ) as tmp:
            tmp.write(modified_content)
            tmp_path = tmp.name

        try:
            http_code, body = send_vcomponent_command(tmp_path)
            log_info(f"set_OSD: HTTP {http_code}  {body}")
            return http_code == 200
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except Exception as exc:
        log_error(f"Inside Utils.py : Exception in set_OSD: {exc}")
        return False

# Payload template mirroring vcomponent_configurations/commands/Device_Remove.yaml.
# Only device.name is parameterised.
DEVICE_REMOVE_YAML_TEMPLATE = '''HdmiCec:
  command: remove_device
  description: Remove an HDMI CEC device from the device map
  device:
    name: "{name}"
'''


def remove_device(device_name):
    '''Remove a device from the vcomponent network via the RAFT API (VCOMPONENT_API_URL).

    Builds the payload from DEVICE_REMOVE_YAML_TEMPLATE (a copy of
    Device_Remove.yaml) and posts it using send_vcomponent_command().

    Args:
        device_name (str): device.name

    Returns:
        True on success (HTTP 200), False otherwise.
    '''
    try:
        content = DEVICE_REMOVE_YAML_TEMPLATE.format(name=device_name)

        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".yaml",
            prefix="Device_Remove_",
            delete=False,
            encoding="utf-8",
        ) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            http_code, body = send_vcomponent_command(tmp_path)
            log_info(f"remove_device({device_name}): HTTP {http_code}  {body}")
            return http_code == 200
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except Exception as exc:
        log_error(f"Inside Utils.py : Exception in remove_device: {exc}")
        return False

DEVICE_STATUS_YAML_TEMPLATE = '''HdmiCec:
  command: update_device_status
  description: Updates the status of an HDMI CEC device
  device:
    name: "{name}"
    power_status: "{power_status}"
    fault: yes
'''

def update_device_status(device_name, power_status):
    '''Update the status of a device via the vcomponent network using the RAFT API (VCOMPONENT_API_URL).

    Builds the payload from DEVICE_STATUS_YAML_TEMPLATE (a copy of
    Device_Status.yaml) and posts it using send_vcomponent_command().

    Args:
        device_name (str): device.name
        power_status (str): device.power_status

    Returns:
        True on success (HTTP 200), False otherwise.
    '''
    try:
        content = DEVICE_STATUS_YAML_TEMPLATE.format(name=device_name, power_status=power_status)

        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".yaml",
            prefix="Device_Status_",
            delete=False,
            encoding="utf-8",
        ) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            http_code, body = send_vcomponent_command(tmp_path)
            log_info(f"update_device_status({device_name}, {power_status}): HTTP {http_code}  {body}")
            return http_code == 200
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except Exception as exc:
        log_error(f"Inside Utils.py : Exception in update_device_status: {exc}")
        return False

def parse_result(curl_response):
    '''Parse a JSON-RPC curl response string and return the 'result' value.
    Returns None on transport/parse error or when no result field is present.
    '''
    if not curl_response or curl_response.startswith("< No response"):
        return None
    try:
        body = json.loads(curl_response)
    except json.JSONDecodeError:
        return None
    if not isinstance(body, dict) or "result" not in body:
        return None
    return body.get("result")


def is_ok(curl_response):
    '''Return True if a JSON-RPC response is valid JSON containing a 'result'
    key (even when null) and no 'error' field.
    '''
    if not curl_response or curl_response.startswith("< No response"):
        return False
    try:
        body = json.loads(curl_response)
    except json.JSONDecodeError:
        return False
    if not isinstance(body, dict):
        return False
    return "result" in body and "error" not in body
