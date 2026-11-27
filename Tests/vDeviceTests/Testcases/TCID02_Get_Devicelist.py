"""
/**
 * @file TCID02_Get_Devicelist.py
 * @brief L2 HDMI CEC functional testcase.
 *
 * @testcase TCID02_Get_Devicelist
 * @details Validates the 'TCID02_Get_Devicelist' HDMI CEC behavior through JSON-RPC and/or vComponent command flow.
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


import time
import os


import json
from utils import (
    send_curl_command,
        log_info,
        log_success,
        log_error,
        log_warning,
    log_with_timing
)
import HdmiCECSource_Curl as HdmiCecSourceApis


def run_test():
    start_time = time.perf_counter()

    # Step 1: Call get_device_list without adding any devices
    log_info("Step 1: Executing get_device_list (before adding device)")

    curl_response = send_curl_command(
        HdmiCecSourceApis.get_device_list
    )

    if not curl_response:
        log_error("✖ curl command not sent")
        return False

    log_success("✔ curl command sent")
    log_warning(f"Response: {curl_response}")

    try:
        actual_output_response_before = json.loads(curl_response)
        result_before = actual_output_response_before.get("result", {})
        has_success_before = result_before.get("success") is True
        has_count_before = isinstance(result_before.get("numberofdevices"), int)

        count_before = result_before.get("numberofdevices")
        device_list_before = result_before.get("deviceList")

        if count_before == 0:
            list_consistent_before = (device_list_before is None) or (
                isinstance(device_list_before, list) and len(device_list_before) == 0
            )
        else:
            # Some targets report count excluding placeholder/NA devices, so
            # the list length can be greater than numberofdevices.
            list_consistent_before = isinstance(device_list_before, list) and len(device_list_before) >= count_before

        entries_valid_before = True
        if isinstance(device_list_before, list):
            for dev in device_list_before:
                if not isinstance(dev, dict):
                    entries_valid_before = False
                    break
                if not isinstance(dev.get("logicalAddress"), int):
                    entries_valid_before = False
                    break

        if not (has_success_before and has_count_before and list_consistent_before and entries_valid_before):
            log_warning(
                f"Actual  : {json.dumps(actual_output_response_before, indent=2, sort_keys=True)}"
            )
            log_error(f"TCID02_Get_Devicelist Failed (before adding device) ❌")
            return False

        log_success(f"✔ Device count before adding: {count_before}")
    except json.JSONDecodeError:
        log_error("Invalid JSON response in Step 1")
        log_error(f"TCID02_Get_Devicelist Failed ❌")
        return False

    # Step 2: Add a device
    log_info("Step 2: Adding a device")
    add_device_success = False
    try:
        from utils import add_device, report_physical_addr, LA_DEVICETYPE
        add_device_success = add_device("SAMSUNG", "VTV", LA_DEVICETYPE[4]["device_type"], 0)
        if add_device_success:
            log_success("✔ Device added successfully")
            report_physical_addr(LA_DEVICETYPE[4]["LA"], 0)
        else:
            log_error("✖ Failed to add device")
            return False
    except Exception as exc:
        log_error(f"✖ Exception while adding device: {exc}")
        return False

    time.sleep(5)

    # Step 3: Call get_device_list after adding a device
    log_info("Step 3: Executing get_device_list (after adding device)")

    curl_response = send_curl_command(
        HdmiCecSourceApis.get_device_list
    )

    if not curl_response:
        log_error("✖ curl command not sent")
        return False

    log_success("✔ curl command sent")
    log_warning(f"Response: {curl_response}")

    try:
        actual_output_response_after = json.loads(curl_response)
        result_after = actual_output_response_after.get("result", {})
        has_success_after = result_after.get("success") is True
        has_count_after = isinstance(result_after.get("numberofdevices"), int)

        count_after = result_after.get("numberofdevices")
        device_list_after = result_after.get("deviceList")

        if count_after == 0:
            list_consistent_after = (device_list_after is None) or (
                isinstance(device_list_after, list) and len(device_list_after) == 0
            )
        else:
            # Some targets report count excluding placeholder/NA devices, so
            # the list length can be greater than numberofdevices.
            list_consistent_after = isinstance(device_list_after, list) and len(device_list_after) >= count_after

        entries_valid_after = True
        if isinstance(device_list_after, list):
            for dev in device_list_after:
                if not isinstance(dev, dict):
                    entries_valid_after = False
                    break
                if not isinstance(dev.get("logicalAddress"), int):
                    entries_valid_after = False
                    break

        if not (has_success_after and has_count_after and list_consistent_after and entries_valid_after):
            log_warning(
                f"Actual  : {json.dumps(actual_output_response_after, indent=2, sort_keys=True)}"
            )
            log_error(f"TCID02_Get_Devicelist Failed (after adding device) ❌")
            return False

        log_success(f"✔ Device count after adding: {count_after}")
    except json.JSONDecodeError:
        log_error("Invalid JSON response in Step 3")
        log_error(f"TCID02_Get_Devicelist Failed ❌")
        return False

    # Step 4: Verify consistency between before and after
    log_info("Step 4: Verifying consistency between before and after")

    if count_after != count_before + 1:
        log_error(
            f"✖ Device count mismatch: expected {count_before + 1} after adding, "
            f"but got {count_after}"
        )
        log_warning(f"Before: {json.dumps(actual_output_response_before, indent=2, sort_keys=True)}")
        log_warning(f"After : {json.dumps(actual_output_response_after, indent=2, sort_keys=True)}")
        log_error(f"TCID02_Get_Devicelist Failed ❌")
        return False

    log_success(f"✔ Device count increased correctly: {count_before} → {count_after}")

    # All validations passed
    if has_success_before and has_count_before and list_consistent_before and entries_valid_before and \
       has_success_after and has_count_after and list_consistent_after and entries_valid_after:
        elapsed_time = time.perf_counter() - start_time
        msg = f"TCID02_Get_Devicelist Passed ✅"
        if os.environ.get("HDMICEC_TIMING_ENABLED"):
            log_success(f"{msg} time consumed: {elapsed_time:.3f}s")
        else:
            log_success(msg)
        return True

    log_error(f"TCID02_Get_Devicelist Failed ❌")
    return False
