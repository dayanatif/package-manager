#!/usr/bin/env python3
# =============================================================================
# User Management Tool for Edge/KPM Package Manager
# =============================================================================
# Description: Simple user creation and management with role support
# Usage: python manage_users.py [command] [options]
# =============================================================================

import json
import hashlib
import getpass
import os
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# =============================================================================
# CONFIGURATION
# =============================================================================
MASTER_SECRET = "EDGE-PACKAGE-MANAGER-SECRET-2024"  # MUST MATCH edge.py
AUTH_DIR = "auth"  # Directory to save auth files
DEFAULT_EXPIRY_DAYS = 365  # Default expiry in days

# B2 Configuration
B2_BASE_URL = "https://f005.backblazeb2.com/file/kingsleys-datastore"
B2_AUTH_PATH = "/auth"

# Valid roles
VALID_ROLES = ["admin", "manager", "user"]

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
# AUTH FILE FUNCTIONS
# =============================================================================

def hash_password(password: str) -> str:
    """Hash a password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def generate_signature(username: str, role: str, expiry_date: str) -> str:
    """Generate signature for auth file - INCLUDES ROLE"""
    expected = f"{username}-{role}-{expiry_date}-{MASTER_SECRET}"
    return hashlib.sha256(expected.encode()).hexdigest()[:16]

def create_user_auth(
    username: str, 
    role: str,  # admin, manager, user
    password: str, 
    expiry_days: int = 365
) -> dict:
    """Create a user auth data dictionary with role"""
    issued_date = datetime.now()
    expiry_date = issued_date + timedelta(days=expiry_days)
    password_hash = hash_password(password)
    
    auth_data = {
        "username": username,
        "role": role,  # ROLE IS STORED IN AUTH FILE
        "password_hash": password_hash,
        "issued_date": issued_date.isoformat(),
        "expiry_date": expiry_date.isoformat()
    }
    
    # Generate signature - INCLUDES ROLE
    auth_data["signature"] = generate_signature(
        username,
        role,
        expiry_date.isoformat()
    )
    
    return auth_data

def save_user_auth(auth_data: dict, output_dir: str = AUTH_DIR) -> Path:
    """Save auth file locally"""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    filename = f"{auth_data['username']}.auth"
    filepath = Path(output_dir) / filename
    
    with open(filepath, 'w') as f:
        json.dump(auth_data, f, indent=2)
    
    return filepath

def load_auth_file(username: str, auth_dir: str = AUTH_DIR) -> Optional[dict]:
    """Load an existing auth file"""
    filepath = Path(auth_dir) / f"{username}.auth"
    if not filepath.exists():
        return None
    
    try:
        with open(filepath, 'r') as f:
            return json.load(f)
    except:
        return None

def update_auth_password(auth_data: dict, new_password: str) -> dict:
    """Update password in auth data"""
    auth_data["password_hash"] = hash_password(new_password)
    auth_data["signature"] = generate_signature(
        auth_data["username"],
        auth_data["role"],
        auth_data["expiry_date"]
    )
    return auth_data

def update_auth_expiry(auth_data: dict, expiry_days: int) -> dict:
    """Update expiry date in auth data"""
    new_expiry = datetime.now() + timedelta(days=expiry_days)
    auth_data["expiry_date"] = new_expiry.isoformat()
    auth_data["signature"] = generate_signature(
        auth_data["username"],
        auth_data["role"],
        auth_data["expiry_date"]
    )
    return auth_data

def update_auth_role(auth_data: dict, new_role: str) -> dict:
    """Update role in auth data"""
    auth_data["role"] = new_role
    auth_data["signature"] = generate_signature(
        auth_data["username"],
        new_role,
        auth_data["expiry_date"]
    )
    return auth_data

def get_auth_expiry_info(auth_data: dict) -> Tuple[int, bool]:
    """Get expiry info: (days_left, is_expired)"""
    expiry_date = datetime.fromisoformat(auth_data["expiry_date"])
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

def get_user_input_interactive() -> dict:
    """Get user input interactively for user creation"""
    print("\n" + "=" * 60)
    print("  Create User")
    print("=" * 60)
    print("")
    print("Enter user details:")
    print("")
    
    # Username (required)
    while True:
        username = input("Username: ").strip()
        if username:
            break
        print("  ⚠ Username is required!")
    
    # Role selection
    print("")
    print(f"Valid Roles: {', '.join(VALID_ROLES)}")
    while True:
        role = input("Role (admin/manager/user): ").strip().lower()
        if role in VALID_ROLES:
            break
        print(f"  ⚠ Role must be one of: {', '.join(VALID_ROLES)}")
    
    # Password (required, hidden)
    while True:
        password = getpass.getpass("Password: ")
        if password:
            confirm = getpass.getpass("Confirm Password: ")
            if password == confirm:
                break
            print("  ⚠ Passwords do not match!")
        else:
            print("  ⚠ Password is required!")
    
    # Expiry days (optional)
    expiry_input = input(f"Expiry days (default: {DEFAULT_EXPIRY_DAYS}): ").strip()
    if expiry_input:
        try:
            expiry_days = int(expiry_input)
        except ValueError:
            print(f"  ⚠ Invalid number, using default: {DEFAULT_EXPIRY_DAYS}")
            expiry_days = DEFAULT_EXPIRY_DAYS
    else:
        expiry_days = DEFAULT_EXPIRY_DAYS
    
    return {
        "username": username,
        "role": role,
        "password": password,
        "expiry_days": expiry_days
    }

def get_update_input_interactive(username: str, auth_data: dict) -> dict:
    """Get user input interactively for updating a user"""
    print("\n" + "=" * 60)
    print(f"  Update User: {username}")
    print("=" * 60)
    print("")
    
    # Show current info
    days_left, is_expired = get_auth_expiry_info(auth_data)
    expiry_status = f"{Colors.RED}EXPIRED{Colors.END}" if is_expired else f"{days_left} days left"
    
    print(f"  Current Role: {auth_data.get('role', 'user')}")
    print(f"  Issued:       {auth_data.get('issued_date', 'N/A')}")
    print(f"  Expiry:       {auth_data.get('expiry_date', 'N/A')} ({expiry_status})")
    print("")
    
    updates = {}
    
    # Update Role
    update_role = input("Update role? (y/N): ").strip().lower()
    if update_role in ['y', 'yes']:
        print(f"Valid Roles: {', '.join(VALID_ROLES)}")
        while True:
            new_role = input("New Role (admin/manager/user): ").strip().lower()
            if new_role in VALID_ROLES:
                updates["role"] = new_role
                break
            print(f"  ⚠ Role must be one of: {', '.join(VALID_ROLES)}")
    
    # Update Password
    update_password = input("Update password? (y/N): ").strip().lower()
    if update_password in ['y', 'yes']:
        while True:
            new_password = getpass.getpass("New Password: ")
            if new_password:
                confirm = getpass.getpass("Confirm Password: ")
                if new_password == confirm:
                    updates["password"] = new_password
                    break
                print("  ⚠ Passwords do not match!")
            else:
                print("  ⚠ Password cannot be empty!")
    
    # Update Expiry
    update_expiry = input("Update expiry? (y/N): ").strip().lower()
    if update_expiry in ['y', 'yes']:
        expiry_input = input(f"New expiry days: ").strip()
        if expiry_input:
            try:
                expiry_days = int(expiry_input)
                updates["expiry_days"] = expiry_days
            except ValueError:
                print(f"  ⚠ Invalid number, using default: {DEFAULT_EXPIRY_DAYS}")
                updates["expiry_days"] = DEFAULT_EXPIRY_DAYS
        else:
            updates["expiry_days"] = DEFAULT_EXPIRY_DAYS
    
    return updates

# =============================================================================
# COMMANDS
# =============================================================================

def cmd_create_user(args):
    """Create a new user with role"""
    if args.interactive or not args.username:
        user = get_user_input_interactive()
    else:
        # Non-interactive mode
        if not all([args.username, args.role, args.password]):
            error("Missing required arguments. Use --help for usage.")
            return
        
        if args.role not in VALID_ROLES:
            error(f"Invalid role. Must be one of: {', '.join(VALID_ROLES)}")
            return
        
        user = {
            "username": args.username,
            "role": args.role,
            "password": args.password,
            "expiry_days": args.expiry_days or DEFAULT_EXPIRY_DAYS
        }
    
    # Check if user already exists
    existing = load_auth_file(user["username"])
    if existing:
        overwrite = input(f"\nUser '{user['username']}' already exists. Overwrite? (y/N): ").strip().lower()
        if overwrite != 'y' and overwrite != 'yes':
            info("User creation cancelled.")
            return
    
    # Show summary
    print("\n" + "=" * 60)
    print("  User Summary")
    print("=" * 60)
    print(f"\n  Username:    {user['username']}")
    print(f"  Role:        {user['role']}")
    print(f"  Expiry Days: {user['expiry_days']}")
    print("")
    
    confirm = input("Create this user? (y/N): ").strip().lower()
    if confirm != 'y' and confirm != 'yes':
        info("User creation cancelled.")
        return
    
    # Create the auth file
    auth_data = create_user_auth(
        username=user["username"],
        role=user["role"],
        password=user["password"],
        expiry_days=user["expiry_days"]
    )
    
    local_path = save_user_auth(auth_data)
    success(f"Auth file created: {local_path}")
    
    # Upload to B2 if requested
    if args.upload:
        upload_to_b2_file(local_path, f"{B2_AUTH_PATH}/{local_path.name}")
    
    # Show file info
    print("\n" + "=" * 60)
    print("  File Information")
    print("=" * 60)
    print("")
    print(f"  File: {local_path.name}")
    print(f"  Location: {local_path}")
    print(f"  Role: {user['role']}")
    print("")
    print("  To use this auth file:")
    print(f"  1. Upload {local_path.name} to B2: {B2_BASE_URL}{B2_AUTH_PATH}/")
    print(f"  2. Or copy to: C:\\ProgramData\\Edge\\auth\\")
    print("")

def cmd_list_users(args):
    """List all users with their roles"""
    print("\n" + "=" * 70)
    print("  Users")
    print("=" * 70)
    print("")
    
    auth_dir = Path(args.auth_dir or AUTH_DIR)
    if not auth_dir.exists():
        info("No auth directory found.")
        return
    
    auth_files = list(auth_dir.glob("*.auth"))
    if not auth_files:
        info("No auth files found.")
        return
    
    # Print header
    print(f"{'Username':<20} {'Role':<10} {'Issued':<25} {'Expiry':<25} {'Status':<10}")
    print("-" * 90)
    
    for filepath in sorted(auth_files):
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)
            
            username = data.get("username", filepath.stem)
            role = data.get("role", "user")
            issued = data.get("issued_date", "N/A")[:16]
            expiry = data.get("expiry_date", "N/A")[:16]
            
            # Calculate expiry status
            status = "Active"
            try:
                expiry_date = datetime.fromisoformat(data["expiry_date"])
                days_left = (expiry_date - datetime.now()).days
                if days_left < 0:
                    status = f"{Colors.RED}EXPIRED{Colors.END}"
                elif days_left < 30:
                    status = f"{Colors.YELLOW}{days_left}d left{Colors.END}"
                else:
                    status = f"{Colors.GREEN}Active{Colors.END}"
            except:
                pass
            
            # Color the role
            if role == "admin":
                role_display = f"{Colors.GREEN}admin{Colors.END}"
            elif role == "manager":
                role_display = f"{Colors.YELLOW}manager{Colors.END}"
            else:
                role_display = f"{Colors.WHITE}user{Colors.END}"
            
            print(f"{username:<20} {role_display:<10} {issued:<25} {expiry:<25} {status}")
        except Exception as e:
            print(f"{filepath.stem:<20} ERROR: {e}")
    
    print("")

def cmd_view_user(args):
    """View a user's details"""
    username = args.username
    if not username:
        username = input("Username to view: ").strip()
    
    if not username:
        error("Username is required!")
        return
    
    # Load existing auth file
    auth_data = load_auth_file(username)
    if not auth_data:
        error(f"User '{username}' not found.")
        return
    
    # Show user details
    print("\n" + "=" * 60)
    print(f"  User Details: {username}")
    print("=" * 60)
    print("")
    
    days_left, is_expired = get_auth_expiry_info(auth_data)
    expiry_status = f"{Colors.RED}EXPIRED{Colors.END}" if is_expired else f"{days_left} days remaining"
    
    print(f"  Username:    {auth_data.get('username', 'N/A')}")
    print(f"  Role:        {auth_data.get('role', 'user')}")
    print(f"  Issued Date: {auth_data.get('issued_date', 'N/A')}")
    print(f"  Expiry Date: {auth_data.get('expiry_date', 'N/A')}")
    print(f"  Status:      {expiry_status}")
    print("")

