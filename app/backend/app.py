import os
import shutil
import time
import json
import pymysql
from datetime import datetime
from flask import Flask, jsonify, request, send_file, render_template, session
from functools import wraps

from backend.config import Config
from backend.file_operations import (
    resolve_path,
    list_directory,
    get_file_info,
    create_folder,
    delete_items,
    rename_item,
    move_items,
    copy_items,
    compress_items,
    extract_archive,
    search_files
)
import backend.admin_operations as admin_ops


app = Flask(
    __name__,
    static_folder='../frontend/static',
    template_folder='../frontend/templates'
)
app.config.from_object(Config)

# Enable custom session encryption secret
app.secret_key = Config.SECRET_KEY

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if Config.APP_PASSWORD and not session.get('authenticated'):
            # Return JSON for APIs, or redirect/render simple state
            if request.path.startswith('/api/') or request.path.startswith('/download/') or request.path.startswith('/view/'):
                return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('role') != 'admin':
            return jsonify({"error": "Forbidden: Admin access required"}), 403
        return f(*args, **kwargs)
    return decorated_function

# Auth endpoints
@app.route('/api/auth/status', methods=['GET'])
def auth_status():
    return jsonify({
        "required": bool(Config.APP_PASSWORD),
        "authenticated": session.get('authenticated', False),
        "role": session.get('role', 'guest'),
        "username": session.get('username', ''),
        "store_id": session.get('store_id', '')
    })

@app.route('/api/auth/login', methods=['POST'])
def auth_login():
    data = request.json or {}
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    # 1. Admin login (username must be 'admin')
    if username.lower() == 'admin' and Config.APP_PASSWORD and password == Config.APP_PASSWORD:
        session['authenticated'] = True
        session['role'] = 'admin'
        session['username'] = 'admin'
        return jsonify({"success": True, "role": "admin"})
        
    # 2. Store user login (query DB)
    if username:
        conn = None
        try:
            conn = admin_ops.get_db_connection()
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
                user = cursor.fetchone()
                if user:
                    hashed = admin_ops.hash_password(password)
                    if user['password_hash'] == hashed:
                        if user['expiry_date'] > datetime.now():
                            session['authenticated'] = True
                            session['role'] = 'store_user'
                            session['username'] = user['username']
                            session['store_id'] = user['store_id']
                            return jsonify({"success": True, "role": "store_user", "store_id": user['store_id']})
                        else:
                            return jsonify({"success": False, "error": "User profile has expired"}), 401
        except Exception as e:
            print(f"Login database error: {e}")
        finally:
            if conn:
                conn.close()
                
    return jsonify({"success": False, "error": "Invalid username or password"}), 401

@app.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    session.pop('authenticated', None)
    session.pop('role', None)
    session.pop('username', None)
    session.pop('store_id', None)
    return jsonify({"success": True})

# Frontend Serving
@app.route('/')
def landing():
    # Render the stunning marketing landing page
    return render_template('landing.html')

@app.route('/terms')
def terms():
    # Render the terms & policy page
    return render_template('terms.html')

@app.route('/console')
@app.route('/folder/<path:subpath>')
def index(subpath=None):
    # Just render the single page application template
    return render_template('index.html')

@app.route('/favicon.ico')
def favicon():
    return send_file(os.path.join(app.root_path, '../frontend/static/img/logo.png'), mimetype='image/png')

# Core File System APIs
@app.route('/api/list', methods=['GET'])
@login_required
def api_list():
    path = request.args.get('path', '')
    try:
        data = list_directory(path)
        return jsonify(data)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/info', methods=['GET'])
@login_required
def api_info():
    path = request.args.get('path', '')
    try:
        info = get_file_info(path)
        return jsonify(info)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/download/<path:filepath>', methods=['GET'])
@login_required
def api_download(filepath):
    try:
        real_path = resolve_path(filepath)
        if not os.path.exists(real_path) or os.path.isdir(real_path):
            return "File not found", 404
        return send_file(real_path, as_attachment=True)
    except Exception as e:
        return str(e), 400

@app.route('/view/<path:filepath>', methods=['GET'])
@login_required
def api_view(filepath):
    try:
        real_path = resolve_path(filepath)
        if not os.path.exists(real_path) or os.path.isdir(real_path):
            return "File not found", 404
        # Send inline file (so browser image viewer can show it, or text is sent raw)
        return send_file(real_path, as_attachment=False)
    except Exception as e:
        return str(e), 400

