import os
import json
import hashlib
import shutil
import subprocess
import pymysql
from datetime import datetime, timedelta
from pathlib import Path
from backend.config import Config

MASTER_SECRET = "EDGE-PACKAGE-MANAGER-SECRET-2024"

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def hash_password(password: str) -> str:
    """Hash a password using SHA256"""
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def generate_user_signature(username: str, store_id: str, expiry_date: str) -> str:
    """Generate signature for auth file"""
    expected = f"{username}-{store_id}-{expiry_date}-{MASTER_SECRET}"
    return hashlib.sha256(expected.encode('utf-8')).hexdigest()[:16]

def generate_license_signature(store_id: str, license_key: str, expiry_date: str) -> str:
    """Generate signature for license file"""
    expected = f"{store_id}-{license_key}-{expiry_date}-{MASTER_SECRET}"
    return hashlib.sha256(expected.encode('utf-8')).hexdigest()[:16]

def generate_license_key(store_id: str) -> str:
    """Generate a unique license key based on store ID"""
    year = datetime.now().year
    store_suffix = store_id.replace("STORE-", "")
    store_suffix = store_suffix.slice(-3) if hasattr(store_suffix, 'slice') else store_suffix[-3:]
    timestamp_suffix = str(int(datetime.now().timestamp()))[-4:]
    return f"KGS-{store_suffix.toUpperCase() if hasattr(store_suffix, 'toUpperCase') else store_suffix.upper()}-{year}-{timestamp_suffix}"

def calculate_md5(file_path):
    try:
        if os.path.getsize(file_path) > 50 * 1024 * 1024:
            return "File too large to calculate MD5 quickly"
        hasher = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    except Exception as e:
        return f"Error: {str(e)}"

# =============================================================================
# DATABASE HELPERS
# =============================================================================

def get_db_connection():
    return pymysql.connect(
        host=Config.MYSQL_HOST,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
        cursorclass=pymysql.cursors.DictCursor
    )

# =============================================================================
# CLIENT MACHINES & APPROVAL SAFETY
# =============================================================================

def verify_deletion_pin(pin: str) -> bool:
    """Verify approval PIN code for destructive deletion actions"""
    if not pin:
        return False
    return str(pin).strip() == str(Config.DELETE_PIN).strip()

def list_client_machines() -> list:
    """List all registered client store package manager machines from database"""
    machines = []
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM client_machines ORDER BY machine_id ASC")
            rows = cursor.fetchall()
            
            # Seed initial machines if table is empty
            if len(rows) == 0:
                sample_machines = [
                    ("STORE-01-POS", "Kingsleys Belconnen POS-1", "1.3.0", "Online", datetime.now() - timedelta(minutes=5), "[2026-07-20 12:55:01] INFO: Sync check completed. All packages up to date."),
                    ("STORE-02-KIOSK", "Kingsleys Woden Kiosk Main", "1.2.8", "Online", datetime.now() - timedelta(minutes=12), "[2026-07-20 12:48:10] INFO: Package v1.2.8 loaded successfully."),
                    ("STORE-03-SERVER", "Kingsleys Tuggeranong Server", "1.1.5", "Offline", datetime.now() - timedelta(days=2), "[2026-07-18 10:14:22] WARN: Connection timed out during sync attempt.")
                ]
                for m_id, s_name, ver, st, sync_t, logs in sample_machines:
                    cursor.execute(
                        "INSERT INTO client_machines (machine_id, store_name, installed_version, status, last_sync, log_excerpt) VALUES (%s, %s, %s, %s, %s, %s)",
                        (m_id, s_name, ver, st, sync_t, logs)
                    )
                conn.commit()
                cursor.execute("SELECT * FROM client_machines ORDER BY machine_id ASC")
                rows = cursor.fetchall()
                
            for r in rows:
                machines.append({
                    "id": r["id"],
                    "machine_id": r["machine_id"],
                    "store_name": r["store_name"],
                    "installed_version": r["installed_version"],
                    "status": r["status"],
                    "last_sync": r["last_sync"].isoformat() if r["last_sync"] else None,
                    "log_excerpt": r["log_excerpt"]
                })
        conn.close()
    except Exception as e:
        print(f"list_client_machines DB error: {e}")
    return machines

