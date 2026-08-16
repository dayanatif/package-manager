import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-12345')
    ROOT_PATH = os.path.abspath(os.environ.get('ROOT_PATH', '/app/files'))
    DISPLAY_PATH_PREFIX = os.environ.get('DISPLAY_PATH_PREFIX', '/app/files')
    APP_PASSWORD = os.environ.get('APP_PASSWORD', '')  # Empty means disabled
    DELETE_PIN = os.environ.get('DELETE_PIN', '1234')
    
    # MySQL Database Configs
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
    MYSQL_DATABASE = os.environ.get('MYSQL_DATABASE', 'edge_package_manager')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'edge_user')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', 'edge_password_123')

    # Repository Mount Paths
    REPO1_PATH = os.environ.get('REPO1_PATH', '/srv/repo1')
    REPO2_PATH = os.environ.get('REPO2_PATH', '/srv/repo2')
