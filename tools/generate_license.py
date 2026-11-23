"""Developer CLI for generating Fitnex hardware-bound license keys."""

from __future__ import annotations

import argparse

from config.license_manager import LicenseManager


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a Fitnex ERP hardware license key")
    parser.add_argument("machine_id", nargs="?", help="Machine ID returned by LicenseManager.get_machine_id()")
    parser.add_argument("--activate", action="store_true", help="Save the key to config/license.key after generation")
    args = parser.parse_args()

    manager = LicenseManager()
    machine_id = args.machine_id or manager.get_machine_id()
    key = manager.generate_key_for(machine_id)

    print(f"Machine ID: {machine_id}")
    print(f"License Key: {key}")

    if args.activate:
        if manager.activate_license(key):
            print("License activated successfully.")
        else:
            print("License activation failed.")


if __name__ == "__main__":
    main()