def register_client_heartbeat(machine_id: str, store_name: str, version: str, status: str = 'Online', log_excerpt: str = None) -> dict:
    """Register or update a client machine heartbeat status in MySQL"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO client_machines (machine_id, store_name, installed_version, status, last_sync, log_excerpt)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    store_name = VALUES(store_name),
                    installed_version = VALUES(installed_version),
                    status = VALUES(status),
                    last_sync = VALUES(last_sync),
                    log_excerpt = VALUES(log_excerpt)
            """, (machine_id, store_name, version, status, datetime.now(), log_excerpt))
            conn.commit()
            return {"machine_id": machine_id, "status": status}
    finally:
        conn.close()

def delete_client_machine(machine_id: str) -> bool:
    """Delete client machine entry from MySQL database"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM client_machines WHERE machine_id = %s", (machine_id,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()

# =============================================================================
# USER MANAGEMENT (MySQL DB & Cache files)
# =============================================================================

def list_users(auth_dir: str = None) -> list:
    """List all store users from the database"""
    users = []
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM users ORDER BY username ASC")
            rows = cursor.fetchall()
            for r in rows:
                expiry = r['expiry_date']
                status = "Active" if expiry > datetime.now() else "Expired"
                users.append({
                    "username": r["username"],
                    "role": r.get("role") or "Manager",
                    "store_id": r["store_id"],
                    "store_name": r["store_name"],
                    "issued_date": r["issued_date"].isoformat() if r["issued_date"] else None,
                    "expiry_date": r["expiry_date"].isoformat() if r["expiry_date"] else None,
                    "signature": r["signature"],
                    "status": status
                })
        conn.close()
    except Exception as e:
        print(f"list_users DB error: {e}")
    return users

def create_user(auth_dir: str, username: str, store_id: str, store_name: str, password: str, expiry_days: int = 365, role: str = "Manager") -> dict:
    """Create a new store user in DB and write cache file"""
    username = username.strip()
    if not username:
        raise ValueError("Username is required")
        
    role = role.strip() if role else "Manager"
    issued_date = datetime.now()
    expiry_date = issued_date + timedelta(days=int(expiry_days))
    password_hash = hash_password(password)
    
    signature = generate_user_signature(
        username,
        store_id,
        expiry_date.isoformat()
    )
    
    # 1. Save to DB
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Ensure role column exists
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN role VARCHAR(50) DEFAULT 'Manager'")
                conn.commit()
            except Exception:
                pass
                
            cursor.execute(
                "INSERT INTO users (username, role, store_id, store_name, password_hash, issued_date, expiry_date, signature) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (username, role, store_id, store_name, password_hash, issued_date, expiry_date, signature)
            )
            conn.commit()
    except pymysql.err.IntegrityError:
        conn.close()
        raise FileExistsError(f"User {username} already exists.")
    finally:
        if conn.open:
            conn.close()
            
    # 2. Write Cache file
    auth_path = Path(auth_dir)
    auth_path.mkdir(parents=True, exist_ok=True)
    auth_file = auth_path / f"{username}.auth"
    
    auth_data = {
        "username": username,
        "role": role,
        "store_id": store_id,
        "store_name": store_name,
        "password_hash": password_hash,
        "issued_date": issued_date.isoformat(),
        "expiry_date": expiry_date.isoformat(),
        "signature": signature
    }
    
    with open(auth_file, 'w', encoding='utf-8') as f:
        json.dump(auth_data, f, indent=2)
        
    return auth_data

def update_user(auth_dir: str, username: str, store_id: str, store_name: str, password: str = None, expiry_days: int = None, role: str = None) -> dict:
    """Update user credentials in DB and update cache file"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            # Ensure role column exists
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN role VARCHAR(50) DEFAULT 'Manager'")
                conn.commit()
            except Exception:
                pass

            cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
            user_data = cursor.fetchone()
            if not user_data:
                raise FileNotFoundError(f"User {username} not found.")
                
            new_role = role if role else (user_data.get("role") or "Manager")
            new_store_id = store_id if store_id else user_data["store_id"]
            new_store_name = store_name if store_name else user_data["store_name"]
            
            if password:
                new_password_hash = hash_password(password)
            else:
                new_password_hash = user_data["password_hash"]
                
            if expiry_days is not None:
                current_expiry = user_data['expiry_date']
                new_expiry = current_expiry + timedelta(days=int(expiry_days))
            else:
                new_expiry = user_data['expiry_date']
                
            new_issued_date = datetime.now()
            new_signature = generate_user_signature(
                username,
                new_store_id,
                new_expiry.isoformat()
            )
            
            cursor.execute(
                "UPDATE users SET role=%s, store_id=%s, store_name=%s, password_hash=%s, issued_date=%s, expiry_date=%s, signature=%s WHERE username=%s",
                (new_role, new_store_id, new_store_name, new_password_hash, new_issued_date, new_expiry, new_signature, username)
            )
            conn.commit()
    finally:
        conn.close()
        
    # Write Cache file
    auth_path = Path(auth_dir)
    auth_file = auth_path / f"{username}.auth"
    
    auth_data = {
        "username": username,
        "role": new_role,
        "store_id": new_store_id,
        "store_name": new_store_name,
        "password_hash": new_password_hash,
        "issued_date": new_issued_date.isoformat(),
        "expiry_date": new_expiry.isoformat(),
        "signature": new_signature
    }
    
    with open(auth_file, 'w', encoding='utf-8') as f:
        json.dump(auth_data, f, indent=2)
        
    return auth_data

