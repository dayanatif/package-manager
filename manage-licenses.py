#!/usr/bin/env python3
# =============================================================================
# License Management Tool for Edge/KPM Package Manager
# =============================================================================
# Description: Create, list, view, and update licenses
# Usage: python manage_licenses.py [command] [options]
# =============================================================================

import json
import hashlib
import os
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# =============================================================================
# CONFIGURATION
# =============================================================================
MASTER_SECRET = "EDGE-PACKAGE-MANAGER-SECRET-2024"  # MUST MATCH edge.py/kpm.py
LICENSE_DIR = "licenses"  # Directory to save license files
DEFAULT_EXPIRY_DAYS = 365  # Default expiry in days

# B2 Configuration
B2_BASE_URL = "https://f005.backblazeb2.com/file/kingsleys-datastore"
B2_LICENSE_PATH = "/licenses"  # Where license files are stored

# =============================================================================
# COLORS
# =============================================================================

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    END = '\033[0m'

def success(msg): print(f"{Colors.GREEN}[OK]{Colors.END} {msg}")
def error(msg): print(f"{Colors.RED}[X]{Colors.END} {msg}")
def warning(msg): print(f"{Colors.YELLOW}[!]{Colors.END} {msg}")
def info(msg): print(f"{Colors.BLUE}[i]{Colors.END} {msg}")
def header(msg): print(f"\n{Colors.CYAN}{Colors.BOLD}=== {msg} ==={Colors.END}\n")

# =============================================================================
# LICENSE FUNCTIONS
# =============================================================================

def generate_signature(store_name: str, store_location: str, license_key: str, expiry_date: str) -> str:
    """Generate signature for license file"""
    expected = f"{store_name}-{store_location}-{license_key}-{expiry_date}-{MASTER_SECRET}"
    return hashlib.sha256(expected.encode()).hexdigest()[:16]

def generate_license_key(store_name: str) -> str:
    """Generate a unique license key based on store name only"""
    year = datetime.now().year
    # Take first 4 chars of store name, remove spaces
    name_part = store_name.replace(" ", "")[:4].upper()
    random_num = str(hash(store_name + str(datetime.now().timestamp())))[-4:]
    return f"KGS-{name_part}-{year}-{random_num}"

def create_license(store_name: str, store_location: str, license_key: str, expiry_days: int = 365) -> dict:
    """Create a license data dictionary"""
    issued_date = datetime.now()
    expiry_date = issued_date + timedelta(days=expiry_days)
    
    license_data = {
        "store_name": store_name,
        "store_location": store_location,
        "license_key": license_key,
        "issued_date": issued_date.isoformat(),
        "expiry_date": expiry_date.isoformat(),
        "signature": generate_signature(store_name, store_location, license_key, expiry_date.isoformat())
    }
    
    return license_data

def save_license(license_data: dict, output_dir: str = LICENSE_DIR) -> Path:
    """Save license file locally"""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    filename = f"{license_data['license_key']}.lic"
    filepath = Path(output_dir) / filename
    
    with open(filepath, 'w') as f:
        json.dump(license_data, f, indent=2)
    
    return filepath

def load_license(license_key: str, license_dir: str = LICENSE_DIR) -> Optional[dict]:
    """Load an existing license file"""
    filepath = Path(license_dir) / f"{license_key}.lic"
    if not filepath.exists():
        return None
    
    try:
        with open(filepath, 'r') as f:
            return json.load(f)
    except:
        return None

def load_license_by_store(store_name: str, store_location: str, license_dir: str = LICENSE_DIR) -> Optional[dict]:
    """Load a license file by searching for store name and location"""
    license_dir_path = Path(license_dir)
    if not license_dir_path.exists():
        return None
    
    for filepath in license_dir_path.glob("*.lic"):
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
                if data.get('store_name') == store_name and data.get('store_location') == store_location:
                    return data
        except:
            continue
    return None

def update_license_expiry(license_data: dict, expiry_days: int) -> dict:
    """Update expiry date in license data"""
    new_expiry = datetime.now() + timedelta(days=expiry_days)
    license_data["expiry_date"] = new_expiry.isoformat()
    license_data["signature"] = generate_signature(
        license_data["store_name"],
        license_data["store_location"],
        license_data["license_key"],
        license_data["expiry_date"]
    )
    return license_data

