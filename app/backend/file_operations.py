import os
import stat
import datetime
import hashlib
import zipfile
import shutil
import mimetypes
from backend.config import Config

def to_display_path(real_path):
    """
    Convert absolute container path to the configured display path.
    """
    rel = os.path.relpath(real_path, Config.ROOT_PATH)
    if rel == '.':
        return Config.DISPLAY_PATH_PREFIX
    return os.path.join(Config.DISPLAY_PATH_PREFIX, rel).replace('\\', '/')

def to_relative_path(real_path):
    """
    Get relative path of real_path with respect to ROOT_PATH.
    """
    rel = os.path.relpath(real_path, Config.ROOT_PATH)
    if rel == '.':
        return ""
    return rel.replace('\\', '/')

def resolve_path(relative_path):
    """
    Convert client relative path to absolute container path.
    Prevents directory traversal.
    """
    if not relative_path:
        return Config.ROOT_PATH
    
    # Clean leading slashes and resolve path
    clean = relative_path.lstrip('/\\')
    # Prevent traversal
    parts = clean.split('/')
    if any(p == '..' or p == '.' for p in parts):
        raise ValueError("Directory traversal attempt detected.")
        
    real_path = os.path.abspath(os.path.join(Config.ROOT_PATH, clean))
    
    # Check bounds
    if not real_path.startswith(Config.ROOT_PATH):
        raise ValueError("Access denied: path outside root folder.")
        
    return real_path

def get_human_size(size_bytes):
    if size_bytes == 0:
        return "0 B"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}" if unit != 'B' else f"{size_bytes} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} PB"

def get_permissions(file_path):
    try:
        st = os.stat(file_path)
        is_dir = stat.S_ISDIR(st.st_mode)
        mode = st.st_mode
        
        # User
        ur = 'r' if mode & stat.S_IRUSR else '-'
        uw = 'w' if mode & stat.S_IWUSR else '-'
        ux = 'x' if mode & stat.S_IXUSR else '-'
        
        # Group
        gr = 'r' if mode & stat.S_IRGRP else '-'
        gw = 'w' if mode & stat.S_IWGRP else '-'
        gx = 'x' if mode & stat.S_IXGRP else '-'
        
        # Others
        or_ = 'r' if mode & stat.S_IROTH else '-'
        ow = 'w' if mode & stat.S_IWOTH else '-'
        ox = 'x' if mode & stat.S_IXOTH else '-'
        
        prefix = 'd' if is_dir else '-'
        return f"{prefix}{ur}{uw}{ux}{gr}{gw}{gx}{or_}{ow}{ox}"
    except Exception:
        return "drw-r--r--" if os.path.isdir(file_path) else "-rw-r--r--"

def format_time(timestamp):
    try:
        return datetime.datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
    except Exception:
        return "-"

def get_file_date(timestamp):
    try:
        return datetime.datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d')
    except Exception:
        return "-"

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

def get_icon_and_type(file_name, file_path=None):
    # Determine icon based on file extension
    ext = os.path.splitext(file_name)[1].lower()
    
    # Default values
    icon = "fa-file"
    file_type = "File"
    
    if ext in ['.txt', '.log']:
        icon = "fa-file-alt"
        file_type = "Text File"
    elif ext in ['.md', '.markdown']:
        icon = "fa-file-code"
        file_type = "Markdown Document"
    elif ext in ['.pdf']:
        icon = "fa-file-pdf"
        file_type = "PDF Document"
    elif ext in ['.zip', '.tar', '.gz', '.rar', '.7z']:
        icon = "fa-file-archive"
        file_type = "ZIP Archive"
    elif ext in ['.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp']:
        icon = "fa-file-image"
        file_type = "Image File"
    elif ext in ['.mp3', '.wav', '.ogg', '.m4a']:
        icon = "fa-file-audio"
        file_type = "Audio File"
    elif ext in ['.mp4', '.mkv', '.avi', '.mov']:
        icon = "fa-file-video"
        file_type = "Video File"
    elif ext in ['.json', '.js', '.py', '.html', '.css', '.cpp', '.c', '.go', '.ts']:
        icon = "fa-file-code"
        file_type = "Source Code File"
    
    return icon, file_type