def delete_user(auth_dir: str, username: str) -> bool:
    """Delete user from DB and delete cache file"""
    deleted = False
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM users WHERE username = %s", (username,))
            conn.commit()
            if cursor.rowcount > 0:
                deleted = True
    finally:
        conn.close()
        
    auth_file = Path(auth_dir) / f"{username}.auth"
    if auth_file.exists():
        os.remove(auth_file)
        deleted = True
        
    return deleted

# =============================================================================
# LICENSE MANAGEMENT (MySQL DB & Cache files)
# =============================================================================

def list_licenses(license_dir: str = None) -> list:
    """List all store licenses from DB"""
    licenses = []
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM licenses ORDER BY license_key ASC")
            rows = cursor.fetchall()
            for r in rows:
                expiry = r['expiry_date']
                now = datetime.now()
                days_left = (expiry - now).days
                
                if days_left > 0:
                    status = "Active"
                elif days_left == 0:
                    status = "Expires Today"
                else:
                    status = "Expired"
                    
                licenses.append({
                    "store_id": r["store_id"],
                    "store_name": r["store_name"],
                    "license_key": r["license_key"],
                    "issued_date": r["issued_date"].isoformat() if r["issued_date"] else None,
                    "expiry_date": r["expiry_date"].isoformat() if r["expiry_date"] else None,
                    "signature": r["signature"],
                    "status": status,
                    "days_left": days_left
                })
        conn.close()
    except Exception as e:
        print(f"list_licenses DB error: {e}")
    return licenses

def create_license(license_dir: str, store_id: str, store_name: str, license_key: str = None, expiry_days: int = 365) -> dict:
    """Create a new store license in DB and write cache file"""
    store_id = store_id.strip()
    store_name = store_name.strip()
    
    if not store_id or not store_name:
        raise ValueError("Store ID and Store Name are required")
        
    if not license_key:
        license_key = generate_license_key(store_id)
    else:
        license_key = license_key.strip()
        
    issued_date = datetime.now()
    expiry_date = issued_date + timedelta(days=int(expiry_days))
    
    signature = generate_license_signature(
        store_id,
        license_key,
        expiry_date.isoformat()
    )
    
    # 1. Save to DB
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO licenses (license_key, store_id, store_name, issued_date, expiry_date, signature) VALUES (%s, %s, %s, %s, %s, %s)",
                (license_key, store_id, store_name, issued_date, expiry_date, signature)
            )
            conn.commit()
    except pymysql.err.IntegrityError:
        conn.close()
        raise FileExistsError(f"License with key {license_key} already exists.")
    finally:
        if conn.open:
            conn.close()
            
    # 2. Write Cache file
    lic_path = Path(license_dir)
    lic_path.mkdir(parents=True, exist_ok=True)
    lic_file = lic_path / f"{license_key}.lic"
    
    license_data = {
        "store_id": store_id,
        "store_name": store_name,
        "license_key": license_key,
        "issued_date": issued_date.isoformat(),
        "expiry_date": expiry_date.isoformat(),
        "signature": signature
    }
    
    with open(lic_file, 'w', encoding='utf-8') as f:
        json.dump(license_data, f, indent=2)
        
    return license_data

