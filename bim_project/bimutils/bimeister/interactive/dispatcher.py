import os

def launch_menu():
    import argparse
    import subprocess
    from datetime import date, datetime

    from rich.table import Table
    from rich.console import Console

    from .shell import Prompt
    import bimutils.bimeister.auth as auth
    import bimutils.bimeister.license as license
    import bimutils.bimeister.export_data as bim_export
    import bimutils.bimeister.import_data as bim_import
    import bimutils.bimeister.feature_toggles as ft
    import bimutils.bimeister.bimeister_tools as bim_tools
    from bimutils.common import utils

    prompt = Prompt()
    Auth = auth.Auth()
    License = license.License()
    Object_model_export = bim_export.Object_model()
    Object_model_import = bim_import.Object_model()
    Workflows_export = bim_export.Workflows()
    Workflows_import = bim_import.Workflows()
    Risk_assessment = bim_import.RiskAssesment()
    Abac = bim_tools.Abac()
    AssetPerf = bim_tools.AssetPerformance()
    FT = ft.FeatureToggle()


    prompt.show_banner()
    if not Auth.establish_connection():  # if connection was not established, do not continue
        return False

    url, token, username, password = Auth.url, Auth.token, Auth.username, Auth.password
    if not License.get_license_status(url, token):
        print("Warning!!! Incorrect license detected! Please check!".upper())

    while True:
        user_command = prompt.read_command()
        match user_command:
            case False: # if nothing to check, loop over
                continue

            case ['m']:
                print(prompt._main_menu)

            case ['exit'|'q'|'quit']:  # close the menu and exit from the script
                Auth.user_logout(url, token)
                break

            #    ''' =============================================================================== LICENSE BLOCK ==================================================================================== '''

            case ['check', 'lic']:
                def display_licenses(url, token):
                    """ Display the list of licenses. """
                    licenses: list = License.get_licenses(url, token)
                    if not licenses:
                        return None
                    if len(licenses) > 5:
                        licenses = licenses[:5]
                    table = Table(show_lines=True)
                    table.add_column("Name", justify="left", no_wrap=True)
                    table.add_column("Server Id", justify="left")
                    table.add_column("Users", justify="left")
                    table.add_column("Expiration date", justify="left")
                    table.add_column("Status", justify="center")
                    current_date: str = str(date.today()) + 'T' + datetime.now().strftime("%H:%M:%S")
                    for license in licenses:
                        # convert str format of expiration date to datetime format
                        dt_obj = datetime.fromisoformat(license["until"])
                        expiration_date = dt_obj.strftime("%d %B %Y")
                        table.add_row(
                                    license["name"],
                                    license["serverId"],
                                    f"{license['activeUsers']}/{license['activeUsersLimit']}",
                                    f"[red]{expiration_date}[/red]" if license["until"] < current_date and license["isActive"] else expiration_date,
                                    "[green]Active[/green]" if license["isActive"] else "[red]Inactive[/red]", style="cyan" if license["isActive"] else "dim cyan"
                                    )
                    Console().print(table)
                display_licenses(url, token)

            case ['get', 'sid']:
                response = License.get_serverID(url, token)
                success: bool = response[0]
                message: str = response[1]
                print(f"Error: {message}" if not success else f"\n   - serverId: {message}")

            case ['apply', 'lic', *_]:
                if '-f' not in user_command:
                    License.apply_license(url, token, username)
                else:
                    try:
                        flag_index = user_command.index('-f')
                        filepath = user_command[flag_index + 1].strip('"').strip("'")
                        License.apply_license(url, token, username, filepath=filepath)
                    except IndexError:
                        print("Error: Missing file path after '-f' flag.")

            case  ['delete', 'lic']:
                License.delete_license(url, token, username)

            case ['activate', 'lic']:
                license_id:str = input("Enter license id: ").strip()
                License.activate_license(url, token, username, license_id) # type: ignore

            #    ''' =============================================================================== User objects BLOCK =============================================================================== '''
            ### DEPRECATED
            # case ['drop', 'uo']:
            #     User.delete_user_objects(url, token)

            # case ['drop', 'uo', '-h']:
            #     print(User.delete_user_objects.__doc__)

            #    ''' =============================================================================== TRANSFER DATA BLOCK ============================================================================== '''

            # Export data
            case ['export', 'om']:
                filepath: str = f"{Object_model_export._transfer_folder}/{Object_model_export._object_model_folder}/{Object_model_export._om_export_server_info_file}"
                if not os.path.isfile(filepath):
                    Object_model_export.create_folders_to_export_om()
                if user_command == ['export', 'om']:
                    bim_export.export_server_info(url, token, filepath=filepath)
                    Object_model_export.export_object_model(Object_model_export._object_model_file, Auth.url, Auth.token)

            case ['ls', 'workflows', *_] | ['export', 'workflows', *_] | ['rm', 'workflows', *_]:
                filepath: str = f"{Workflows_export._workflows_folder_path}/{Workflows_export._wf_export_server_info_file}"
                if user_command == ['ls', 'workflows', '--help'] or user_command == ['ls', 'workflows', '-h']:
                    Workflows_export.print_help(ls=True)
                    continue
                if user_command == ['export', 'workflows', '--help'] or user_command == ['export', 'workflows', '-h']:
                    Workflows_export.print_help(export=True)
                    continue
                if user_command == ['rm', 'workflows', '--help'] or user_command == ['rm', 'workflows', '-h']:
                    Workflows_export.print_help(remove=True)
                    continue
                if not os.path.isfile(filepath):
                    Workflows_export.create_folders_to_export_wf()

                args = user_command[2:]
                startswith: str = utils.get_flag_values_from_args_str(args, '--startswith')
                search_for: str = utils.get_flag_values_from_args_str(args, '--search')
                wf_id_array: list = utils.get_flag_values_from_args_str(args, '--id').split()
                wf_type: str = utils.get_flag_values_from_args_str(args, '--type').lower()

                if wf_id_array and user_command[:2] == ['export', 'workflows']:
                    bim_export.export_server_info(url, token, filepath=filepath)
                    Workflows_export.export_workflows_by_choice(url, token, wf_id_array)
                    continue
                workflows = Workflows_export.define_needed_workflows(url, token, args, startswith=startswith, search_for=search_for, type=wf_type)
                if not workflows:
                    continue
                if user_command[:2] == ['export', 'workflows']:
                    bim_export.export_server_info(url, token, filepath=filepath)
                    Workflows_export.export_workflows_at_once(url, token, workflows)
                elif user_command[:2] == ['ls', 'workflows']:
                    Workflows_export.display_list_of_workflowsName_and_workflowsId(workflows)
                elif user_command[:2] == ['rm', 'workflows']:
                    Workflows_export.delete_workflows(url, token, workflows)

            # Import data
            case ['import', 'workflows']:
                server_info_filepath = f"{Workflows_import._transfer_folder}/{Workflows_import._workflows_folder}/{Workflows_export._wf_export_server_info_file}"
                exported_wf_filepath = f"{Workflows_import._transfer_folder}/{Workflows_import._workflows_folder}/{Workflows_export._exported_workflows_list}"
                if not bim_import.validate_import_server(url, token, server_info_filepath):
                    print("Server validation failed")
                    continue
                Workflows_import.import_workflows(url, token, exported_wf_filepath)

            case ['import', 'om']:
                server_info_filepath = f"{Object_model_import._transfer_folder}/{Object_model_import._object_model_folder}/{Object_model_export._om_export_server_info_file}"
                om_filepath = f"{Object_model_import._transfer_folder}/{Object_model_import._object_model_folder}/{Object_model_export._object_model_file}"
                if not bim_import.validate_import_server(url, token, server_info_filepath):
                    print("Server validation failed")
                    continue
                Object_model_import.import_object_model(url, token, om_filepath)

            case ['rm', 'files']:
                utils.Folder.clean_folder(f"{os.getcwd()}/transfer_files")

            #    ''' =============================================================================== Feature Toggle =================================================================================== '''
            case ['ft', _, *_]:
                if not url.startswith(("http://", "https://")):
                    url = f"https://{url}"
                if ' '.join(user_command).startswith('ft --list'):
                    if user_command == ['ft', '--list']:
                        FT.display_features(url)
                    elif user_command == ['ft', '--list', '--enabled']:
                        FT.display_features(url, enabled=True)
                    elif user_command == ['ft', '--list', '--disabled']:
                        FT.display_features(url, disabled=True)
                elif '--on' in user_command or '--off' in user_command:
                    features: list = [x for x in user_command if x not in ('--on', '--off', 'ft')]
                    try:
                        FT.set_feature(url, token, features, is_enabled=(True if '--on' in user_command else False))
                    except UnboundLocalError as err:
                        print(err)
                        continue
                    except Exception as err:
                        print(err)
                        continue

            #    ''' =============================================================================== ABAC ============================================================================================= '''
            case ['abac', 'export', *_]:
                if user_command == ['abac', 'export', '-h'] or user_command == ['abac', 'export', '--help']:
                    Abac.print_abac_help_export('main-msg')
                    continue
                parser = Abac.get_parser_export()
                try:
                    args = parser.parse_args(user_command[2:])
                except argparse.ArgumentError:
                    continue
                except SystemExit:
                    continue
                if args.command == 'data-sync':
                    if args.help:
                        Abac.print_abac_help_export('data-sync-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.common = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/data-synchronizer/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/data-synchronizer/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/data-synchronizer/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        url_common=f"{url}/api/data-synchronizer/AbacConfiguration/DownloadCommonConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping,
                                                        common=args.common
                                                        )
                    Abac.export_abac_and_events(token, data, 'data-synchronizer')
                if args.command == 'maint':
                    if args.help:
                        Abac.print_abac_help_export('maintenance-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/maintenance-planning/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/maintenance-planning/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/maintenance-planning/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        url_events=f"{url}/api/EnterpriseAssetManagementNotificationHub/download-event-rules",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping,
                                                        notification=args.events
                                                        )
                    Abac.export_abac_and_events(token, data, 'maintenance-planning')
                if args.command == 'asset':
                    if args.help:
                        Abac.print_abac_help_export('asset-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/asset-performance-management/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/asset-performance-management/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/asset-performance-management/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        url_events=f"{url}/api/asset-performance-management/NotificationHub/download-event-rules",
                                                        url_common=f"{url}/api/asset-performance-management/AbacConfiguration/DownloadCommonConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping,
                                                        notification=args.events,
                                                        common=args.common
                                                        )
                    Abac.export_abac_and_events(token, data, 'asset-performance-management')
                if args.command == 'wpm':
                    if args.help:
                        Abac.print_abac_help_export('work-permits-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/work-permits-management/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/work-permits-management/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/work-permits-management/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping
                                                        )
                    Abac.export_abac_and_events(token, data, 'work-permits-management')
                if args.command == 'fmeca':
                    if args.help:
                        Abac.print_abac_help_export('fmeca-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/fmeca/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/fmeca/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/fmeca/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping
                                                        )
                    Abac.export_abac_and_events(token, data, 'fmeca')
                if args.command == 'rca':
                    if args.help:
                        Abac.print_abac_help_export('rca-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/root-cause-analysis/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/root-cause-analysis/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/root-cause-analysis/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping
                                                        )
                    Abac.export_abac_and_events(token, data, 'root-cause-analysis')
                if args.command == 'rbi':
                    if args.help:
                        Abac.print_abac_help_export('rbi-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/risk-based-inspections/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/risk-based-inspections/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles_mapping=f"{url}/api/risk-based-inspections/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping
                                                        )
                    Abac.export_abac_and_events(token, data, 'risk-based-inspections')
                if args.command == 'rcm':
                    if args.help:
                        Abac.print_abac_help_export('rcm-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/reliability-centered-maintenance/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/reliability-centered-maintenance/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/reliability-centered-maintenance/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping
                                                        )
                    Abac.export_abac_and_events(token, data, 'reliability-centered-maintenance')
                if args.command == 'rm':
                    if args.help:
                        Abac.print_abac_help_export('rm-msg')
                        continue
                    if args.all:
                        args.permission_objects = args.roles = args.roles_mapping = args.events = True
                    data: dict = Abac.collect_abac_data_export(
                                                        url_permission=f"{url}/api/recommendation-management/AbacConfiguration/DownloadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/recommendation-management/AbacConfiguration/DownloadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/recommendation-management/AbacConfiguration/DownloadRolesMappingConfiguration",
                                                        permission_objects=args.permission_objects,
                                                        roles=args.roles,
                                                        roles_mapping=args.roles_mapping
                                                        )
                    Abac.export_abac_and_events(token, data, 'recommendation-management')

            case ['abac', 'import', *_]:
                if user_command == ['abac', 'import', '-h'] or user_command == ['abac', 'import', '--help']:
                    Abac.print_abac_help_import('main-msg')
                    continue
                parser = Abac.get_parser_import()
                try:
                    args = parser.parse_args(user_command[2:])
                except argparse.ArgumentError:
                    continue
                except SystemExit:
                    continue
                if args.command == 'data-sync':
                    if args.help:
                        Abac.print_abac_help_import('data-sync-msg')
                        continue
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/data-synchronizer/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/data-synchronizer/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/data-synchronizer/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        url_common=f"{url}/api/data-synchronizer/AbacConfiguration/UploadCommonConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping,
                                                        common_file=args.common
                                                        )
                    Abac.import_abac_and_events(token, data, 'data-synchronizer')
                if args.command == 'maint':
                    if args.help:
                        Abac.print_abac_help_import('maintenance-msg')
                        continue
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/maintenance-planning/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/maintenance-planning/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/maintenance-planning/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        url_events=f"{url}/api/EnterpriseAssetManagementNotificationHub/upload-event-rules",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping,
                                                        notification_file=args.events
                                                        )
                    Abac.import_abac_and_events(token, data, 'maintenance-planning')
                if args.command == 'asset':
                    if args.help:
                        Abac.print_abac_help_import('asset-msg')
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/asset-performance-management/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/asset-performance-management/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/asset-performance-management/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        url_events=f"{url}/api/asset-performance-management/NotificationHub/upload-event-rules",
                                                        url_common=f"{url}/api/asset-performance-management/AbacConfiguration/UploadCommonConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping,
                                                        notification_file=args.events,
                                                        common_file=args.common
                                                        )
                    Abac.import_abac_and_events(token, data, 'asset-performance-management')
                if args.command == 'wpm':
                    if args.help:
                        Abac.print_abac_help_import('work-permits-msg')
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/work-permits-management/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/work-permits-management/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/work-permits-management/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping
                                                        )
                    Abac.import_abac_and_events(token, data, 'work-permits-management')
                if args.command == 'fmeca':
                    if args.help:
                        Abac.print_abac_help_import('fmeca-msg')
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/fmeca/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/fmeca/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/fmeca/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping
                                                        )
                    Abac.import_abac_and_events(token, data, 'fmeca')
                if args.command == 'rca':
                    if args.help:
                        Abac.print_abac_help_import('rca-msg')
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/root-cause-analysis/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/root-cause-analysis/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/root-cause-analysis/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping
                                                        )
                    Abac.import_abac_and_events(token, data, 'root-cause-analysis')
                if args.command == 'rbi':
                    if args.help:
                        Abac.print_abac_help_import('rbi-msg')
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/risk-based-inspections/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/risk-based-inspections/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/risk-based-inspections/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping
                                                        )
                    Abac.import_abac_and_events(token, data, 'risk-based-inspections')
                if args.command == 'rcm':
                    if args.help:
                        Abac.print_abac_help_import('rcm-msg')
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/reliability-centered-maintenance/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/reliability-centered-maintenance/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/reliability-centered-maintenance/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping
                                                        )
                    Abac.import_abac_and_events(token, data, 'reliability-centered-maintenance')
                if args.command == 'rm':
                    if args.help:
                        Abac.print_abac_help_import('rm-msg')
                    data: dict = Abac.collect_abac_data_import(
                                                        url_permission=f"{url}/api/recommendation-management/AbacConfiguration/UploadPermissionObjectsConfiguration",
                                                        url_roles=f"{url}/api/recommendation-management/AbacConfiguration/UploadRolesConfiguration",
                                                        url_roles_mapping=f"{url}/api/recommendation-management/AbacConfiguration/UploadRolesMappingConfiguration",
                                                        permissionObjects_file=args.permission_objects,
                                                        roles_file=args.roles,
                                                        rolesMapping_file=args.roles_mapping
                                                        )
                    Abac.import_abac_and_events(token, data, 'recommendation-management')

            #    ''' =============================================================================== Risk assesment =================================================================================== '''
            case ['risk-ass', '-f', *_]:
                path_to_file: str = user_command[2]
                Risk_assessment.import_risk_assessment_template(url, token, path_to_file)

            #    ''' =============================================================================== Custom UI ======================================================================================== '''
            case ['apply', 'UI', *_]:
                if '-f' not in user_command:
                    print("-f <filename> is required")
                    continue
                try:
                    file = user_command[2:][1]
                except IndexError as err:
                    print("Incorrect command. No file pointed out.")
                bim_tools.apply_bimeister_customUI(url, token, file)
            
            #    ''' =============================================================================== Recalculate path ================================================================================= '''
            case ['recalc-paths', *_]:
                bim_tools.recalculate_path(url, token)
            
            #    ''' =============================================================================== Templates ======================================================================================== '''
            case ['ls', 'templates']:
                templates: list = bim_tools.get_list_of_templates(url, token)
                bim_tools.print_list_of_templates(templates)
            
            case ['export', 'template' | 'templates', *_]:
                args = user_command[2:]
                id: list = utils.get_flag_values_from_args_str(args, '--id').split()
                data = bim_tools.export_templates(url, token, id)

            #    ''' =============================================================================== Tools ============================================================================================ '''
            case ['ptoken']:
                if not Auth.privateToken:
                    Auth.get_private_token(url, token)
                print(f"\n{Auth.privateToken}")

            case ['token']:
                print(f"\n{token}")

            case ['basic-auth', *_]:
                if user_command == ['basic-auth']:
                    bim_tools.basic_auth(url, token, username, password)
                elif user_command == ['basic-auth', '--set']:
                    bim_tools.basic_auth(url, token, username, password, set=True)
                else:
                    print("Unknown command")

            #    ''' =============================================================================== Activity collector =============================================================================== '''
            case ['ac', 'import', *_]:
                no_file_msg: str = "Incorrect command. No file pointed out."
                if '-f' not in user_command:
                    print(no_file_msg)
                    continue
                try:
                    file = user_command[2:][1]
                    bim_tools.import_activity_collector(url, token, filepath=file)
                except IndexError as err:
                    print(no_file_msg)

            case ['ac', 'export', *_]:
                bim_tools.export_activity_collector(url, token)

            #    ''' =============================================================================== Auth ============================================================================================= '''
            case ['session-id']:
                data = Auth.get_x_user_id(token)
                print(data)
            # case ['auth', *_]:
            #     parser = Auth_api.get_auth_parser()
            #     try:
            #         args = parser.parse_args(user_command[1:])
            #     except argparse.ArgumentError:
            #         continue
            #     except SystemExit:
            #         continue
            #     if args.command in ('rules', 'rule'):
            #         if args.export_rule:
            #             Auth_api.export_auth_rules(token, url)
            #         elif args.import_rule:
            #             Auth_api.import_auth_rules(token, url, filepath=args.file)
            #     elif args.command in ('modules', 'module'):
            #         if args.get:
            #             Auth_api.print_abac_allowed_modules(token, url)
            #         elif args.set:
            #             Auth_api.set_abac_allowed_modules(token, url, modules=args.set)
            #     elif args.command == 'attr':
            #         if args.get:
            #             Auth_api.get_user_attributes(url, token)
            #         elif args.set:
            #             Auth_api.set_user_attributes(url, token, codes=args.set)
            #         elif args.get_values:
            #             user_id = User.get_current_user(url, token)['id']
            #             Auth_api.get_user_attribute_values(url, token, user_id)
            #         elif args.set_values:
            #             user_id = User.get_current_user(url, token)['id']
            #             Auth_api.set_user_attribute_values(url, token, user_id=user_id, code=args.code, value=args.value)

            #    ''' =============================================================================== Asset ============================================================================================ '''
            case ['asset', *_]:
                parser = AssetPerf.get_asset_parser()
                try:
                    args = parser.parse_args(user_command[1:])
                except argparse.ArgumentError:
                    continue
                except SystemExit:
                    continue
                if args.command == "attr-code-map":
                    if args.get:
                        AssetPerf.get_attr_codes_mapping(url, token)

            #    ''' =============================================================================== Bash command ===================================================================================== '''
            case [user_command, *args] if user_command.startswith(("!", "bash")):
                # make sure that shell commands work in every environment
                safe_env = os.environ.copy()
                safe_env.pop("LD_LIBRARY_PATH", None)
                safe_env.pop("PYTHONPATH", None)
                if user_command == '!':
                    bash_cmd = ' '.join(args)
                elif user_command.startswith('!'):
                    bash_cmd = ' '.join([user_command[1:]] + args)
                else:
                    bash_cmd = ' '.join([user_command[4:]] + args)
                subprocess.run(bash_cmd, shell=True, env=safe_env)

            # wildcard pattern if no cases before where matched
            case _:
                print("Unknown command")