def get_directory_stats(real_path):
    """
    Helper to calculate total items, total size, folders count.
    """
    total_items = 0
    total_size = 0
    folders_count = 0
    try:
        for root, dirs, files in os.walk(real_path):
            folders_count += len(dirs)
            total_items += len(dirs) + len(files)
            for f in files:
                try:
                    total_size += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
    except Exception:
        pass
    return total_items, total_size, folders_count

def list_directory(relative_path):
    """
    Reads a folder and returns:
    - List of subfolders
    - List of files with details
    - Summary stats
    """
    real_path = resolve_path(relative_path)
    
    if not os.path.exists(real_path):
        raise FileNotFoundError("Directory does not exist.")
    if not os.path.isdir(real_path):
        raise ValueError("Path is not a directory.")
        
    folders = []
    files = []
    
    for item in os.listdir(real_path):
        full_path = os.path.join(real_path, item)
        try:
            st = os.stat(full_path)
            if stat.S_ISDIR(st.st_mode):
                folders.append(item)
            else:
                icon, file_type = get_icon_and_type(item, full_path)
                files.append({
                    "name": item,
                    "path": to_relative_path(full_path),
                    "size": get_human_size(st.st_size),
                    "size_bytes": st.st_size,
                    "modified": get_file_date(st.st_mtime),
                    "type": file_type,
                    "icon": icon
                })
        except OSError:
            # Skip inaccessible files
            pass
            
    # Sort folders and files alphabetically
    folders.sort(key=lambda s: s.lower())
    files.sort(key=lambda f: f['name'].lower())
    
    # Calculate stats for the current directory
    total_items, total_size, folders_count = get_directory_stats(real_path)
    
    return {
        "current_path": to_display_path(real_path),
        "relative_path": to_relative_path(real_path),
        "folders": folders,
        "files": files,
        "stats": {
            "total_items": total_items,
            "total_size": get_human_size(total_size),
            "total_size_bytes": total_size,
            "folders_count": folders_count
        }
    }

def get_file_info(relative_path):
    """
    Gets detailed information about a file or folder.
    """
    real_path = resolve_path(relative_path)
    
    if not os.path.exists(real_path):
        raise FileNotFoundError("Item does not exist.")
        
    st = os.stat(real_path)
    size_bytes = st.st_size
    created_time = getattr(st, 'st_birthtime', None) or st.st_ctime
    
    is_dir = os.path.isdir(real_path)
    if is_dir:
        icon = "fa-folder"
        file_type = "Directory"
        md5_hash = ""
    else:
        icon, file_type = get_icon_and_type(os.path.basename(real_path), real_path)
        md5_hash = calculate_md5(real_path)
        
    return {
        "name": os.path.basename(real_path),
        "path": to_display_path(real_path),
        "relative_path": to_relative_path(real_path),
        "size_bytes": size_bytes,
        "size_human": get_human_size(size_bytes),
        "created": format_time(created_time),
        "modified": format_time(st.st_mtime),
        "permissions": get_permissions(real_path),
        "type": file_type,
        "hash": md5_hash,
        "icon": icon,
        "is_dir": is_dir
    }

def create_folder(parent_relative_path, folder_name):
    """
    Creates a new folder in the parent path.
    """
    parent_real = resolve_path(parent_relative_path)
    # Check folder name safety
    if not folder_name or '/' in folder_name or '\\' in folder_name or folder_name in ['.', '..']:
        raise ValueError("Invalid folder name.")
        
    new_dir_real = os.path.join(parent_real, folder_name)
    os.makedirs(new_dir_real, exist_ok=False)
    return to_relative_path(new_dir_real)

def delete_items(relative_paths):
    """
    Deletes files/folders.
    """
    for rel_path in relative_paths:
        real_path = resolve_path(rel_path)
        if not os.path.exists(real_path):
            continue
        if os.path.isdir(real_path):
            shutil.rmtree(real_path)
        else:
            os.remove(real_path)

def rename_item(relative_path, new_name):
    """
    Renames a file or folder.
    """
    real_path = resolve_path(relative_path)
    if not os.path.exists(real_path):
        raise FileNotFoundError("Item does not exist.")
        
    if not new_name or '/' in new_name or '\\' in new_name or new_name in ['.', '..']:
        raise ValueError("Invalid new name.")
        
    parent_dir = os.path.dirname(real_path)
    new_real_path = os.path.join(parent_dir, new_name)
    
    if os.path.exists(new_real_path):
        raise FileExistsError("An item with the new name already exists.")
        
    os.rename(real_path, new_real_path)
    return to_relative_path(new_real_path)