def update_license(license_dir: str, license_key: str, days: int = None, expiry_date: str = None) -> dict:
    """Update store license expiry in DB and update cache file"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM licenses WHERE license_key = %s", (license_key,))
            license_data = cursor.fetchone()
            if not license_data:
                raise FileNotFoundError(f"License key {license_key} not found.")
                
            issued_date = datetime.now()
            
            if expiry_date:
                try:
                    new_expiry = datetime.fromisoformat(expiry_date)
                except ValueError:
                    try:
                        new_expiry = datetime.strptime(expiry_date, "%Y-%m-%d")
                    except ValueError:
                        raise ValueError("Invalid expiry date format. Use YYYY-MM-DD or ISO format.")
            elif days is not None:
                current_expiry = license_data['expiry_date']
                new_expiry = current_expiry + timedelta(days=int(days))
            else:
                current_expiry = license_data['expiry_date']
                new_expiry = current_expiry + timedelta(days=365)
                
            new_signature = generate_license_signature(
                license_data['store_id'],
                license_key,
                new_expiry.isoformat()
            )
            
            cursor.execute(
                "UPDATE licenses SET issued_date=%s, expiry_date=%s, signature=%s WHERE license_key=%s",
                (issued_date, new_expiry, new_signature, license_key)
            )
            conn.commit()
    finally:
        conn.close()
        
    # Write Cache file
    lic_path = Path(license_dir)
    lic_file = lic_path / f"{license_key}.lic"
    
    lic_data = {
        "store_id": license_data['store_id'],
        "store_name": license_data['store_name'],
        "license_key": license_key,
        "issued_date": issued_date.isoformat(),
        "expiry_date": new_expiry.isoformat(),
        "signature": new_signature
    }
    
    lic_path.mkdir(parents=True, exist_ok=True)
    with open(lic_file, 'w', encoding='utf-8') as f:
        json.dump(lic_data, f, indent=2)
        
    return lic_data

def delete_license(license_dir: str, license_key: str) -> bool:
    """Delete license from DB and delete cache file"""
    deleted = False
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM licenses WHERE license_key = %s", (license_key,))
            conn.commit()
            if cursor.rowcount > 0:
                deleted = True
    finally:
        conn.close()
        
    lic_file = Path(license_dir) / f"{license_key}.lic"
    if lic_file.exists():
        os.remove(lic_file)
        deleted = True
        
    return deleted

# =============================================================================
# REMOTE CLI STORAGE SYNC OPERATIONS
# =============================================================================

def sync_license_to_b2(license_dir: str, license_key: str) -> dict:
    """Run CLI upload command to B2, or return simulation details if CLI is not found"""
    lic_file = Path(license_dir) / f"{license_key}.lic"
    if not lic_file.exists():
        raise FileNotFoundError(f"License file not found: {lic_file}")
        
    cmd = f'b2 upload-file kingsleys-datastore "{lic_file}" package-managers/edge/licenses/{license_key}.lic'
    
    # Check if b2 CLI is available
    if not shutil.which("b2"):
        return {
            "success": True,
            "simulated": True,
            "cmd": cmd,
            "output": f"Simulated: Uploading {license_key}.lic to B2 bucket 'kingsleys-datastore'.\nb2 CLI tool is not installed or configured, but the upload script generated command successfully."
        }
        
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
        if result.returncode == 0:
            return {
                "success": True,
                "simulated": False,
                "cmd": cmd,
                "output": result.stdout
            }
        else:
            return {
                "success": False,
                "simulated": False,
                "cmd": cmd,
                "error": result.stderr or "Unknown error running B2 CLI command"
            }
    except Exception as e:
        return {
            "success": False,
            "simulated": False,
            "cmd": cmd,
            "error": str(e)
        }

# =============================================================================
# PACKAGE ADMINISTRATION (repository1/index.json, repository2/index.json)
# =============================================================================

def get_packages_catalog(repo_dir: str) -> dict:
    """Read index.json from a repository and return its contents"""
    index_file = Path(repo_dir) / "index.json"
    if not index_file.exists():
        return {"version": "1.0", "last_updated": "", "total_packages": 0, "packages": {}}
        
    try:
        with open(index_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {"version": "1.0", "last_updated": "", "total_packages": 0, "packages": {}}

def write_packages_catalog(repo_dir: str, catalog: dict):
    """Write package catalog back to repository's index.json"""
    index_file = Path(repo_dir) / "index.json"
    os.makedirs(os.path.dirname(index_file), exist_ok=True)
    with open(index_file, 'w', encoding='utf-8') as f:
        json.dump(catalog, f, indent=4)

