# File Explorer Web Application

A web-based file explorer that runs in Docker and allows you to browse, view, and manage files on your Linux machine through a web browser.

## Features

- **Windows Explorer / Google Drive Style Navigation**: Click folders to navigate sub-folders, view file properties, sorting by columns, etc.
- **File Previews**: High fidelity built-in text preview/editor and image viewer support.
- **File Operations**: Download, upload (drag & drop), delete, rename, copy, move, zip compression, and unzip extraction.
- **Bulk Operations**: Perform bulk download, copy, move, compress, or delete on multiple checked files/folders.
- **Search**: Instant recursive search for files and folders inside any sub-folder.
- **Security**: Built-in optional password protection using cookies & session management.

## Application Architecture

```
Your Linux Machine
  └─ Docker Container
       ├─ Web Application (Python/Flask backend)
       │    ├─ Reads directories, handles file operations
       │    └─ Serves frontend static template & assets
       ├─ Frontend (HTML5, CSS3, JS Vanilla SPA)
       │    ├─ Shows folders & files, drag-and-drop upload
       │    └─ Sidebar properties card & search inputs
       └─ Mount Point (Volume)
            └─ /app/files -> /home/user/documents (or local folder)
```

## Directory Structure

```
file-explorer/
├── app/
│   ├── backend/
│   │   ├── app.py              # Main Flask application
│   │   ├── file_operations.py  # File handling logic
│   │   └── config.py           # Configuration
│   ├── frontend/
│   │   ├── static/
│   │   │   ├── css/
│   │   │   │   └── style.css   # Custom Glassmorphism styles
│   │   │   └── js/
│   │   │       └── explorer.js # Frontend logic & API calls
│   │   └── templates/
│   │       └── index.html      # Main page HTML template
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── requirements.txt
└── README.md
```

## Quick Start

1. **Verify or Edit Docker Compose**:
   Open `app/docker-compose.yml` and check configuration parameters. By default, it maps a host directory `./shared_files` to container directory `/app/files`.

2. **Start the Application**:
   Execute the following command in the `app` directory:
   ```bash
   cd app
   docker-compose up --build -d
   ```

3. **Access the Web Interface**:
   Open your browser and navigate to:
   [http://localhost:8080](http://localhost:8080)

4. **Default Authentication**:
   By default, the password is set to `password123` in `docker-compose.yml`. Enter it to log in. You can change or disable password protection by updating `APP_PASSWORD` environment variable.

## Development & Test

You can run the backend tests locally with Python:
```bash
python app/backend/test_file_ops.py
```