def move_items(src_relative_paths, dst_folder_relative_path):
    """
    Moves list of items to destination folder.
    """
    dst_real_dir = resolve_path(dst_folder_relative_path)
    if not os.path.isdir(dst_real_dir):
        raise ValueError("Destination is not a directory.")
        
    for src_rel in src_relative_paths:
        src_real = resolve_path(src_rel)
        if not os.path.exists(src_real):
            continue
        # Avoid moving directory into itself
        if dst_real_dir.startswith(src_real):
            raise ValueError("Cannot move a directory inside itself.")
            
        shutil.move(src_real, dst_real_dir)

def copy_items(src_relative_paths, dst_folder_relative_path):
    """
    Copies list of items to destination folder.
    """
    dst_real_dir = resolve_path(dst_folder_relative_path)
    if not os.path.isdir(dst_real_dir):
        raise ValueError("Destination is not a directory.")
        
    for src_rel in src_relative_paths:
        src_real = resolve_path(src_rel)
        if not os.path.exists(src_real):
            continue
        if dst_real_dir.startswith(src_real):
            raise ValueError("Cannot copy a directory inside itself.")
            
        dest_item_real = os.path.join(dst_real_dir, os.path.basename(src_real))
        if os.path.isdir(src_real):
            shutil.copytree(src_real, dest_item_real, dirs_exist_ok=True)
        else:
            shutil.copy2(src_real, dest_item_real)

def compress_items(relative_paths, archive_name, parent_relative_path):
    """
    Zips items and saves zip file under parent path.
    """
    parent_real = resolve_path(parent_relative_path)
    if not archive_name.endswith('.zip'):
        archive_name += '.zip'
        
    zip_real = os.path.join(parent_real, archive_name)
    real_paths = [resolve_path(rel) for rel in relative_paths]
    
    with zipfile.ZipFile(zip_real, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for path in real_paths:
            if not os.path.exists(path):
                continue
            if os.path.isdir(path):
                for root, dirs, files in os.walk(path):
                    for file in files:
                        file_path = os.path.join(root, file)
                        # Store relative to parent folder
                        arcname = os.path.relpath(file_path, os.path.dirname(path))
                        zipf.write(file_path, arcname)
                    if not dirs and not files:
                        # Empty folder
                        arcname = os.path.relpath(root, os.path.dirname(path)) + '/'
                        zipf.write(root, arcname)
            else:
                zipf.write(path, os.path.basename(path))
                
    return to_relative_path(zip_real)

def extract_archive(archive_relative_path, extract_to_relative_path):
    """
    Extracts zip archive to target directory.
    """
    archive_real = resolve_path(archive_relative_path)
    dst_real = resolve_path(extract_to_relative_path)
    
    if not os.path.exists(archive_real) or not zipfile.is_zipfile(archive_real):
        raise ValueError("Invalid ZIP file.")
        
    with zipfile.ZipFile(archive_real, 'r') as zipf:
        zipf.extractall(dst_real)

def search_files(relative_dir_path, query):
    """
    Recursively search for matching folders and files under relative_dir_path.
    """
    real_dir = resolve_path(relative_dir_path)
    query = query.lower()
    
    matched_folders = []
    matched_files = []
    
    for root, dirs, files in os.walk(real_dir):
        # Filter directories and files
        for d in dirs:
            if query in d.lower():
                full_d = os.path.join(root, d)
                matched_folders.append({
                    "name": d,
                    "path": to_relative_path(full_d),
                    "display_path": to_display_path(full_d)
                })
        for f in files:
            if query in f.lower():
                full_f = os.path.join(root, f)
                try:
                    st = os.stat(full_f)
                    icon, file_type = get_icon_and_type(f, full_f)
                    matched_files.append({
                        "name": f,
                        "path": to_relative_path(full_f),
                        "display_path": to_display_path(full_f),
                        "size": get_human_size(st.st_size),
                        "modified": get_file_date(st.st_mtime),
                        "type": file_type,
                        "icon": icon
                    })
                except OSError:
                    pass
                    
    # Sort results
    matched_folders.sort(key=lambda x: x['name'].lower())
    matched_files.sort(key=lambda x: x['name'].lower())
    
    return {
        "folders": matched_folders,
        "files": matched_files
    }