@app.route('/api/upload', methods=['POST'])
@login_required
def api_upload():
    try:
        target_dir = request.form.get('path', '')
        real_dir = resolve_path(target_dir)
        if not os.path.isdir(real_dir):
            return jsonify({"error": "Target is not a directory"}), 400
            
        if 'file' not in request.files:
            return jsonify({"error": "No file uploaded"}), 400
            
        files = request.files.getlist('file')
        uploaded_files = []
        for file in files:
            if file.filename == '':
                continue
            filename = os.path.basename(file.filename)
            dest_path = os.path.join(real_dir, filename)
            # Extra safety check
            if not dest_path.startswith(Config.ROOT_PATH):
                return jsonify({"error": "Access denied"}), 403
            file.save(dest_path)
            uploaded_files.append(filename)
            
        return jsonify({"success": True, "files": uploaded_files})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/delete', methods=['POST'])
@login_required
def api_delete():
    try:
        data = request.json or {}
        paths = data.get('paths', [])
        pin = data.get('pin', '')
        if not admin_ops.verify_deletion_pin(pin):
            return jsonify({"error": "Invalid approval PIN code. Deletion cancelled."}), 403
        if not paths:
            return jsonify({"error": "No paths provided"}), 400
        delete_items(paths)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/rename', methods=['POST'])
@login_required
def api_rename():
    try:
        data = request.json or {}
        path = data.get('path', '')
        new_name = data.get('new_name', '')
        if not path or not new_name:
            return jsonify({"error": "Missing path or new name"}), 400
        new_path = rename_item(path, new_name)
        return jsonify({"success": True, "new_path": new_path})
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/create_folder', methods=['POST'])
@login_required
def api_create_folder():
    try:
        data = request.json or {}
        parent_path = data.get('parent_path', '')
        folder_name = data.get('folder_name', '')
        if not folder_name:
            return jsonify({"error": "Missing folder name"}), 400
        new_path = create_folder(parent_path, folder_name)
        return jsonify({"success": True, "new_path": new_path})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/move', methods=['POST'])
@login_required
def api_move():
    try:
        data = request.json or {}
        paths = data.get('paths', [])
        dst_folder = data.get('dst_folder', '')
        if not paths:
            return jsonify({"error": "No paths to move"}), 400
        move_items(paths, dst_folder)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/copy', methods=['POST'])
@login_required
def api_copy():
    try:
        data = request.json or {}
        paths = data.get('paths', [])
        dst_folder = data.get('dst_folder', '')
        if not paths:
            return jsonify({"error": "No paths to copy"}), 400
        copy_items(paths, dst_folder)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/compress', methods=['POST'])
@login_required
def api_compress():
    try:
        data = request.json or {}
        paths = data.get('paths', [])
        archive_name = data.get('archive_name', 'archive.zip')
        parent_path = data.get('parent_path', '')
        if not paths:
            return jsonify({"error": "No items to compress"}), 400
        new_path = compress_items(paths, archive_name, parent_path)
        return jsonify({"success": True, "new_path": new_path})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/extract', methods=['POST'])
@login_required
def api_extract():
    try:
        data = request.json or {}
        archive_path = data.get('archive_path', '')
        extract_to = data.get('extract_to', '')
        if not archive_path or not extract_to:
            return jsonify({"error": "Missing archive path or destination"}), 400
        extract_archive(archive_path, extract_to)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/save_file', methods=['POST'])
