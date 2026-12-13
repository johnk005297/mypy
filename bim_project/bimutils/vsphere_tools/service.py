from urllib3.exceptions import InsecureRequestWarning
from urllib3 import disable_warnings
disable_warnings(InsecureRequestWarning)
from rich.console import Console
from rich.tree import Tree
from rich import print as rprint

import logging
import base64
import time
import json
import re
import binascii
import os
from getpass import getpass
from typing import Literal
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections.abc import Callable, Iterable

from bimutils.common.http import make_request


_logger = logging.getLogger(__name__)

class Vsphere:

    url: str = "https://vcenter.bimeister.io"
    _vsphere_release_schema: str = "8.0.3.0"

    def __init__(self):
        self.console = Console()

    def execute_parallel(
        self,
        func: Callable,
        items: Iterable[dict],
        max_workers: int = 5,
        on_complete: Callable | None = None
    ) -> dict:
        """Execute VM operations concurrently."""

        results: dict = {}
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures: dict = { executor.submit(func, item): item for item in items }
            for future in as_completed(futures):
                item: dict = futures[future]
                try:
                    result = future.result()
                    results[item['moId']] = result
                except Exception:
                    _logger.exception("Operation failed for VM: %s", item['name'])
                    results[item['moId']] = False
                if on_complete:
                    on_complete(item, results[item['moId']])
        return results

    def get_credentials(self, username=None, password=None):
        """ Function prompts user's credentials and encode it into base64 proper format. """

        username: list = input("Enter username: ").split("@") if not username else username.split("@")
        password: str = getpass("Enter password: ") if not password else password

        if username and password:
            creds: str = username[0] + '@bimeister.com' + ':' + password
        else:
            _logger.error("No correct credentials were provided.")
            return None
        creds_bytes = creds.encode("utf-8")
        creds_encoded = base64.b64encode(creds_bytes)
        creds_base64 = creds_encoded.decode("utf-8")
        return creds_base64

    def get_headers(self, username=None, password=None):
        """ Form expected headers for vCenter API. """

        token: str = self.get_session_token(username=username, password=password)
        if not token:
            return False
        headers = {'vmware-api-session-id': token}
        return headers

    def get_session_token(self, username='', password='') -> str | None:
        """ Function to get token for execution requests. """
        try:
            if (os.environ.get('DOMAIN_USER') or os.getenv("DOMAIN_USER")) and not username:
                username_utf_encoded = os.environ.get('DOMAIN_USER').encode("utf-8")
                username_b64_decoded = base64.b64decode(username_utf_encoded)
                username = username_b64_decoded.decode("utf-8").strip() # username utf decoded
            if (os.environ.get('DOMAIN_PASSWORD') or os.getenv("DOMAIN_PASSWORD")) and not password:
                password_utf_encoded = os.environ.get('DOMAIN_PASSWORD').encode("utf-8")
                password_b64_decoded = base64.b64decode(password_utf_encoded)
                password = password_b64_decoded.decode("utf-8").strip() # password utf decoded
        except binascii.Error as err:
            _logger.error(err)
            print(f"{type(err).__name__}: {err}")
            return None
        except UnicodeDecodeError as err:
            _logger.error(err)
            print(f"{type(err).__name__}: {err}")
            return None
        creds = self.get_credentials(username=username, password=password)
        if not creds:
            return None
        headers = {'Authorization': 'Basic {}'.format(creds)}
        payload = {}
        response = make_request('POST', url=f"{self.url}/rest/com/vmware/cis/session", headers=headers, data=payload, verify=False, print_err=True)
        if response:
            _logger.info(f"{response.status_code}")
            data: dict = response.json()
            return data['value']
        else:
            return None

    def print_list_of_vm(self, vm_array) -> None:
        """ Print all VM names from the dictionary. """

        if not vm_array:
            return None
        vm_list: list = sorted(vm['name'] for vm in vm_array.values())
        for vm in vm_list:
            print(vm)

    def get_folders_group_id(self, headers, folders: tuple = ()) -> list | None:
        """ Get group's ID needed to be excluded from the reboot list. """

        response = make_request('GET', url=f"{self.url}/api/vcenter/folder", headers=headers, verify=False, print_err=True)
        if not response:
            return None
        data = response.json()
        group_id: list = [x['folder'] for x in data if x['type'] == 'VIRTUAL_MACHINE' and x['name'] in folders]
        return group_id

    def get_vm_power_state(self, headers, vm):
        """ Check for power state for provided VMs. """

        url: str = f"{self.url}/api/vcenter/vm/{vm}/power"
        response = make_request('GET', url, headers=headers, verify=False, print_err=True)
        if not response:
            return None
        try:
            data = response.json()
            return data['state']
        except Exception as err:
            _logger.error(err)
            return None

    def get_array_of_vm(self, headers, search_for_exclude='', search_for='', powered_on=False) -> dict[str, dict] | None:
        """ Function returns an array of VM in vSphere's cluster in format {'vm-moId': 'vm-name'}. """

        url = f"{self.url}/api/vcenter/vm"
        response = make_request('GET', url, headers=headers, verify=False, print_err=True)
        if not response:
            return None
        try:
            data = response.json()
        except Exception as err:
            _logger.error(err)
            return None
        exclude_vm: list = []
        if search_for_exclude:
            for vm in data:
                for exc_vm in search_for_exclude.split():
                    if re.search(exc_vm.replace('*', '.*'), vm['name']) and vm['name'] not in exclude_vm:
                        exclude_vm.append(vm['name'])
        if not search_for:
            if powered_on:
                vm_array: dict = { vm['vm']: {'name': vm['name'], 'moId': vm['vm'], 'power_state': vm['power_state']} for vm in data if vm['power_state'] == 'POWERED_ON' and vm['name'] and vm['name'] not in exclude_vm }
            else:
                vm_array: dict = { vm['vm']: {'name': vm['name'], 'moId': vm['vm'], 'power_state': vm['power_state']} for vm in data if vm['name'] and vm['name'] not in exclude_vm }
        else:
            if powered_on:
                vm_array: dict = {
                                    vm['vm']: {'name': vm['name'], 'moId': vm['vm'], 'power_state': vm['power_state']}
                                    for vm in data if vm['power_state'] == 'POWERED_ON' and vm['name'] and re.search(search_for.replace('*', '.*'), vm['name']) and vm['name'] not in exclude_vm
                                    }
            else:
                vm_array: dict = {
                                    vm['vm']: {'name': vm['name'], 'moId': vm['vm'], 'power_state': vm['power_state']}
                                    for vm in data if vm['name'] and re.search(search_for.replace('*', '.*'), vm['name']) and vm['name'] not in exclude_vm
                                    }
        return vm_array

    def restart_os_worker(
        self,
        vm: dict,
        headers: dict
    ) -> bool:
        """Restart the guest OS of a VM."""

        moId: str = vm['moId']
        name: str = vm['name']

        if self.get_vm_power_state(headers=headers, vm=moId) != 'POWERED_ON':
            return False

        url_reboot: str = (f"{self.url}/api/vcenter/vm/{moId}/guest/power?action=reboot")
        url_reset: str = (f"{self.url}/api/vcenter/vm/{moId}/power?action=reset")

        response = make_request('POST', url_reboot, headers=headers, verify=False)
        if response.status_code // 100 != 2:
            response = make_request('POST', url_reset, headers=headers, verify=False)
        if response.status_code // 100 != 2:
            _logger.error("Failed to restart VM %s. Check vCenter.", name)
            return False
        return True

    def start_vm_worker(
            self,
            vm: dict,
            headers: dict
    ) -> bool:
        """Start a VM and wait until it is powered on."""

        moId: str = vm['moId']
        name: str = vm['name']

        if self.get_vm_power_state(headers, moId) == "POWERED_ON":
            return True
        url: str = f"{self.url}/rest/vcenter/vm/{moId}/power/start"
        response = make_request('POST', url, headers=headers, verify=False)
        if response.status_code // 100 != 2:
            _logger.error("No connection to %s. Check vCenter.", name)
            return False

        for _ in range(900):
            time.sleep(1)
            if self.get_vm_power_state(headers, moId) == "POWERED_ON":
                return True
        _logger.error("Error starting %s within 15 minutes. Check vCenter.", name)
        return False
    

    def stop_vm_worker(
            self,
            vm: dict,
            headers: dict
    ) -> tuple[bool, bool]:
        """Stop a VM and wait until it is powered off.
           Returns two values: whether the VM was successfully powered off, whether forced power-off was used.
        """

        moId: str = vm['moId']
        name: str = vm['name']
        if self.get_vm_power_state(headers, moId) == "POWERED_OFF":
            return True, False

        url_shutdown: str = f"{self.url}/sdk/vim25/{self._vsphere_release_schema}/VirtualMachine/{moId}/ShutdownGuest"
        url_stop: str = f"{self.url}/api/vcenter/vm/{moId}/power?action=stop"

        response = make_request('POST', url_shutdown, headers=headers, verify=False)
        power_off: bool = False
        if response.status_code // 100 != 2:
            response = make_request('POST', url_stop, headers=headers, verify=False)
            if response.status_code // 100 != 2:
                _logger.error("No connection to %s. Check vCenter.", name)
                return False, False
            power_off = True
        for _ in range(900):
            time.sleep(1)
            if self.get_vm_power_state(headers, moId) == "POWERED_OFF":
                return True, power_off
        _logger.error("Error stopping %s within 15 minutes. Check vCenter.", name)
        return False, power_off

    def take_snapshot(self, headers, moId, vm_name, snap_name='', description='') -> bool | None:
        """ Function takes snapshot of a given VM. Requires moId of the VM."""

        url: str = f"{self.url}/sdk/vim25/{self._vsphere_release_schema}/VirtualMachine/{moId}/CreateSnapshotEx_Task"
        payload = {
                    "description": description,
                    "memory": False,
                    "name": snap_name
                    }
        response = make_request('POST', url, headers=headers, data=json.dumps(payload), verify=False)
        if not response:
            return None
        _logger.info(f"Created snapshot for VM: {vm_name}")
        return True

    def take_snapshot_worker(self, vm, headers, snap_name, description) -> bool:
        """Create a snapshot and wait until it is visible."""

        result = self.take_snapshot(
            headers,
            vm['moId'],
            vm['name'],
            snap_name,
            description
        )
        if not result:
            return False
        for _ in range(240):
            time.sleep(5)
            if self.is_has_snap(headers, vm['name'], snap_name):
                return True
        return False

    def get_vm_snapshots(self, headers, moId) -> dict | None:
        """ Get snapshot Id, virtual machine Id, snapshot name for a given VM. """

        url: str = f"{self.url}/sdk/vim25/{self._vsphere_release_schema}/VirtualMachine/{moId}/snapshot"
        response = make_request('GET', url=url, headers=headers, verify=False, print_err=True)
        if not response:
            return None
        try:
            data = response.json()
        except json.JSONDecodeError as err:
            _logger.error(err)
            return None
        snapshots: dict = {}
        snapId, vmId, snapName = [], [], []
        def collect_snapshot_names(data, depth=0, count=1):
            for x in data:
                for k,v in x.items():
                    if k == 'snapshot':
                        snapId.append(v['value'])
                    if k == 'vm':
                        vmId.append(v['value'])
                    if k == 'name':
                        snapName.append(' '*depth + v)
                    if isinstance(v, list):
                        collect_snapshot_names(v, depth+2, count+1) # recursion to loop through nested lists with dictionaries and get snapshot names
        if data:
            collect_snapshot_names(data['rootSnapshotList'])
        # add result data into snapshots dictionary
        result = list(zip(snapId, vmId, snapName))
        for num, x in enumerate(result, 1):
            snapshots[num] = {'snapId': x[0], 'vmId': x[1], 'snapName': x[2]}
        return snapshots

    def print_vm_snapshots(self, vm_name, snapshots: dict):
        """ Print VM snapshots. """

        tree = Tree(vm_name)
        for snap in snapshots.values():
            if snap['snapName']:
                tree.add(snap['snapName'])
        rprint(tree)

    def revert_to_snapshot(self, headers, moId) -> Literal[True] | None:
        """ Revert chosen VM(s) to a given snapshot. """

        url: str = f"{self.url}/sdk/vim25/{self._vsphere_release_schema}/VirtualMachineSnapshot/{moId}/RevertToSnapshot_Task"
        payload = { "suppressPowerOn": True }
        response = make_request('POST', url=url, headers=headers, data=json.dumps(payload), verify=False)
        return True if response else None

    def revert_snapshot_worker(
        self,
        vm: dict,
        headers: dict,
        snap_name: str
    ) -> str:
        """Revert a VM to the specified snapshot."""

        snapshots: dict = self.get_vm_snapshots(headers, vm['moId'])
        if not snapshots:
            _logger.warning("No snapshots found for VM %s.", vm['name'])
            return "not_found"
        for snap in snapshots.values():
            if snap['snapName'].strip() == snap_name:
                result = self.revert_to_snapshot(headers, snap['snapId'])
                if result:
                    time.sleep(1)
                    return "success"
                _logger.error("Failed to submit snapshot revert for VM %s.", vm['name'])
                return "failed"
        _logger.warning("Snapshot '%s' not found for VM %s.", snap_name, vm['name'])
        return "not_found"

    def remove_vm_snapshot(self, headers, moId) -> Literal[True] | None:
        """ Remove snapshots for a given VM. """

        url: str = f"{self.url}/sdk/vim25/{self._vsphere_release_schema}/VirtualMachineSnapshot/{moId}/RemoveSnapshot_Task"
        payload = { "removeChildren": False }
        response = make_request('POST', url=url, headers=headers, data=json.dumps(payload), verify=False)
        return True if response else None

    def remove_snapshot_worker(
        self,
        vm: dict,
        headers: dict,
        snap_name: str
    ) -> str:
        """Remove a VM snapshot and verify its removal."""

        snapshots: dict = self.get_vm_snapshots(headers, vm['moId'])
        if not snapshots:
            return "not_found"
        for snap in snapshots.values():
            if snap['snapName'].strip() == snap_name:
                result = self.remove_vm_snapshot(headers, snap['snapId'])
                if not result:
                    return "failed"
                for _ in range(240):
                    time.sleep(5)
                    if not self.is_has_snap(headers, vm['name'], snap_name):
                        return "success"
                _logger.error("Couldn't remove snapshot '%s' from VM %s within 20 minutes.", snap_name, vm['name'])
                return "failed"
        _logger.warning("Snapshot '%s' not found for VM %s.", snap_name, vm['name'])
        return "not_found"

    def is_has_snap(self, headers, vm_name, snap_name) -> bool:
        """ Function tries to find a snapshot in vSphere for a given VM.
            Returns True if object was found, false otherwise.
            Basically, it's a workaround to get task status.
        """

        # getting first key from the dictionary
        vm_moId = next(iter(self.get_array_of_vm(headers, [], vm_name)))
        snapshots: dict = self.get_vm_snapshots(headers, vm_moId)
        if not snapshots:
            return False
        else:
            snap_list: list = [snap['snapName'].strip() for snap in snapshots.values()]
        if snap_name in snap_list:
            return True
        else:
            return False