def update_index_metadata(repo1_dir: str, repo2_dir: str, raw_json_str: str):
    """Overwrite the full packages catalog index.json contents in both repos"""
    # Parse to ensure it is valid JSON
    catalog = json.loads(raw_json_str)
    
    # Write to both repositories
    write_packages_catalog(repo1_dir, catalog)
    write_packages_catalog(repo2_dir, catalog)
    
    return catalog

def register_package_upload(repo1_dir: str, repo2_dir: str, package_name: str, version: str, filename: str, description: str, release_date: str = None, changelog: str = ""):
    """Add a new version entry into the packages index catalog for both repositories"""
    if not package_name or not version or not filename:
        raise ValueError("Package Name, Version, and Filename are required")
        
    # Read index.json from repo1 as master
    catalog = get_packages_catalog(repo1_dir)
    
    packages = catalog.get("packages", {})
    if package_name not in packages:
        # Create new package entry
        packages[package_name] = {
            "name": package_name,
            "current_version": version,
            "description": description or package_name,
            "versions": []
        }
    else:
        # Update existing
        packages[package_name]["current_version"] = version
        if description:
            packages[package_name]["description"] = description
            
    # Check if this version already exists
    versions_list = packages[package_name]["versions"]
    version_exists = False
    
    if not release_date:
        release_date = datetime.now().strftime("%Y-%m-%d")
        
    new_version_entry = {
        "version": version,
        "file": filename,
        "download_url": f"/packages/{filename}",
        "release_date": release_date,
        "changelog": changelog
    }
    
    # Remove version if already exists, then insert at start
    packages[package_name]["versions"] = [v for v in versions_list if v.get("version") != version]
    packages[package_name]["versions"].insert(0, new_version_entry)
    
    catalog["packages"] = packages
    catalog["total_packages"] = len(packages)
    catalog["last_updated"] = datetime.now().isoformat()
    
    # Save index.json to both repos
    write_packages_catalog(repo1_dir, catalog)
    write_packages_catalog(repo2_dir, catalog)
    
    return catalog

# =============================================================================
# REPOSITORY SYNCHRONIZATION
# =============================================================================