@login_required
def api_save_file():
    try:
        data = request.json or {}
        filepath = data.get('path', '')
        content = data.get('content', '')
        if not filepath:
            return jsonify({"error": "Missing path"}), 400
        real_path = resolve_path(filepath)
        if os.path.isdir(real_path):
            return jsonify({"error": "Path is a directory"}), 400
        with open(real_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/api/search', methods=['GET'])
@login_required
def api_search():
    query = request.args.get('q', '')
    path = request.args.get('path', '')
    try:
        data = search_files(path, query)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

# =============================================================================
# ADMIN OPERATIONS & ROOT DIRECTORY SETUP
# =============================================================================

AUTH_DIR = os.path.join(Config.ROOT_PATH, 'auth')
LICENSE_DIR = os.path.join(Config.ROOT_PATH, 'licenses')

# Primary Mount Paths /srv/repo1 and /srv/repo2 with fallback
REPO1_DIR = Config.REPO1_PATH if os.path.exists(Config.REPO1_PATH) or os.access(os.path.dirname(Config.REPO1_PATH), os.W_OK) else os.path.join(Config.ROOT_PATH, 'repository1')
REPO2_DIR = Config.REPO2_PATH if os.path.exists(Config.REPO2_PATH) or os.access(os.path.dirname(Config.REPO2_PATH), os.W_OK) else os.path.join(Config.ROOT_PATH, 'repository2')

def init_directories():
    os.makedirs(Config.ROOT_PATH, exist_ok=True)
    os.makedirs(AUTH_DIR, exist_ok=True)
    os.makedirs(LICENSE_DIR, exist_ok=True)
    try:
        os.makedirs(REPO1_DIR, exist_ok=True)
        os.makedirs(REPO2_DIR, exist_ok=True)
        os.makedirs(os.path.join(REPO1_DIR, 'packages'), exist_ok=True)
        os.makedirs(os.path.join(REPO2_DIR, 'packages'), exist_ok=True)
    except Exception as e:
        print(f"Error creating mount directories: {e}")

    # Initialize index.json from default template if missing
    template_idx = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'index.json'))
    
    for repo_dir in [REPO1_DIR, REPO2_DIR]:
        repo_idx = os.path.join(repo_dir, 'index.json')
        if not os.path.exists(repo_idx):
            if os.path.exists(template_idx):
                try:
                    shutil.copy2(template_idx, repo_idx)
                except Exception:
                    pass
            else:
                try:
                    with open(repo_idx, 'w', encoding='utf-8') as f:
                        f.write('{"version": "1.0", "last_updated": "", "total_packages": 0, "packages": {}}')
                except Exception:
                    pass