def cmd_update_user(args):
    """Update a user (password, expiry, or role)"""
    username = args.username
    if not username:
        username = input("Username to update: ").strip()
    
    if not username:
        error("Username is required!")
        return
    
    # Load existing auth file
    auth_data = load_auth_file(username)
    if not auth_data:
        error(f"User '{username}' not found.")
        return
    
    # Get updates
    if args.interactive:
        updates = get_update_input_interactive(username, auth_data)
    else:
        updates = {}
        
        # Role update
        if args.role:
            if args.role not in VALID_ROLES:
                error(f"Invalid role. Must be one of: {', '.join(VALID_ROLES)}")
                return
            updates["role"] = args.role
        
        # Password update
        if args.password:
            updates["password"] = args.password
        
        # Expiry update
        if args.expiry_days:
            updates["expiry_days"] = args.expiry_days
    
    if not updates:
        info("No updates specified.")
        return
    
    # Apply updates
    updated = False
    
    if "role" in updates:
        old_role = auth_data.get("role", "user")
        auth_data = update_auth_role(auth_data, updates["role"])
        updated = True
        success(f"Role updated from '{old_role}' to '{updates['role']}'")
    
    if "password" in updates:
        auth_data = update_auth_password(auth_data, updates["password"])
        updated = True
        success("Password updated.")
    
    if "expiry_days" in updates:
        auth_data = update_auth_expiry(auth_data, updates["expiry_days"])
        updated = True
        success(f"Expiry updated to {updates['expiry_days']} days from now.")
    
    if updated:
        # Save updated auth file
        save_user_auth(auth_data)
        success(f"User '{username}' updated successfully.")
        
        # Show new expiry info
        days_left, is_expired = get_auth_expiry_info(auth_data)
        if is_expired:
            warning(f"Warning: User is expired! (expired {abs(days_left)} days ago)")
        else:
            info(f"New expiry: {days_left} days remaining")
    else:
        info("No updates made.")

# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="User Management Tool for Edge/KPM Package Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create a user (interactive)
  python manage_users.py create --interactive
  
  # Create a manager user
  python manage_users.py create --username kashif --role manager --password gohar
  
  # Create an admin user
  python manage_users.py create --username ts-admin --role admin --password admin123
  
  # Create a regular user
  python manage_users.py create --username usman --role user --password user123
  
  # List all users
  python manage_users.py list
  
  # View a specific user
  python manage_users.py view kashif
  
  # Update a user (interactive)
  python manage_users.py update kashif --interactive
  
  # Update only role
  python manage_users.py update kashif --role admin
  
  # Update only password
  python manage_users.py update kashif --password newpass
  
  # Update only expiry (180 days from now)
  python manage_users.py update kashif --expiry-days 180
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")
    
    # ========================================================================
    # Create Command
    # ========================================================================
    create_parser = subparsers.add_parser("create", help="Create a user")
    create_parser.add_argument("--username", help="Username")
    create_parser.add_argument("--role", help=f"Role ({', '.join(VALID_ROLES)})")
    create_parser.add_argument("--password", help="Password")
    create_parser.add_argument("--expiry-days", type=int, help=f"Expiry days (default: {DEFAULT_EXPIRY_DAYS})")
    create_parser.add_argument("--interactive", "-i", action="store_true", help="Interactive mode")
    create_parser.add_argument("--upload", "-u", action="store_true", help="Upload to B2 after creation")
    create_parser.set_defaults(func=cmd_create_user)
    
    # ========================================================================
    # List Command
    # ========================================================================
    list_parser = subparsers.add_parser("list", help="List all users")
    list_parser.add_argument("--auth-dir", help="Auth directory path")
    list_parser.set_defaults(func=cmd_list_users)
    
    # ========================================================================
    # View Command
    # ========================================================================
    view_parser = subparsers.add_parser("view", help="View a user's details")
    view_parser.add_argument("username", nargs="?", help="Username to view")
    view_parser.set_defaults(func=cmd_view_user)
    
    # ========================================================================
    # Update Command
    # ========================================================================
    update_parser = subparsers.add_parser("update", help="Update a user")
    update_parser.add_argument("username", nargs="?", help="Username to update")
    update_parser.add_argument("--role", help=f"New role ({', '.join(VALID_ROLES)})")
    update_parser.add_argument("--password", help="New password")
    update_parser.add_argument("--expiry-days", type=int, help="New expiry days from now")
    update_parser.add_argument("--interactive", "-i", action="store_true", help="Interactive mode")
    update_parser.set_defaults(func=cmd_update_user)
    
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