def compare_repositories(repo1_dir: str, repo2_dir: str) -> dict:
    """Compare files under packages/ and index.json between Repo 1 and Repo 2"""
    r1 = Path(repo1_dir)
    r2 = Path(repo2_dir)
    
    p1_dir = r1 / "packages"
    p2_dir = r2 / "packages"
    
    p1_files = set(os.listdir(p1_dir)) if p1_dir.exists() else set()
    p2_files = set(os.listdir(p2_dir)) if p2_dir.exists() else set()
    
    only_in_repo1 = list(p1_files - p2_files)
    only_in_repo2 = list(p2_files - p1_files)
    
    common_files = p1_files & p2_files
    mismatches = []
    
    for f in common_files:
        path1 = p1_dir / f
        path2 = p2_dir / f
        
        md5_1 = calculate_md5(path1)
        md5_2 = calculate_md5(path2)
        
        size1 = os.path.getsize(path1)
        size2 = os.path.getsize(path2)
        
        if md5_1 != md5_2 or size1 != size2:
            mismatches.append({
                "file": f,
                "repo1_size": size1,
                "repo2_size": size2,
                "repo1_md5": md5_1,
                "repo2_md5": md5_2
            })
            
    # Check index.json contents
    index1_file = r1 / "index.json"
    index2_file = r2 / "index.json"
    
    idx1_exists = index1_file.exists()
    idx2_exists = index2_file.exists()
    
    idx_synced = False
    idx1_updated = ""
    idx2_updated = ""
    
    if idx1_exists and idx2_exists:
        try:
            with open(index1_file, 'r', encoding='utf-8') as f:
                cat1 = json.load(f)
            with open(index2_file, 'r', encoding='utf-8') as f:
                cat2 = json.load(f)
            idx1_updated = cat1.get("last_updated", "")
            idx2_updated = cat2.get("last_updated", "")
            idx_synced = (json.dumps(cat1, sort_keys=True) == json.dumps(cat2, sort_keys=True))
        except Exception:
            pass
    elif not idx1_exists and not idx2_exists:
        idx_synced = True
        
    return {
        "repo1_only": only_in_repo1,
        "repo2_only": only_in_repo2,
        "mismatching_files": mismatches,
        "index_json_in_sync": idx_synced,
        "repo1_index_last_updated": idx1_updated,
        "repo2_index_last_updated": idx2_updated,
        "repo1_total_files": len(p1_files),
        "repo2_total_files": len(p2_files)
    }

def sync_repositories(repo1_dir: str, repo2_dir: str) -> dict:
    """Sync files bidirectionally between repository 1 and repository 2"""
    r1 = Path(repo1_dir)
    r2 = Path(repo2_dir)
    
    p1_dir = r1 / "packages"
    p2_dir = r2 / "packages"
    
    p1_dir.mkdir(parents=True, exist_ok=True)
    p2_dir.mkdir(parents=True, exist_ok=True)
    
    comparison = compare_repositories(repo1_dir, repo2_dir)
    copied_to_repo2 = []
    copied_to_repo1 = []
    synced_index = False
    
    # 1. Copy files unique to Repo 1 to Repo 2
    for f in comparison["repo1_only"]:
        src = p1_dir / f
        dst = p2_dir / f
        shutil.copy2(src, dst)
        copied_to_repo2.append(f)
        
    # 2. Copy files unique to Repo 2 to Repo 1
    for f in comparison["repo2_only"]:
        src = p2_dir / f
        dst = p1_dir / f
        shutil.copy2(src, dst)
        copied_to_repo1.append(f)
        
    # 3. Handle mismatches (overwrite with Repo1 as primary source)
    for m in comparison["mismatching_files"]:
        f = m["file"]
        # Overwrite Repo 2 with Repo 1's version
        src = p1_dir / f
        dst = p2_dir / f
        shutil.copy2(src, dst)
        copied_to_repo2.append(f)
        
    # 4. Sync index.json (take the one with newer last_updated or Repo 1)
    index1_file = r1 / "index.json"
    index2_file = r2 / "index.json"
    
    if index1_file.exists() and index2_file.exists():
        if not comparison["index_json_in_sync"]:
            # Copy index1 to index2
            shutil.copy2(index1_file, index2_file)
            synced_index = True
    elif index1_file.exists():
        shutil.copy2(index1_file, index2_file)
        synced_index = True
    elif index2_file.exists():
        shutil.copy2(index2_file, index1_file)
        synced_index = True
        
    return {
        "success": True,
        "copied_to_repo2": copied_to_repo2,
        "copied_to_repo1": copied_to_repo1,
        "index_json_synced": synced_index
    }