def update_license_store_name(license_data: dict, new_store_name: str) -> dict:
    """Update store name in license data"""
    license_data["store_name"] = new_store_name
    license_data["signature"] = generate_signature(
        license_data["store_name"],
        license_data["store_location"],
        license_data["license_key"],
        license_data["expiry_date"]
    )
    return license_data

def update_license_store_location(license_data: dict, new_store_location: str) -> dict:
    """Update store location in license data"""
    license_data["store_location"] = new_store_location
    license_data["signature"] = generate_signature(
        license_data["store_name"],
        license_data["store_location"],
        license_data["license_key"],
        license_data["expiry_date"]
    )
    return license_data

def get_license_expiry_info(license_data: dict) -> Tuple[int, bool]:
    """Get expiry info: (days_left, is_expired)"""
    expiry_date = datetime.fromisoformat(license_data["expiry_date"])
    now = datetime.now()
    days_left = (expiry_date - now).days
    return days_left, days_left < 0

# =============================================================================
# B2 FUNCTIONS
# =============================================================================

def upload_to_b2_file(local_path: Path, remote_path: str) -> bool:
    """Upload a file to B2 (placeholder - shows instructions)"""
    info(f"File ready for upload: {local_path}")
    info(f"Upload to: {B2_BASE_URL}{remote_path}")
    info("")
    info("To upload via B2 CLI:")
    info(f"  b2 upload-file kingsleys-datastore {local_path} {remote_path}")
    info("")
    info("Or upload manually through the B2 web interface.")
    return True

# =============================================================================
# INTERACTIVE FUNCTIONS
# =============================================================================

def get_license_input_interactive() -> dict:
    """Get license input interactively"""
    print("\n" + "=" * 60)
    print("  Create License")
    print("=" * 60)
    print("")
    print("Enter license details:")
    print("")
    
    # Store Name (required)
    while True:
        store_name = input("Store Name (e.g., SydneyCBD): ").strip()
        if store_name:
            break
        print("  ? Store Name is required!")
    
    # Store Location (required)
    print("")
    print("Valid Locations: ACT, NSW, NT, QLD, SA, TAS, VIC, WA")
    while True:
        store_location = input("Store Location (e.g., NSW, VIC, QLD): ").strip().upper()
        if store_location:
            break
        print("  ? Store Location is required!")
    
    # License Key - auto-generate or manual (based on store name only)
    auto_key = generate_license_key(store_name)
    print(f"\n  Suggested License Key: {auto_key}")
    license_key = input(f"License Key (press Enter to use suggested): ").strip()
    if not license_key:
        license_key = auto_key
        info(f"Using suggested key: {license_key}")
    
    # Expiry days (optional)
    expiry_input = input(f"Expiry days (default: {DEFAULT_EXPIRY_DAYS}): ").strip()
    if expiry_input:
        try:
            expiry_days = int(expiry_input)
        except ValueError:
            warning(f"Invalid number, using default: {DEFAULT_EXPIRY_DAYS}")
            expiry_days = DEFAULT_EXPIRY_DAYS
    else:
        expiry_days = DEFAULT_EXPIRY_DAYS
    
    return {
        "store_name": store_name,
        "store_location": store_location,
        "license_key": license_key,
        "expiry_days": expiry_days
    }

def get_update_input_interactive(license_key: str, license_data: dict) -> dict:
    """Get update input interactively"""
    print("\n" + "=" * 60)
    print(f"  Update License: {license_key}")
    print("=" * 60)
    print("")
    
    # Show current info
    days_left, is_expired = get_license_expiry_info(license_data)
    expiry_status = f"{Colors.RED}EXPIRED{Colors.END}" if is_expired else f"{days_left} days left"
    
    print(f"  Store Name:     {license_data.get('store_name', 'N/A')}")
    print(f"  Store Location: {license_data.get('store_location', 'N/A')}")
    print(f"  License Key:    {license_data.get('license_key', 'N/A')}")
    print(f"  Issued:         {license_data.get('issued_date', 'N/A')}")
    print(f"  Expiry:         {license_data.get('expiry_date', 'N/A')} ({expiry_status})")
    print("")
    
    updates = {}
    
    # Update Store Name
    update_store = input("Update store name? (y/N): ").strip().lower()
    if update_store in ['y', 'yes']:
        new_store_name = input("New Store Name: ").strip()
        if new_store_name:
            updates["store_name"] = new_store_name
    
    # Update Store Location
    update_location = input("Update store location? (y/N): ").strip().lower()
    if update_location in ['y', 'yes']:
        print("Valid Locations: ACT, NSW, NT, QLD, SA, TAS, VIC, WA")
        new_location = input("New Store Location: ").strip().upper()
        if new_location:
            updates["store_location"] = new_location
    
    # Update Expiry
    update_expiry = input("Update expiry? (y/N): ").strip().lower()
    if update_expiry in ['y', 'yes']:
        expiry_input = input("New expiry days: ").strip()
        if expiry_input:
            try:
                expiry_days = int(expiry_input)
                updates["expiry_days"] = expiry_days
            except ValueError:
                warning(f"Invalid number, using default: {DEFAULT_EXPIRY_DAYS}")
                updates["expiry_days"] = DEFAULT_EXPIRY_DAYS
        else:
            updates["expiry_days"] = DEFAULT_EXPIRY_DAYS
    
    return updates