def init_db():
    print("Initializing database...")
    retries = 15
    conn = None
    while retries > 0:
        try:
            conn = pymysql.connect(
                host=Config.MYSQL_HOST,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                database=Config.MYSQL_DATABASE
            )
            print("Database connected successfully!")
            break
        except Exception as e:
            print(f"Waiting for database... Retries left: {retries}. Error: {e}")
            time.sleep(2)
            retries -= 1
            
    if not conn:
        print("Could not connect to database. Starting without DB tables initialization.")
        return
        
    try:
        with conn.cursor() as cursor:
            # Create users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(100) UNIQUE NOT NULL,
                    store_id VARCHAR(50) NOT NULL,
                    store_name VARCHAR(100) NOT NULL,
                    password_hash VARCHAR(128) NOT NULL,
                    issued_date DATETIME NULL,
                    expiry_date DATETIME NULL,
                    signature VARCHAR(64) NOT NULL
                )
            """)
            # Create licenses table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS licenses (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    license_key VARCHAR(100) UNIQUE NOT NULL,
                    store_id VARCHAR(50) NOT NULL,
                    store_name VARCHAR(100) NOT NULL,
                    issued_date DATETIME NULL,
                    expiry_date DATETIME NULL,
                    signature VARCHAR(64) NOT NULL
                )
            """)
            # Create client_machines monitoring table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS client_machines (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    machine_id VARCHAR(50) UNIQUE NOT NULL,
                    store_name VARCHAR(100) NOT NULL,
                    installed_version VARCHAR(30) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    last_sync DATETIME NULL,
                    log_excerpt TEXT NULL
                )
            """)
            conn.commit()
            print("Database schema verified!")
    except Exception as e:
        print(f"Database schema initialization error: {e}")
    finally:
        if conn:
            conn.close()

init_directories()
init_db()

@app.route('/api/verify_pin', methods=['POST'])
@login_required
def api_verify_pin():
    data = request.json or {}
    pin = data.get('pin', '')
    if admin_ops.verify_deletion_pin(pin):
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Invalid approval PIN code"}), 403

@app.route('/api/admin/machines', methods=['GET'])
@login_required
def api_admin_machines():
    return jsonify(admin_ops.list_client_machines())

@app.route('/api/admin/machines/<machine_id>/logs', methods=['GET'])
@login_required
@admin_required
def api_admin_machine_logs(machine_id):
    logs = []
    try:
        conn = admin_ops.get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM edge_logs WHERE LOWER(machine_name) = LOWER(%s) ORDER BY timestamp DESC LIMIT 50", (machine_id,))
            rows = cursor.fetchall()
            for r in rows:
                logs.append({
                    "timestamp": r["timestamp"].isoformat() if r["timestamp"] else "",
                    "username": r["username"],
                    "store_name": r["store_name"],
                    "machine_name": r["machine_name"],
                    "command": r["command"],
                    "full_message": r["full_message"],
                    "log_level": r["log_level"]
                })
        conn.close()
    except Exception as e:
        print(f"api_admin_machine_logs error: {e}")
    return jsonify(logs)

@app.route('/api/admin/machines/heartbeat', methods=['POST'])
def api_admin_machines_heartbeat():
    data = request.json or {}
    machine_id = data.get('machine_id', '').strip()
    store_name = data.get('store_name', '').strip()
    version = data.get('version', '').strip()
    status = data.get('status', 'Online').strip()
    log_excerpt = data.get('log_excerpt', '')
    
    if not machine_id or not store_name or not version:
        return jsonify({"error": "Missing required heartbeat fields (machine_id, store_name, version)"}), 400
        
    res = admin_ops.register_client_heartbeat(machine_id, store_name, version, status, log_excerpt)
    return jsonify({"success": True, "machine": res})

@app.route('/api/admin/machines/delete', methods=['POST'])
@login_required
@admin_required
def api_admin_delete_machine():
    data = request.json or {}
    machine_id = data.get('machine_id', '')
    pin = data.get('pin', '')
    if not admin_ops.verify_deletion_pin(pin):
        return jsonify({"error": "Invalid approval PIN code. Deletion cancelled."}), 403
    if admin_ops.delete_client_machine(machine_id):
        return jsonify({"success": True})
    return jsonify({"error": "Machine entry not found"}), 404

# --- Admin Store Users API ---
@app.route('/api/admin/users', methods=['GET', 'POST', 'PUT'])
@login_required
@admin_required
def api_admin_users():
    if request.method == 'GET':
        return jsonify(admin_ops.list_users(AUTH_DIR))
    
    elif request.method == 'POST':
        data = request.json or {}
        try:
            res = admin_ops.create_user(
                AUTH_DIR,
                data.get('username', ''),
                data.get('store_id', ''),
                data.get('store_name', ''),
                data.get('password', ''),
                data.get('expiry_days', 365),
                data.get('role', 'Manager')
            )
            return jsonify({"success": True, "user": res})
        except Exception as e:
            return jsonify({"error": str(e)}), 400
            
    elif request.method == 'PUT':
        data = request.json or {}
        try:
            res = admin_ops.update_user(
                AUTH_DIR,
                data.get('username', ''),
                data.get('store_id', ''),
                data.get('store_name', ''),
                data.get('password') or None,
                data.get('expiry_days'),
                data.get('role') or None
            )
            return jsonify({"success": True, "user": res})
        except Exception as e:
            return jsonify({"error": str(e)}), 400

@app.route('/api/admin/users/delete', methods=['POST'])
@login_required
@admin_required
def api_admin_delete_user():
    data = request.json or {}
    username = data.get('username', '')
    pin = data.get('pin', '')
    if not admin_ops.verify_deletion_pin(pin):
        return jsonify({"error": "Invalid approval PIN code. Deletion cancelled."}), 403
    if admin_ops.delete_user(AUTH_DIR, username):
        return jsonify({"success": True})
    return jsonify({"error": "User not found"}), 404

# --- Dynamic Credentials Downloader ---
@app.route('/api/admin/users/download', methods=['GET'])
@login_required
def api_admin_download_user_auth():
    username = request.args.get('username', '')
    if not username:
        return jsonify({"error": "Username is required"}), 400
        
    if session.get('role') != 'admin' and session.get('username') != username:
        return jsonify({"error": "Forbidden"}), 403
        
    conn = None
    try:
        conn = admin_ops.get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
            user = cursor.fetchone()
            if not user:
                return jsonify({"error": "User not found"}), 404
                
            auth_data = {
                "username": user["username"],
                "role": user.get("role") or "Manager",
                "store_id": user["store_id"],
                "store_name": user["store_name"],
                "password_hash": user["password_hash"],
                "issued_date": user["issued_date"].isoformat() if user["issued_date"] else None,
                "expiry_date": user["expiry_date"].isoformat() if user["expiry_date"] else None,
                "signature": user["signature"]
            }
            
            from io import BytesIO
            file_data = BytesIO(json.dumps(auth_data, indent=2).encode('utf-8'))
            return send_file(
                file_data,
                mimetype='application/json',
                as_attachment=True,
                download_name=f"{username}.auth"
            )
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    finally:
        if conn:
            conn.close()

# --- Admin Licenses API ---
@app.route('/api/admin/licenses', methods=['GET', 'POST', 'PUT'])
@login_required
@admin_required
def api_admin_licenses():
    if request.method == 'GET':
        return jsonify(admin_ops.list_licenses(LICENSE_DIR))
        
    elif request.method == 'POST':
        data = request.json or {}
        try:
            res = admin_ops.create_license(
                LICENSE_DIR,
                data.get('store_id', ''),
                data.get('store_name', ''),
                data.get('license_key') or None,
                data.get('expiry_days', 365)
            )
            return jsonify({"success": True, "license": res})
        except Exception as e:
            return jsonify({"error": str(e)}), 400
            
    elif request.method == 'PUT':
        data = request.json or {}
        try:
            res = admin_ops.update_license(
                LICENSE_DIR,
                data.get('license_key', ''),
                data.get('days'),
                data.get('expiry_date')
            )
            return jsonify({"success": True, "license": res})
        except Exception as e:
            return jsonify({"error": str(e)}), 400

@app.route('/api/admin/licenses/delete', methods=['POST'])
@login_required
@admin_required
def api_admin_delete_license():
    data = request.json or {}
    license_key = data.get('license_key', '')
    pin = data.get('pin', '')
    if not admin_ops.verify_deletion_pin(pin):
        return jsonify({"error": "Invalid approval PIN code. Deletion cancelled."}), 403
    if admin_ops.delete_license(LICENSE_DIR, license_key):
        return jsonify({"success": True})
    return jsonify({"error": "License not found"}), 404

@app.route('/api/admin/licenses/upload', methods=['POST'])
@login_required
@admin_required
def api_admin_upload_license_b2():
    data = request.json or {}
    license_key = data.get('license_key', '')
    try:
        res = admin_ops.sync_license_to_b2(LICENSE_DIR, license_key)
        return jsonify(res)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

# --- Admin Packages index.json API ---
@app.route('/api/admin/packages', methods=['GET', 'POST'])
@login_required
def api_admin_packages():
    if request.method == 'GET':
        return jsonify(admin_ops.get_packages_catalog(REPO1_DIR))
    elif request.method == 'POST':
        if session.get('role') != 'admin':
            return jsonify({"error": "Forbidden"}), 403
        data = request.json or {}
        raw_json = data.get('raw_json', '')
        try:
            res = admin_ops.update_index_metadata(REPO1_DIR, REPO2_DIR, raw_json)
            return jsonify({"success": True, "catalog": res})
        except Exception as e:
            return jsonify({"error": str(e)}), 400

@app.route('/api/admin/packages/upload', methods=['POST'])
@login_required
def api_admin_packages_upload():
    try:
        package_name = request.form.get('package_name', '').strip()
        version = request.form.get('version', '').strip()
        description = request.form.get('description', '').strip()
        changelog = request.form.get('changelog', '').strip()
        release_date = request.form.get('release_date', '').strip() or None
        
        if 'file' not in request.files:
            return jsonify({"error": "No file uploaded"}), 400
            
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "Selected file has no name"}), 400
            
        filename = os.path.basename(file.filename)
        
        dest1 = os.path.join(REPO1_DIR, 'packages', filename)
        dest2 = os.path.join(REPO2_DIR, 'packages', filename)
        
        file.save(dest1)
        shutil.copy2(dest1, dest2)
        
        catalog = admin_ops.register_package_upload(
            REPO1_DIR, REPO2_DIR,
            package_name, version, filename,
            description, release_date, changelog
        )
        
        return jsonify({"success": True, "catalog": catalog})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- Admin Repositories Sync API ---
@app.route('/api/admin/sync', methods=['GET', 'POST'])
@login_required
@admin_required
def api_admin_sync():
    if request.method == 'GET':
        try:
            status = admin_ops.compare_repositories(REPO1_DIR, REPO2_DIR)
            return jsonify(status)
        except Exception as e:
            return jsonify({"error": str(e)}), 400
    elif request.method == 'POST':
        try:
            res = admin_ops.sync_repositories(REPO1_DIR, REPO2_DIR)
            return jsonify(res)
        except Exception as e:
            return jsonify({"error": str(e)}), 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)