# =============================================================================
# COMMANDS
# =============================================================================

def cmd_create_license(args):
    """Create a new license"""
    if args.interactive or not all([args.store_name, args.store_location, args.license_key]):
        license_info = get_license_input_interactive()
    else:
        # Non-interactive mode
        license_info = {
            "store_name": args.store_name,
            "store_location": args.store_location.upper(),
            "license_key": args.license_key,
            "expiry_days": args.expiry_days or DEFAULT_EXPIRY_DAYS
        }
    
    # Check if license already exists
    existing = load_license(license_info["license_key"])
    if existing:
        overwrite = input(f"\nLicense '{license_info['license_key']}' already exists. Overwrite? (y/N): ").strip().lower()
        if overwrite != 'y' and overwrite != 'yes':
            info("License creation cancelled.")
            return
    
    # Show summary
    print("\n" + "=" * 60)
    print("  License Summary")
    print("=" * 60)
    print(f"\n  Store Name:     {license_info['store_name']}")
    print(f"  Store Location: {license_info['store_location']}")
    print(f"  License Key:    {license_info['license_key']}")
    print(f"  Expiry Days:    {license_info['expiry_days']}")
    print("")
    
    confirm = input("Create this license? (y/N): ").strip().lower()
    if confirm != 'y' and confirm != 'yes':
        info("License creation cancelled.")
        return
    
    # Create the license file
    license_data = create_license(
        store_name=license_info["store_name"],
        store_location=license_info["store_location"],
        license_key=license_info["license_key"],
        expiry_days=license_info["expiry_days"]
    )
    
    local_path = save_license(license_data)
    success(f"License file created: {local_path}")
    
    # Upload to B2 if requested
    if args.upload:
        upload_to_b2_file(local_path, f"{B2_LICENSE_PATH}/{local_path.name}")
    
    # Show file info
    print("\n" + "=" * 60)
    print("  File Information")
    print("=" * 60)
    print("")
    print(f"  File: {local_path.name}")
    print(f"  Location: {local_path}")
    print(f"  License Key: {license_info['license_key']}")
    print("")
    print("  To use this license:")
    print(f"  1. Upload {local_path.name} to B2: {B2_BASE_URL}{B2_LICENSE_PATH}/")
    print(f"  2. Or copy to: C:\\ProgramData\\Edge\\")
    print("")

def cmd_list_licenses(args):
    """List all licenses"""
    print("\n" + "=" * 80)
    print("  Licenses")
    print("=" * 80)
    print("")
    
    license_dir = Path(args.license_dir or LICENSE_DIR)
    if not license_dir.exists():
        info("No license directory found.")
        return
    
    license_files = list(license_dir.glob("*.lic"))
    if not license_files:
        info("No license files found.")
        return
    
    # Print header
    print(f"{'License Key':<20} {'Store Name':<25} {'Location':<8} {'Expiry':<20} {'Status':<10}")
    print("-" * 83)
    
    for filepath in sorted(license_files):
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            
            license_key = data.get("license_key", filepath.stem)
            store_name = data.get("store_name", "Unknown")[:25]
            store_location = data.get("store_location", "N/A")
            expiry = data.get("expiry_date", "N/A")
            
            # Calculate expiry status
            status = "Active"
            try:
                expiry_date = datetime.fromisoformat(expiry)
                days_left = (expiry_date - datetime.now()).days
                if days_left < 0:
                    status = f"{Colors.RED}EXPIRED{Colors.END}"
                elif days_left < 30:
                    status = f"{Colors.YELLOW}{days_left}d left{Colors.END}"
                else:
                    status = f"{Colors.GREEN}Active{Colors.END}"
            except:
                pass
            
            print(f"{license_key:<20} {store_name:<25} {store_location:<8} {expiry[:16]:<20} {status}")
        except Exception as e:
            print(f"{filepath.stem:<20} ERROR: {e}")
    
    print("")

def cmd_view_license(args):
    """View a license's details"""
    license_key = args.license_key
    
    # If no license key provided, try by store details
    if not license_key:
        if args.store_name and args.store_location:
            license_data = load_license_by_store(args.store_name, args.store_location)
            if license_data:
                license_key = license_data.get("license_key")
            else:
                error(f"No license found for store: {args.store_name} ({args.store_location})")
                return
        else:
            license_key = input("License key to view: ").strip()
    
    # Try loading by license key
    license_data = load_license(license_key)
    
    # If not found, try by store details
    if not license_data and args.store_name and args.store_location:
        license_data = load_license_by_store(args.store_name, args.store_location)
    
    if not license_data:
        error(f"License not found: {license_key}")
        return
    
    # Show license details
    print("\n" + "=" * 60)
    print(f"  License Details")
    print("=" * 60)
    print("")
    
    days_left, is_expired = get_license_expiry_info(license_data)
    expiry_status = f"{Colors.RED}EXPIRED{Colors.END}" if is_expired else f"{days_left} days remaining"
    
    print(f"  License Key:    {license_data.get('license_key', 'N/A')}")
    print(f"  Store Name:     {license_data.get('store_name', 'N/A')}")
    print(f"  Store Location: {license_data.get('store_location', 'N/A')}")
    print(f"  Issued Date:    {license_data.get('issued_date', 'N/A')}")
    print(f"  Expiry Date:    {license_data.get('expiry_date', 'N/A')}")
    print(f"  Status:         {expiry_status}")
    print("")

def cmd_update_license(args):
    """Update a license (store name, location, or expiry)"""
    license_key = args.license_key
    
    # If no license key provided, try by store details
    if not license_key:
        if args.store_name and args.store_location:
            license_data = load_license_by_store(args.store_name, args.store_location)
            if license_data:
                license_key = license_data.get("license_key")
            else:
                error(f"No license found for store: {args.store_name} ({args.store_location})")
                return
        else:
            license_key = input("License key to update: ").strip()
    
    # Load existing license
    license_data = load_license(license_key)
    if not license_data:
        error(f"License not found: {license_key}")
        return
    
    # Get updates
    if args.interactive:
        updates = get_update_input_interactive(license_key, license_data)
    else:
        updates = {}
        
        # Store name update
        if args.store_name:
            updates["store_name"] = args.store_name
        
        # Store location update
        if args.store_location:
            updates["store_location"] = args.store_location.upper()
        
        # Expiry update
        if args.expiry_days:
            updates["expiry_days"] = args.expiry_days
    
    if not updates:
        info("No updates specified.")
        return
    
    # Apply updates
    updated = False
    
    if "store_name" in updates:
        license_data = update_license_store_name(license_data, updates["store_name"])
        updated = True
        success(f"Store name updated to: {updates['store_name']}")
    
    if "store_location" in updates:
        license_data = update_license_store_location(license_data, updates["store_location"])
        updated = True
        success(f"Store location updated to: {updates['store_location']}")
    
    if "expiry_days" in updates:
        license_data = update_license_expiry(license_data, updates["expiry_days"])
        updated = True
        success(f"Expiry updated to {updates['expiry_days']} days from now.")
    
    if updated:
        # Save updated license
        save_license(license_data)
        success(f"License '{license_key}' updated successfully.")
        
        # Show new expiry info
        days_left, is_expired = get_license_expiry_info(license_data)
        if is_expired:
            warning(f"Warning: License is expired! (expired {abs(days_left)} days ago)")
        else:
            info(f"New expiry: {days_left} days remaining")
    else:
        info("No updates made.")

def cmd_delete_license(args):
    """Delete a license file"""
    license_key = args.license_key
    
    if not license_key:
        license_key = input("License key to delete: ").strip()
    
    if not license_key:
        error("License key is required!")
        return
    
    # Load existing license
    license_data = load_license(license_key)
    if not license_data:
        error(f"License not found: {license_key}")
        return
    
    # Show license info
    print("\n" + "=" * 60)
    print(f"  Delete License: {license_key}")
    print("=" * 60)
    print("")
    print(f"  Store Name:     {license_data.get('store_name', 'N/A')}")
    print(f"  Store Location: {license_data.get('store_location', 'N/A')}")
    print(f"  Expiry:         {license_data.get('expiry_date', 'N/A')}")
    print("")
    
    confirm = input("Delete this license? (y/N): ").strip().lower()
    if confirm != 'y' and confirm != 'yes':
        info("License deletion cancelled.")
        return
    
    # Delete the file
    filepath = Path(LICENSE_DIR) / f"{license_key}.lic"
    if filepath.exists():
        filepath.unlink()
        success(f"License '{license_key}' deleted.")
    else:
        error(f"File not found: {filepath}")

# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="License Management Tool for Edge/KPM Package Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create a license (interactive)
  python manage_licenses.py create --interactive
  
  # Create a license (non-interactive)
  python manage_licenses.py create --store-name "SydneyCBD" --store-location NSW --license-key KGS-SYD-2026-1234
  
  # List all licenses
  python manage_licenses.py list
  
  # View a license by key
  python manage_licenses.py view KGS-SYD-2026-1234
  
  # View a license by store details
  python manage_licenses.py view --store-name "SydneyCBD" --store-location NSW
  
  # Update a license (interactive)
  python manage_licenses.py update KGS-SYD-2026-1234 --interactive
  
  # Update only store name
  python manage_licenses.py update KGS-SYD-2026-1234 --store-name "MelbourneCBD"
  
  # Update only store location
  python manage_licenses.py update KGS-SYD-2026-1234 --store-location VIC
  
  # Update only expiry (180 days from now)
  python manage_licenses.py update KGS-SYD-2026-1234 --expiry-days 180
  
  # Delete a license
  python manage_licenses.py delete KGS-SYD-2026-1234

Valid Locations: ACT, NSW, NT, QLD, SA, TAS, VIC, WA
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")
    
    # ========================================================================
    # Create Command
    # ========================================================================
    create_parser = subparsers.add_parser("create", help="Create a license")
    create_parser.add_argument("--store-name", help="Store name")
    create_parser.add_argument("--store-location", help=f"Store location ({', '.join(['ACT', 'NSW', 'NT', 'QLD', 'SA', 'TAS', 'VIC', 'WA'])})")
    create_parser.add_argument("--license-key", help="License key (auto-generated from store name)")
    create_parser.add_argument("--expiry-days", type=int, help=f"Expiry days (default: {DEFAULT_EXPIRY_DAYS})")
    create_parser.add_argument("--interactive", "-i", action="store_true", help="Interactive mode")
    create_parser.add_argument("--upload", "-u", action="store_true", help="Upload to B2 after creation")
    create_parser.set_defaults(func=cmd_create_license)
    
    # ========================================================================
    # List Command
    # ========================================================================
    list_parser = subparsers.add_parser("list", help="List all licenses")
    list_parser.add_argument("--license-dir", help="License directory path")
    list_parser.set_defaults(func=cmd_list_licenses)
    
    # ========================================================================
    # View Command
    # ========================================================================
    view_parser = subparsers.add_parser("view", help="View a license")
    view_parser.add_argument("license_key", nargs="?", help="License key to view")
    view_parser.add_argument("--store-name", help="Store name to look up license")
    view_parser.add_argument("--store-location", help="Store location to look up license")
    view_parser.set_defaults(func=cmd_view_license)
    
    # ========================================================================
    # Update Command
    # ========================================================================
    update_parser = subparsers.add_parser("update", help="Update a license")
    update_parser.add_argument("license_key", nargs="?", help="License key to update")
    update_parser.add_argument("--store-name", help="New store name")
    update_parser.add_argument("--store-location", help=f"New store location ({', '.join(['ACT', 'NSW', 'NT', 'QLD', 'SA', 'TAS', 'VIC', 'WA'])})")
    update_parser.add_argument("--expiry-days", type=int, help="New expiry days from now")
    update_parser.add_argument("--interactive", "-i", action="store_true", help="Interactive mode")
    update_parser.set_defaults(func=cmd_update_license)
    
    # ========================================================================
    # Delete Command
    # ========================================================================
    delete_parser = subparsers.add_parser("delete", help="Delete a license")
    delete_parser.add_argument("license_key", nargs="?", help="License key to delete")
    delete_parser.set_defaults(func=cmd_delete_license)
    
    # ========================================================================
    # Parse and execute
    # ========================================================================
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    if hasattr(args, 'func'):
        args.func(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
